"""
Training script for the Umit AI proprietary leukemia classifier.

Usage:
    # Generate + preprocess data first:
    cd ml/data
    python generate_synthetic.py --n-healthy 1500 --n-leukemia 500 --output raw/synthetic.json
    python preprocess.py --input raw/synthetic.json --output-dir processed/

    # Then train:
    cd ml/training
    python train.py --data-dir ../data/processed --config config.yaml

    # Resume from checkpoint:
    python train.py --data-dir ../data/processed --resume ../models/v1/model.pt
"""

import argparse
import json
import logging
import time
from pathlib import Path

import torch
import torch.nn as nn
import yaml
from sklearn.metrics import roc_auc_score, f1_score

from data_loader import make_dataloaders
from model import LeukemiaClassifier, build_model, save_model, load_model

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# Evaluation
# ──────────────────────────────────────────────────────────────

def evaluate(
    model: LeukemiaClassifier,
    loader: torch.utils.data.DataLoader,
    device: torch.device,
    threshold: float = 0.5,
) -> dict[str, float]:
    """
    Compute full evaluation metrics on a DataLoader.

    Returns:
        dict with: loss, accuracy, sensitivity, specificity, auc_roc, f1_score
    """
    criterion = nn.CrossEntropyLoss()
    model.eval()

    all_labels:  list[int]   = []
    all_probs:   list[float] = []
    total_loss = 0.0

    with torch.no_grad():
        for features, labels in loader:
            features, labels = features.to(device), labels.to(device)
            logits = model(features)
            loss = criterion(logits, labels)
            total_loss += loss.item()

            probs = torch.softmax(logits, dim=1)[:, 1]
            all_labels.extend(labels.cpu().numpy().tolist())
            all_probs.extend(probs.cpu().numpy().tolist())

    preds = [1 if p >= threshold else 0 for p in all_probs]

    tp = sum(1 for l, p in zip(all_labels, preds) if l == 1 and p == 1)
    tn = sum(1 for l, p in zip(all_labels, preds) if l == 0 and p == 0)
    fp = sum(1 for l, p in zip(all_labels, preds) if l == 0 and p == 1)
    fn = sum(1 for l, p in zip(all_labels, preds) if l == 1 and p == 0)

    sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    accuracy    = (tp + tn) / len(all_labels) if all_labels else 0.0

    n_classes = len(set(all_labels))
    auc = roc_auc_score(all_labels, all_probs) if n_classes > 1 else 0.5
    f1  = f1_score(all_labels, preds, zero_division=0)

    return {
        "loss":        total_loss / max(len(loader), 1),
        "accuracy":    accuracy,
        "sensitivity": sensitivity,
        "specificity": specificity,
        "auc_roc":     auc,
        "f1_score":    f1,
    }


def check_thresholds(metrics: dict[str, float], thresholds: dict[str, float]) -> bool:
    """Return True if all metric thresholds are met."""
    for metric, minimum in thresholds.items():
        if metric in metrics and metrics[metric] < minimum:
            logger.warning(
                "Threshold not met: %s=%.4f < %.4f (minimum)",
                metric, metrics[metric], minimum,
            )
            return False
    return True


# ──────────────────────────────────────────────────────────────
# Training loop
# ──────────────────────────────────────────────────────────────

