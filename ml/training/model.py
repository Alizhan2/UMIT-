"""
Leukemia Classifier Model Definition — Umit AI Proprietary Model.

Standalone module so the architecture can be imported independently
from train.py (for inference, export, evaluation, etc.)

Usage:
    from model import LeukemiaClassifier, build_model, load_model

    # Build from config
    model = build_model(config)

    # Load saved checkpoint
    model = load_model("ml/models/v1.2/model.pt")

    # Inference
    import torch
    x = torch.tensor([[...10 normalized CBC values...]])
    prob = model.predict_proba(x)   # → [p_healthy, p_leukemia]
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

logger = logging.getLogger(__name__)

MODEL_VERSION = "1.0.0"
FEATURE_ORDER = [
    "wbc", "rbc", "hgb", "hct", "plt",
    "neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct",
]
NUM_FEATURES = len(FEATURE_ORDER)


# ──────────────────────────────────────────────────────────────
# Core architecture
# ──────────────────────────────────────────────────────────────

class ResidualBlock(nn.Module):
    """
    Optional residual block for deeper networks.
    Adds a skip connection around two linear layers.
    """

    def __init__(self, dim: int, dropout: float = 0.2) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(dim, dim),
            nn.BatchNorm1d(dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(dim, dim),
            nn.BatchNorm1d(dim),
        )
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.relu(self.dropout(x + self.net(x)))


class LeukemiaClassifier(nn.Module):
    """
    Multi-layer perceptron for binary leukemia classification from CBC features.

    Architecture (default):
        Input(10) → Linear(128) → BN → ReLU → Dropout
                  → Linear(64)  → BN → ReLU → Dropout
                  → Linear(32)  → BN → ReLU → Dropout
                  → Linear(2)   [logits]

    Output: 2 logits (class 0 = healthy, class 1 = leukemia).
    Apply softmax for probabilities.
    """

    def __init__(
        self,
        input_dim:    int        = NUM_FEATURES,
        hidden_dims:  list[int]  | None = None,
        output_dim:   int        = 2,
        dropout:      float      = 0.3,
        batch_norm:   bool       = True,
        use_residual: bool       = False,
    ) -> None:
        super().__init__()

        if hidden_dims is None:
            hidden_dims = [128, 64, 32]

        self.input_dim    = input_dim
        self.hidden_dims  = hidden_dims
        self.output_dim   = output_dim
        self.dropout_rate = dropout
        self.use_batch_norm = batch_norm
        self.use_residual = use_residual

        layers: list[nn.Module] = []
        in_dim = input_dim

        for i, h_dim in enumerate(hidden_dims):
            layers.append(nn.Linear(in_dim, h_dim))
            if batch_norm:
                layers.append(nn.BatchNorm1d(h_dim))
            layers.append(nn.ReLU())
            layers.append(nn.Dropout(dropout))

            # Optionally add residual block at first hidden layer
            if use_residual and i == 0 and h_dim == in_dim:
                layers.append(ResidualBlock(h_dim, dropout))

            in_dim = h_dim

        layers.append(nn.Linear(in_dim, output_dim))
        self.network = nn.Sequential(*layers)

        # Weight initialization
        self._init_weights()

    def _init_weights(self) -> None:
        """He initialization for ReLU activations."""
        for module in self.modules():
            if isinstance(module, nn.Linear):
                nn.init.kaiming_normal_(module.weight, mode="fan_out", nonlinearity="relu")
                if module.bias is not None:
                    nn.init.zeros_(module.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Forward pass.

        Args:
            x: Tensor of shape (batch_size, input_dim)

        Returns:
            logits: Tensor of shape (batch_size, 2)
        """
        return self.network(x)

    def predict_proba(self, x: torch.Tensor) -> torch.Tensor:
        """
        Predict class probabilities.

        Args:
            x: Tensor of shape (batch_size, input_dim) — normalized CBC features

        Returns:
            probs: Tensor of shape (batch_size, 2) — [p_healthy, p_leukemia]
        """
        self.eval()
        with torch.no_grad():
            logits = self.forward(x)
            return F.softmax(logits, dim=1)

    def predict_leukemia_proba(self, x: torch.Tensor) -> torch.Tensor:
        """
        Returns only the leukemia probability (class 1).

        Args:
            x: Tensor of shape (batch_size, input_dim)

        Returns:
            Tensor of shape (batch_size,) — P(leukemia)
        """
        return self.predict_proba(x)[:, 1]

    def predict(self, x: torch.Tensor, threshold: float = 0.5) -> torch.Tensor:
        """
        Binary prediction at a given decision threshold.

        Args:
            x: Tensor of shape (batch_size, input_dim)
            threshold: Decision boundary for positive class (default 0.5).
                       Raise to 0.6–0.7 to reduce false positives.

        Returns:
            labels: Tensor of shape (batch_size,) — 0 or 1
        """
        return (self.predict_leukemia_proba(x) >= threshold).long()

    def get_config(self) -> dict[str, Any]:
        """Return the model configuration as a serializable dict."""
        return {
            "architecture": "LeukemiaClassifier_MLP",
            "version": MODEL_VERSION,
            "input_dim": self.input_dim,
            "hidden_dims": self.hidden_dims,
            "output_dim": self.output_dim,
            "dropout": self.dropout_rate,
            "batch_norm": self.use_batch_norm,
            "use_residual": self.use_residual,
            "feature_order": FEATURE_ORDER,
            "parameter_count": sum(p.numel() for p in self.parameters()),
        }

    def __repr__(self) -> str:
        cfg = self.get_config()
        return (
            f"LeukemiaClassifier("
            f"input={cfg['input_dim']}, "
            f"hidden={cfg['hidden_dims']}, "
            f"output={cfg['output_dim']}, "
            f"params={cfg['parameter_count']:,})"
        )


