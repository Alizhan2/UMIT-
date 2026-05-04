"""
Training script for EfficientNetB3 blood smear classifier — Umit AI.

Two-phase fine-tuning strategy:
  Phase 1 (warmup): Freeze backbone, train only classifier head.
  Phase 2 (full):   Unfreeze top N blocks, train end-to-end with lower LR.

Usage:
    # 1. Build manifests first:
    cd ml/data
    python preprocess_images.py

    # 2. Train:
    cd ml/training
    python train_vision.py --data-dir ../data/images --config config_vision.yaml

    # 3. Resume from checkpoint:
    python train_vision.py --data-dir ../data/images --resume ../models/vision/model_best.pt
"""

import argparse
import json
import logging
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import yaml
from sklearn.metrics import roc_auc_score, f1_score
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import transforms
from PIL import Image

import sys
sys.path.insert(0, str(Path(__file__).parents[2]))  # project root

from backend.models.vision.efficientnet import (
    BloodSmearClassifier,
    save_vision_model,
    load_vision_model,
    CLASSES,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# Dataset
# ──────────────────────────────────────────────────────────────

class BloodSmearDataset(Dataset):
    """
    PyTorch Dataset for blood smear images loaded from a JSON manifest.

    Manifest format: [{"path": "...", "label": 0, "class": "ALL"}, ...]
    """

    def __init__(
        self,
        manifest_path: str | Path,
        transform: transforms.Compose,
    ) -> None:
        with open(manifest_path, encoding="utf-8") as f:
            self.entries: list[dict] = json.load(f)
        self.transform = transform

    def __len__(self) -> int:
        return len(self.entries)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        entry = self.entries[idx]
        image = Image.open(entry["path"]).convert("RGB")
        image = self.transform(image)
        label = torch.tensor(entry["label"], dtype=torch.long)
        return image, label


def make_balanced_sampler(dataset: BloodSmearDataset) -> WeightedRandomSampler:
    """Oversample minority classes to balance training."""
    labels = [e["label"] for e in dataset.entries]
    class_counts = np.bincount(labels, minlength=len(CLASSES)).astype(float)
    class_weights = np.where(class_counts > 0, 1.0 / class_counts, 0.0)
    sample_weights = [class_weights[l] for l in labels]
    return WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(sample_weights),
        replacement=True,
    )


def make_dataloaders(
    data_dir: str | Path,
    batch_size: int = 32,
    num_workers: int = 2,
) -> tuple[DataLoader, DataLoader, DataLoader]:
    """Build train/val/test DataLoaders from image manifests."""
    data_dir = Path(data_dir)

    train_ds = BloodSmearDataset(
        data_dir / "train.json",
        transform=BloodSmearClassifier.get_train_transform(),
    )
    val_ds = BloodSmearDataset(
        data_dir / "val.json",
        transform=BloodSmearClassifier.get_inference_transform(),
    )
    test_ds = BloodSmearDataset(
        data_dir / "test.json",
        transform=BloodSmearClassifier.get_inference_transform(),
    )

    sampler = make_balanced_sampler(train_ds)

    train_loader = DataLoader(
        train_ds, batch_size=batch_size, sampler=sampler,
        num_workers=num_workers, pin_memory=True,
    )
    val_loader = DataLoader(
        val_ds, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=True,
    )
    test_loader = DataLoader(
        test_ds, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=True,
    )

    logger.info(
        "Datasets — train: %d  val: %d  test: %d",
        len(train_ds), len(val_ds), len(test_ds),
    )
    return train_loader, val_loader, test_loader


# ──────────────────────────────────────────────────────────────
# Evaluation
# ──────────────────────────────────────────────────────────────