def train(config_path: str, data_dir: str, resume: str | None = None) -> None:
    """
    Full training pipeline.

    Args:
        config_path: Path to config.yaml.
        data_dir: Directory with train/val/test JSON splits.
        resume: Optional path to checkpoint to resume training from.
    """
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info("Training on device=%s", device)

    # Data
    train_loader, val_loader, test_loader = make_dataloaders(
        data_dir=data_dir,
        batch_size=cfg["training"]["batch_size"],
    )
    logger.info(
        "Dataloaders ready: train=%d batches, val=%d batches, test=%d batches",
        len(train_loader), len(val_loader), len(test_loader),
    )

    # Model
    start_epoch = 1
    if resume:
        logger.info("Resuming from checkpoint: %s", resume)
        model = load_model(resume, device=device)
        model.train()
    else:
        model = build_model(cfg).to(device)
    logger.info("Model: %s", model)

    # Optimizer + scheduler
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=cfg["training"]["learning_rate"],
        weight_decay=cfg["training"]["weight_decay"],
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=cfg["training"]["epochs"]
    )
    criterion = nn.CrossEntropyLoss()

    # Output directory
    output_dir = Path(cfg["output"]["model_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    # Training history
    history: list[dict] = []
    best_metric_value = 0.0
    best_metric_name  = cfg["output"].get("metric_for_best", "auc_roc")
    patience_count    = 0
    patience_limit    = cfg["training"]["early_stopping_patience"]
    checkpoint_freq   = cfg["output"].get("checkpoint_freq", 5)

    total_epochs = cfg["training"]["epochs"]
    logger.info("Starting training for %d epochs...", total_epochs)

    for epoch in range(start_epoch, total_epochs + 1):
        t0 = time.time()

        # ── Train ──
        model.train()
        train_loss = 0.0
        for features, labels in train_loader:
            features, labels = features.to(device), labels.to(device)
            optimizer.zero_grad()
            logits = model(features)
            loss = criterion(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            train_loss += loss.item()
        scheduler.step()

        avg_train_loss = train_loss / max(len(train_loader), 1)

        # ── Validate ──
        val_metrics = evaluate(model, val_loader, device)

        elapsed = time.time() - t0
        logger.info(
            "Epoch %d/%d | loss=%.4f | val_loss=%.4f acc=%.4f "
            "sens=%.4f spec=%.4f auc=%.4f f1=%.4f | %.1fs",
            epoch, total_epochs, avg_train_loss,
            val_metrics["loss"], val_metrics["accuracy"],
            val_metrics["sensitivity"], val_metrics["specificity"],
            val_metrics["auc_roc"], val_metrics["f1_score"],
            elapsed,
        )

        # Record history
        history.append({
            "epoch": epoch,
            "train_loss": round(avg_train_loss, 6),
            **{f"val_{k}": round(v, 6) for k, v in val_metrics.items()},
            "lr": scheduler.get_last_lr()[0],
        })

        current_best = val_metrics.get(best_metric_name, 0.0)

        # ── Save best model ──
        if current_best > best_metric_value:
            best_metric_value = current_best
            patience_count = 0

            thresholds_ok = check_thresholds(val_metrics, cfg.get("thresholds", {}))
            if thresholds_ok:
                save_model(
                    model,
                    output_dir / "model_best.pt",
                    optimizer=optimizer,
                    epoch=epoch,
                    metrics=val_metrics,
                )
                logger.info(
                    "New best %s=%.4f — saved model_best.pt",
                    best_metric_name, best_metric_value,
                )
            else:
                logger.warning(
                    "New best %s=%.4f but thresholds not met — NOT saving as best",
                    best_metric_name, best_metric_value,
                )
        else:
            patience_count += 1
            if patience_count >= patience_limit:
                logger.info("Early stopping triggered at epoch %d (patience=%d)", epoch, patience_limit)
                break

        # ── Periodic checkpoint ──
        if epoch % checkpoint_freq == 0:
            save_model(
                model,
                output_dir / f"checkpoint_epoch{epoch:04d}.pt",
                optimizer=optimizer,
                epoch=epoch,
                metrics=val_metrics,
            )

    # ── Final evaluation on test set ──
    logger.info("Running final evaluation on test set...")
    best_model_path = output_dir / "model_best.pt"
    if best_model_path.exists():
        eval_model = load_model(best_model_path, device=device)
    else:
        eval_model = model
        logger.warning("No best model saved — evaluating last epoch model on test set")

    test_metrics = evaluate(eval_model, test_loader, device)
    logger.info(
        "TEST RESULTS: loss=%.4f acc=%.4f sens=%.4f spec=%.4f auc=%.4f f1=%.4f",
        test_metrics["loss"], test_metrics["accuracy"],
        test_metrics["sensitivity"], test_metrics["specificity"],
        test_metrics["auc_roc"], test_metrics["f1_score"],
    )

    # Check final test thresholds
    thresholds = cfg.get("thresholds", {})
    if thresholds:
        all_pass = check_thresholds(test_metrics, thresholds)
        if all_pass:
            logger.info("All threshold requirements met on test set.")
        else:
            logger.error(
                "THRESHOLD FAILURE on test set — do not merge this model version!"
            )

    # Save training history
    history_path = output_dir / "training_history.json"
    with open(history_path, "w") as f:
        json.dump({"history": history, "test_metrics": test_metrics}, f, indent=2)
    logger.info("Saved training history → %s", history_path)

    # Final model
    save_model(
        model,
        output_dir / "model_final.pt",
        epoch=None,
        metrics=test_metrics,
    )

    print("\n" + "="*55)
    print("  TRAINING COMPLETE")
    print("="*55)
    print(f"  Best val {best_metric_name}: {best_metric_value:.4f}")
    print(f"  Test set:")
    for k, v in test_metrics.items():
        flag = ""
        if k in thresholds and v < thresholds[k]:
            flag = " ← BELOW THRESHOLD"
        print(f"    {k:<15} {v:.4f}{flag}")
    print(f"\n  Saved to: {output_dir.resolve()}")
    print("="*55 + "\n")


# ──────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    parser = argparse.ArgumentParser(description="Train Umit AI leukemia classifier")
    parser.add_argument("--config",   default="config.yaml",  help="Path to config YAML")
    parser.add_argument("--data-dir", required=True,           help="Processed data directory")
    parser.add_argument("--resume",   default=None,            help="Resume from checkpoint .pt")
    args = parser.parse_args()

    train(args.config, args.data_dir, args.resume)
