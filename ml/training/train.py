"""
Training script for the proprietary leukemia classifier.

Usage:
    python train.py --data-dir ../../ml/data/processed --config config.yaml
"""

import argparse
import logging
from pathlib import Path

import torch
import torch.nn as nn
import yaml

from data_loader import make_dataloaders

logger = logging.getLogger(__name__)


class LeukemiaClassifier(nn.Module):
    """
    Multi-layer perceptron for binary leukemia classification from CBC features.

    Input: 10 normalized CBC features
    Output: 2 logits (no leukemia, leukemia)
    """

    def __init__(
        self,
        input_dim: int = 10,
        hidden_dims: list[int] | None = None,
        output_dim: int = 2,
        dropout: float = 0.3,
        batch_norm: bool = True,
    ) -> None:
        super().__init__()
        if hidden_dims is None:
            hidden_dims = [128, 64, 32]

        layers: list[nn.Module] = []
        in_dim = input_dim
        for h_dim in hidden_dims:
            layers.append(nn.Linear(in_dim, h_dim))
            if batch_norm:
                layers.append(nn.BatchNorm1d(h_dim))
            layers.append(nn.ReLU())
            layers.append(nn.Dropout(dropout))
            in_dim = h_dim
        layers.append(nn.Linear(in_dim, output_dim))
        self.network = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.network(x)


def train(config_path: str, data_dir: str) -> None:
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info("Training on device=%s", device)

    train_loader, val_loader, _ = make_dataloaders(
        data_dir=data_dir,
        batch_size=cfg["training"]["batch_size"],
    )

    model = LeukemiaClassifier(
        input_dim=cfg["model"]["input_dim"],
        hidden_dims=cfg["model"]["hidden_dims"],
        output_dim=cfg["model"]["output_dim"],
        dropout=cfg["model"]["dropout"],
        batch_norm=cfg["model"]["batch_norm"],
    ).to(device)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=cfg["training"]["learning_rate"],
        weight_decay=cfg["training"]["weight_decay"],
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=cfg["training"]["epochs"]
    )
    criterion = nn.CrossEntropyLoss()

    best_auc = 0.0
    patience_count = 0
    output_dir = Path(cfg["output"]["model_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    for epoch in range(1, cfg["training"]["epochs"] + 1):
        # Train
        model.train()
        train_loss = 0.0
        for features, labels in train_loader:
            features, labels = features.to(device), labels.to(device)
            optimizer.zero_grad()
            logits = model(features)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()
        scheduler.step()

        # Validate
        model.eval()
        val_correct = val_total = 0
        with torch.no_grad():
            for features, labels in val_loader:
                features, labels = features.to(device), labels.to(device)
                preds = model(features).argmax(dim=1)
                val_correct += (preds == labels).sum().item()
                val_total += labels.size(0)

        val_acc = val_correct / val_total if val_total else 0.0
        avg_loss = train_loss / len(train_loader)

        logger.info(
            "Epoch %d/%d — loss=%.4f val_acc=%.4f",
            epoch, cfg["training"]["epochs"], avg_loss, val_acc,
        )

        # Save checkpoint
        if val_acc > best_auc:
            best_auc = val_acc
            patience_count = 0
            save_path = output_dir / "model.pt"
            torch.save(model, save_path)
            logger.info("Saved best model → %s (val_acc=%.4f)", save_path, best_auc)
        else:
            patience_count += 1
            if patience_count >= cfg["training"]["early_stopping_patience"]:
                logger.info("Early stopping at epoch %d", epoch)
                break

    logger.info("Training complete. Best val_acc=%.4f", best_auc)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--data-dir", required=True)
    args = parser.parse_args()
    train(args.config, args.data_dir)