def evaluate(
    model: BloodSmearClassifier,
    loader: DataLoader,
    device: torch.device,
    num_classes: int = len(CLASSES),
) -> dict[str, float]:
    """
    Evaluate model on a DataLoader.

    For multiclass: computes macro-averaged sensitivity/specificity/F1.
    AUC-ROC uses one-vs-rest macro averaging.

    Returns:
        dict with: loss, accuracy, sensitivity, specificity, auc_roc, f1_score
    """
    criterion = nn.CrossEntropyLoss()
    model.eval()

    all_labels: list[int]       = []
    all_probs:  list[list[float]] = []
    total_loss = 0.0

    with torch.no_grad():
        for images, labels in loader:
            images, labels = images.to(device), labels.to(device)
            logits = model(images)
            loss = criterion(logits, labels)
            total_loss += loss.item()

            probs = torch.softmax(logits, dim=1)
            all_labels.extend(labels.cpu().numpy().tolist())
            all_probs.extend(probs.cpu().numpy().tolist())

    all_labels_arr = np.array(all_labels)
    all_probs_arr  = np.array(all_probs)
    preds = all_probs_arr.argmax(axis=1)

    accuracy = float((preds == all_labels_arr).mean())

    # Macro sensitivity (recall) and specificity per class
    sensitivities, specificities = [], []
    for c in range(num_classes):
        tp = int(((preds == c) & (all_labels_arr == c)).sum())
        fn = int(((preds != c) & (all_labels_arr == c)).sum())
        tn = int(((preds != c) & (all_labels_arr != c)).sum())
        fp = int(((preds == c) & (all_labels_arr != c)).sum())
        sensitivities.append(tp / (tp + fn) if (tp + fn) > 0 else 0.0)
        specificities.append(tn / (tn + fp) if (tn + fp) > 0 else 0.0)

    sensitivity = float(np.mean(sensitivities))
    specificity = float(np.mean(specificities))

    # AUC-ROC (macro one-vs-rest)
    n_unique = len(np.unique(all_labels_arr))
    if n_unique >= 2:
        try:
            auc = float(roc_auc_score(
                all_labels_arr, all_probs_arr,
                multi_class="ovr", average="macro",
            ))
        except ValueError:
            auc = 0.5
    else:
        auc = 0.5

    f1 = float(f1_score(all_labels_arr, preds, average="macro", zero_division=0))

    return {
        "loss":        total_loss / max(len(loader), 1),
        "accuracy":    accuracy,
        "sensitivity": sensitivity,
        "specificity": specificity,
        "auc_roc":     auc,
        "f1_score":    f1,
    }


# ──────────────────────────────────────────────────────────────
# Training loop
# ──────────────────────────────────────────────────────────────