# ──────────────────────────────────────────────────────────────
# Factory helpers
# ──────────────────────────────────────────────────────────────

def build_model(config: dict[str, Any]) -> LeukemiaClassifier:
    """
    Build a LeukemiaClassifier from a config dict (e.g., loaded from config.yaml).

    Args:
        config: Dict with a 'model' key containing architecture params.

    Returns:
        Initialized LeukemiaClassifier.
    """
    model_cfg = config.get("model", config)  # support nested or flat config
    return LeukemiaClassifier(
        input_dim=model_cfg.get("input_dim", NUM_FEATURES),
        hidden_dims=model_cfg.get("hidden_dims", [128, 64, 32]),
        output_dim=model_cfg.get("output_dim", 2),
        dropout=model_cfg.get("dropout", 0.3),
        batch_norm=model_cfg.get("batch_norm", True),
        use_residual=model_cfg.get("use_residual", False),
    )


def save_model(
    model: LeukemiaClassifier,
    path: str | Path,
    optimizer: torch.optim.Optimizer | None = None,
    epoch: int | None = None,
    metrics: dict[str, float] | None = None,
) -> None:
    """
    Save model weights + config + optional training state.

    Args:
        model: Trained LeukemiaClassifier instance.
        path: Output .pt file path.
        optimizer: Optimizer state (for resuming training).
        epoch: Current epoch number.
        metrics: Evaluation metrics at save time.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    checkpoint = {
        "model_state_dict": model.state_dict(),
        "model_config": model.get_config(),
        "epoch": epoch,
        "metrics": metrics or {},
    }
    if optimizer is not None:
        checkpoint["optimizer_state_dict"] = optimizer.state_dict()

    torch.save(checkpoint, path)

    # Also save config JSON alongside the checkpoint
    config_path = path.with_suffix(".json")
    with open(config_path, "w") as f:
        json.dump({**model.get_config(), "epoch": epoch, "metrics": metrics or {}}, f, indent=2)

    logger.info("Saved model checkpoint → %s", path)
    if metrics:
        metrics_str = "  ".join(f"{k}={v:.4f}" for k, v in metrics.items())
        logger.info("Checkpoint metrics: %s", metrics_str)


def load_model(
    path: str | Path,
    device: str | torch.device = "cpu",
) -> LeukemiaClassifier:
    """
    Load a LeukemiaClassifier from a checkpoint file.

    Supports both:
    - New format: {'model_state_dict': ..., 'model_config': ...}
    - Legacy format: direct model object (torch.save(model, path))

    Args:
        path: Path to .pt checkpoint file.
        device: Target device ('cpu', 'cuda', 'mps').

    Returns:
        Loaded LeukemiaClassifier in eval mode.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {path}")

    checkpoint = torch.load(path, map_location=device, weights_only=False)

    # New checkpoint format
    if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
        cfg = checkpoint.get("model_config", {})
        model = LeukemiaClassifier(
            input_dim=cfg.get("input_dim", NUM_FEATURES),
            hidden_dims=cfg.get("hidden_dims", [128, 64, 32]),
            output_dim=cfg.get("output_dim", 2),
            dropout=cfg.get("dropout", 0.3),
            batch_norm=cfg.get("batch_norm", True),
            use_residual=cfg.get("use_residual", False),
        )
        model.load_state_dict(checkpoint["model_state_dict"])
        epoch   = checkpoint.get("epoch")
        metrics = checkpoint.get("metrics", {})
        logger.info(
            "Loaded checkpoint from %s (epoch=%s, metrics=%s)",
            path, epoch, metrics,
        )

    # Legacy format: entire model object
    elif isinstance(checkpoint, LeukemiaClassifier):
        model = checkpoint
        logger.info("Loaded legacy model object from %s", path)

    else:
        raise ValueError(f"Unknown checkpoint format in {path}")

    model = model.to(device)
    model.eval()
    return model


# ──────────────────────────────────────────────────────────────
# Quick smoke test
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    model = LeukemiaClassifier()
    print(model)
    print(f"\nConfig: {json.dumps(model.get_config(), indent=2)}")

    # Forward pass test
    batch = torch.randn(8, NUM_FEATURES)
    logits = model(batch)
    probs  = model.predict_proba(batch)
    preds  = model.predict(batch)

    print(f"\nForward pass:  input={tuple(batch.shape)}  logits={tuple(logits.shape)}")
    print(f"Probabilities: {probs.numpy().round(3)}")
    print(f"Predictions:   {preds.numpy()}")
    print("\nSmoke test passed.")