def train(config_path: str, data_dir: str, resume: str | None = None) -> None:
    """
    Full training pipeline for EfficientNetB3 vision model.

    Phase 1: Freeze backbone, train classifier head.
    Phase 2: Unfreeze top blocks, fine-tune end-to-end.
    """
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info("Training on device=%s", device)

    # Data
    train_loader, val_loader, test_loader = make_dataloaders(
        data_dir=data_dir,
        batch_size=cfg["training"]["batch_size"],
        num_workers=0,  # Windows-safe default
    )

    # Model
    num_classes = cfg["model"]["num_classes"]
    if resume:
        logger.info("Resuming from checkpoint: %s", resume)
        model = load_vision_model(resume, device=device)
        model.train()
        start_epoch = 1  # TODO: load epoch from checkpoint
    else:
        model = BloodSmearClassifier(
            num_classes=num_classes,
            dropout=cfg["model"]["dropout"],
        ).to(device)
        start_epoch = 1

    logger.info(model)

    output_dir = Path(cfg["output"]["model_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    best_metric_name  = cfg["output"].get("metric_for_best", "auc_roc")
    best_metric_value = 0.0
    patience_count    = 0
    patience_limit    = cfg["training"]["early_stopping_patience"]
    checkpoint_freq   = cfg["output"].get("checkpoint_freq", 5)
    total_epochs      = cfg["training"]["epochs"]
    warmup_epochs     = cfg["training"].get("warmup_epochs", 2)
    thresholds        = cfg.get("thresholds", {})

    ft_cfg           = cfg.get("fine_tuning", {})
    freeze_epochs    = ft_cfg.get("freeze_backbone_epochs", warmup_epochs)
    unfreeze_blocks  = ft_cfg.get("unfreeze_top_blocks", 3)
    backbone_lr_mult = ft_cfg.get("backbone_lr_multiplier", 0.1)

    criterion = nn.CrossEntropyLoss()
    history: list[dict] = []
    phase = "warmup"

    # Phase 1: freeze backbone
    model.freeze_backbone(freeze=True)
    logger.info("Phase 1: Training classifier head only (backbone frozen)")

    optimizer = _build_optimizer(model, cfg, backbone_lr_mult, phase="warmup")
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=total_epochs
    )

    for epoch in range(start_epoch, total_epochs + 1):
        t0 = time.time()

        # Switch to phase 2 after warmup
        if epoch == freeze_epochs + 1 and phase == "warmup":
            phase = "finetune"
            model.unfreeze_top_blocks(unfreeze_blocks)
            optimizer = _build_optimizer(model, cfg, backbone_lr_mult, phase="finetune")
            scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
                optimizer, T_max=total_epochs - epoch
            )
            logger.info(
                "Phase 2: Unfroze top %d backbone blocks — fine-tuning end-to-end",
                unfreeze_blocks,
            )

        # ── Train step ──
        model.train()
        train_loss = 0.0
        for images, labels in train_loader:
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad()
            logits = model(images)
            loss = criterion(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            train_loss += loss.item()
        scheduler.step()

        avg_train_loss = train_loss / max(len(train_loader), 1)

        # ── Validate ──
        val_metrics = evaluate(model, val_loader, device, num_classes)
        elapsed = time.time() - t0

        logger.info(
            "Epoch %d/%d [%s] | loss=%.4f | val: loss=%.4f acc=%.4f "
            "sens=%.4f spec=%.4f auc=%.4f f1=%.4f | %.1fs",
            epoch, total_epochs, phase, avg_train_loss,
            val_metrics["loss"], val_metrics["accuracy"],
            val_metrics["sensitivity"], val_metrics["specificity"],
            val_metrics["auc_roc"], val_metrics["f1_score"],
            elapsed,
        )

        history.append({
            "epoch":      epoch,
            "phase":      phase,
            "train_loss": round(avg_train_loss, 6),
            **{f"val_{k}": round(v, 6) for k, v in val_metrics.items()},
            "lr": scheduler.get_last_lr()[0],
        })

        current = val_metrics.get(best_metric_name, 0.0)
        if current > best_metric_value:
            best_metric_value = current
            patience_count = 0
            thresholds_ok = _check_thresholds(val_metrics, thresholds)
            if thresholds_ok:
                save_vision_model(
                    model, output_dir / "model_best.pt",
                    optimizer=optimizer, epoch=epoch, metrics=val_metrics,
                )
                logger.info("New best %s=%.4f — saved model_best.pt", best_metric_name, best_metric_value)
        else:
            patience_count += 1
            if patience_count >= patience_limit:
                logger.info("Early stopping at epoch %d", epoch)
                break

        if epoch % checkpoint_freq == 0:
            save_vision_model(
                model, output_dir / f"checkpoint_epoch{epoch:04d}.pt",
                optimizer=optimizer, epoch=epoch, metrics=val_metrics,
            )

    # ── Final test evaluation ──
    logger.info("Final evaluation on test set...")
    best_path = output_dir / "model_best.pt"
    eval_model = load_vision_model(best_path, device=device) if best_path.exists() else model
    test_metrics = evaluate(eval_model, test_loader, device, num_classes)

    logger.info(
        "TEST: loss=%.4f acc=%.4f sens=%.4f spec=%.4f auc=%.4f f1=%.4f",
        test_metrics["loss"], test_metrics["accuracy"],
        test_metrics["sensitivity"], test_metrics["specificity"],
        test_metrics["auc_roc"], test_metrics["f1_score"],
    )

    # Save history
    history_path = output_dir / "training_history.json"
    with open(history_path, "w") as f:
        json.dump({"history": history, "test_metrics": test_metrics}, f, indent=2)

    save_vision_model(model, output_dir / "model_final.pt", metrics=test_metrics)

    print("\n" + "=" * 55)
    print("  TRAINING COMPLETE — EfficientNetB3")
    print("=" * 55)
    print(f"  Best val {best_metric_name}: {best_metric_value:.4f}")
    print("  Test set:")
    for k, v in test_metrics.items():
        flag = " ← BELOW THRESHOLD" if k in thresholds and v < thresholds[k] else ""
        print(f"    {k:<15} {v:.4f}{flag}")
    print(f"\n  Saved to: {output_dir.resolve()}")
    print("=" * 55 + "\n")


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────

def _build_optimizer(
    model: BloodSmearClassifier,
    cfg: dict,
    backbone_lr_mult: float,
    phase: str,
) -> torch.optim.Optimizer:
    """Build optimizer with separate LR for backbone vs. classifier head."""
    base_lr = cfg["training"]["learning_rate"]
    wd = cfg["training"]["weight_decay"]

    if phase == "warmup":
        # Only classifier head is trainable
        return torch.optim.AdamW(
            filter(lambda p: p.requires_grad, model.parameters()),
            lr=base_lr, weight_decay=wd,
        )
    else:
        # Separate LR groups: backbone gets backbone_lr_mult * base_lr
        backbone_params = list(model.backbone.features.parameters())
        head_params = list(model.backbone.classifier.parameters())
        return torch.optim.AdamW(
            [
                {"params": backbone_params, "lr": base_lr * backbone_lr_mult},
                {"params": head_params,     "lr": base_lr},
            ],
            weight_decay=wd,
        )


def _check_thresholds(metrics: dict[str, float], thresholds: dict[str, float]) -> bool:
    for metric, minimum in thresholds.items():
        if metric in metrics and metrics[metric] < minimum:
            logger.warning("Threshold not met: %s=%.4f < %.4f", metric, metrics[metric], minimum)
            return False
    return True


# ──────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="Train EfficientNetB3 blood smear classifier"
    )
    parser.add_argument("--config",   default="config_vision.yaml", help="Config YAML path")
    parser.add_argument("--data-dir", required=True,                 help="Directory with image manifests")
    parser.add_argument("--resume",   default=None,                  help="Resume from checkpoint .pt")
    args = parser.parse_args()

    train(args.config, args.data_dir, args.resume)
