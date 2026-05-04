"""
EfficientNetB3 Blood Smear Classifier — Umit AI Vision Model.

Classifies peripheral blood smear (PBS) images into 5 classes:
    0: ALL  — Acute Lymphoblastic Leukemia
    1: AML  — Acute Myeloid Leukemia
    2: CLL  — Chronic Lymphocytic Leukemia
    3: CML  — Chronic Myeloid Leukemia
    4: normal — Healthy / No leukemia

Usage:
    from backend.models.vision.efficientnet import BloodSmearClassifier, load_vision_model

    model = BloodSmearClassifier(num_classes=5)
    model = load_vision_model("ml/models/vision/efficientnet_b3.pt")

    # Inference
    import torch
    from torchvision import transforms
    from PIL import Image

    transform = BloodSmearClassifier.get_inference_transform()
    image = Image.open("smear.jpg").convert("RGB")
    x = transform(image).unsqueeze(0)          # (1, 3, 300, 300)
    probs = model.predict_proba(x)             # (1, 5)
    class_idx = probs.argmax(dim=1).item()
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models, transforms

logger = logging.getLogger(__name__)

MODEL_VERSION = "1.0.0"
IMAGE_SIZE = 300           # EfficientNetB3 native input size
NUM_CLASSES = 5

CLASSES = ["ALL", "AML", "CLL", "CML", "normal"]
CLASS_TO_IDX: dict[str, int] = {c: i for i, c in enumerate(CLASSES)}
IDX_TO_CLASS: dict[int, str] = {i: c for c, i in CLASS_TO_IDX.items()}

# ImageNet normalization (EfficientNet pretrained weights use these stats)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD  = [0.229, 0.224, 0.225]


class BloodSmearClassifier(nn.Module):
    """
    EfficientNetB3 fine-tuned for leukemia blood smear classification.

    Architecture:
        EfficientNetB3 (ImageNet pretrained backbone)
            → Global Average Pooling
            → Dropout(0.3)
            → Linear(1536 → num_classes)

    Input:  RGB image tensor (B, 3, 300, 300), normalized with ImageNet stats
    Output: Logits (B, num_classes)  — apply softmax for probabilities
    """

    def __init__(self, num_classes: int = NUM_CLASSES, dropout: float = 0.3) -> None:
        super().__init__()
        self.num_classes = num_classes
        self.dropout_rate = dropout

        # Load pretrained EfficientNetB3
        self.backbone = models.efficientnet_b3(weights=models.EfficientNet_B3_Weights.IMAGENET1K_V1)

        # Replace classifier head
        in_features = self.backbone.classifier[1].in_features  # 1536
        self.backbone.classifier = nn.Sequential(
            nn.Dropout(dropout, inplace=True),
            nn.Linear(in_features, num_classes),
        )

        # Grad-CAM hook storage
        self._gradcam_gradients: torch.Tensor | None = None
        self._gradcam_activations: torch.Tensor | None = None
        self._register_gradcam_hooks()

    def _register_gradcam_hooks(self) -> None:
        """Register forward/backward hooks on last conv block for Grad-CAM."""
        target_layer = self.backbone.features[-1]  # last feature block

        def _forward_hook(module: nn.Module, input: Any, output: torch.Tensor) -> None:
            self._gradcam_activations = output.detach()

        def _backward_hook(module: nn.Module, grad_in: Any, grad_out: tuple[torch.Tensor]) -> None:
            self._gradcam_gradients = grad_out[0].detach()

        target_layer.register_forward_hook(_forward_hook)
        target_layer.register_full_backward_hook(_backward_hook)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Forward pass.

        Args:
            x: Image tensor (B, 3, H, W)

        Returns:
            logits: (B, num_classes)
        """
        return self.backbone(x)

    def predict_proba(self, x: torch.Tensor) -> torch.Tensor:
        """
        Predict class probabilities.

        Args:
            x: Image tensor (B, 3, H, W) — normalized

        Returns:
            probs: (B, num_classes)
        """
        self.eval()
        with torch.no_grad():
            return F.softmax(self.forward(x), dim=1)

    def predict(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """
        Predict class index and probability.

        Returns:
            (class_indices, max_probs): both shape (B,)
        """
        probs = self.predict_proba(x)
        max_probs, class_indices = probs.max(dim=1)
        return class_indices, max_probs

    def generate_gradcam(
        self,
        x: torch.Tensor,
        target_class: int | None = None,
    ) -> np.ndarray:
        """
        Generate Grad-CAM heatmap for a single image.

        Args:
            x: Image tensor (1, 3, H, W) — single image, normalized
            target_class: Class index for Grad-CAM. If None, uses predicted class.

        Returns:
            heatmap: numpy array (H, W) with values 0–1
        """
        self.eval()
        self._gradcam_gradients = None
        self._gradcam_activations = None

        x = x.requires_grad_(True)
        logits = self.forward(x)

        if target_class is None:
            target_class = int(logits.argmax(dim=1).item())

        self.zero_grad()
        logits[0, target_class].backward()

        gradients   = self._gradcam_gradients    # (1, C, H, W)
        activations = self._gradcam_activations  # (1, C, H, W)

        if gradients is None or activations is None:
            raise RuntimeError("Grad-CAM hooks did not fire. Check model architecture.")

        # Global average pooling of gradients
        weights = gradients.mean(dim=(2, 3), keepdim=True)  # (1, C, 1, 1)
        cam = (weights * activations).sum(dim=1, keepdim=True)  # (1, 1, H, W)
        cam = F.relu(cam)

        # Normalize to [0, 1]
        cam = cam.squeeze().cpu().numpy()
        cam -= cam.min()
        if cam.max() > 0:
            cam /= cam.max()

        return cam

    def freeze_backbone(self, freeze: bool = True) -> None:
        """Freeze/unfreeze backbone weights (keep classifier trainable)."""
        for param in self.backbone.features.parameters():
            param.requires_grad = not freeze
        logger.info("Backbone %s", "frozen" if freeze else "unfrozen")

    def unfreeze_top_blocks(self, num_blocks: int = 3) -> None:
        """Unfreeze last N feature blocks for fine-tuning."""
        blocks = list(self.backbone.features.children())
        for block in blocks[-num_blocks:]:
            for param in block.parameters():
                param.requires_grad = True
        logger.info("Unfroze last %d backbone blocks", num_blocks)

    def get_config(self) -> dict[str, Any]:
        return {
            "architecture": "BloodSmearClassifier_EfficientNetB3",
            "version": MODEL_VERSION,
            "num_classes": self.num_classes,
            "classes": CLASSES,
            "dropout": self.dropout_rate,
            "image_size": IMAGE_SIZE,
            "parameter_count": sum(p.numel() for p in self.parameters()),
            "trainable_parameters": sum(
                p.numel() for p in self.parameters() if p.requires_grad
            ),
        }

    def __repr__(self) -> str:
        cfg = self.get_config()
        return (
            f"BloodSmearClassifier("
            f"backbone=EfficientNetB3, "
            f"classes={cfg['num_classes']}, "
            f"params={cfg['parameter_count']:,})"
        )

    # ── Transforms ─────────────────────────────────────────────

    @staticmethod
    def get_train_transform() -> transforms.Compose:
        """Augmented transform for training."""
        return transforms.Compose([
            transforms.Resize((IMAGE_SIZE + 32, IMAGE_SIZE + 32)),
            transforms.RandomCrop(IMAGE_SIZE),
            transforms.RandomHorizontalFlip(),
            transforms.RandomVerticalFlip(),
            transforms.RandomRotation(15),
            transforms.ColorJitter(
                brightness=0.2, contrast=0.2, saturation=0.1, hue=0.05
            ),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ])

    @staticmethod
    def get_inference_transform() -> transforms.Compose:
        """Deterministic transform for inference and validation."""
        return transforms.Compose([
            transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ])


# ──────────────────────────────────────────────────────────────
# Checkpoint helpers
# ──────────────────────────────────────────────────────────────

def save_vision_model(
    model: BloodSmearClassifier,
    path: str | Path,
    optimizer: torch.optim.Optimizer | None = None,
    epoch: int | None = None,
    metrics: dict[str, float] | None = None,
) -> None:
    """Save vision model checkpoint."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    checkpoint = {
        "model_state_dict": model.state_dict(),
        "model_config":     model.get_config(),
        "epoch":            epoch,
        "metrics":          metrics or {},
    }
    if optimizer is not None:
        checkpoint["optimizer_state_dict"] = optimizer.state_dict()

    torch.save(checkpoint, path)
    logger.info("Saved vision model → %s", path)


def load_vision_model(
    path: str | Path,
    device: str | torch.device = "cpu",
) -> BloodSmearClassifier:
    """Load BloodSmearClassifier from checkpoint."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Vision model checkpoint not found: {path}")

    checkpoint = torch.load(path, map_location=device, weights_only=False)

    cfg = checkpoint.get("model_config", {})
    model = BloodSmearClassifier(
        num_classes=cfg.get("num_classes", NUM_CLASSES),
        dropout=cfg.get("dropout", 0.3),
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model = model.to(device)
    model.eval()

    epoch   = checkpoint.get("epoch")
    metrics = checkpoint.get("metrics", {})
    logger.info("Loaded vision model from %s (epoch=%s, metrics=%s)", path, epoch, metrics)

    return model


def load_colab_model(
    path: str | Path,
    device: str | torch.device = "cpu",
    num_classes: int = 2,
    dropout: float = 0.3,
) -> torch.nn.Module:
    """
    Load a model saved from the Colab training notebook (best_model_10ep.pth).

    This format is a raw state_dict (OrderedDict) saved with
    ``torch.save(model.state_dict(), path)`` from a torchvision EfficientNetB3
    where ``model.classifier[1]`` was replaced with
    ``nn.Sequential(Dropout(dropout), Linear(1536, num_classes))``.

    Classes: 0 = нормальный (HEM), 1 = лейкемия (ALL)

    Args:
        path:        Path to the .pth file.
        device:      Target device ("cpu" or "cuda").
        num_classes: Number of output classes (2 for binary).
        dropout:     Dropout rate used during training.

    Returns:
        Loaded torchvision EfficientNetB3 model in eval mode.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Colab model checkpoint not found: {path}")

    state_dict = torch.load(path, map_location=device, weights_only=False)

    # Rebuild the exact architecture used in Colab training
    colab_model = models.efficientnet_b3(weights=None)
    colab_model.classifier[1] = nn.Sequential(
        nn.Dropout(dropout),
        nn.Linear(1536, num_classes),
    )

    colab_model.load_state_dict(state_dict)
    colab_model = colab_model.to(device)
    colab_model.eval()

    logger.info(
        "Loaded Colab EfficientNetB3 (binary, %d classes) from %s",
        num_classes, path,
    )
    return colab_model


# ──────────────────────────────────────────────────────────────
# Binary vision model wrapper (Colab checkpoint)
# ──────────────────────────────────────────────────────────────

# Classes for the binary Colab model
COLAB_CLASSES = ["normal", "leukemia"]  # 0=HEM, 1=ALL


class ColabVisionModel:
    """
    Inference wrapper for the Colab-trained binary EfficientNetB3.

    Loads ``best_model_10ep.pth`` (or any compatible checkpoint) and
    exposes a ``predict_image()`` interface that returns the same dict
    format as ``ProprietaryModel.predict()``.

    Usage::

        from backend.models.vision.efficientnet import ColabVisionModel

        vision = ColabVisionModel("backend/models/best_model_10ep.pth")
        if vision.is_loaded:
            result = vision.predict_image(image_path="smear.jpg")
    """

    def __init__(
        self,
        path: str | Path,
        device: str = "cpu",
        dropout: float = 0.3,
    ) -> None:
        self._path = Path(path)
        self._device = device
        self._dropout = dropout
        self._model: torch.nn.Module | None = None
        self._loaded = False
        self._try_load()

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def _try_load(self) -> None:
        if not self._path.exists():
            logger.warning(
                "Colab vision model not found at %s — inference unavailable", self._path
            )
            return
        try:
            self._model = load_colab_model(
                self._path, device=self._device, dropout=self._dropout
            )
            self._loaded = True
        except Exception as exc:
            logger.error("Failed to load Colab vision model: %s", exc)

    def predict_image(
        self,
        image_path: str | Path | None = None,
        image_tensor: "torch.Tensor | None" = None,
    ) -> "dict[str, Any]":
        """
        Run inference on a blood smear image.

        Provide exactly one of ``image_path`` or ``image_tensor``.

        Args:
            image_path:    Path to JPEG/PNG image.
            image_tensor:  Pre-processed tensor (1, 3, 300, 300).

        Returns:
            dict compatible with DiagnosticResult fields:
            leukemia_probability, leukemia_type, risk_level,
            confidence_score, key_findings, recommendations, model_version.
        """
        if not self._loaded or self._model is None:
            return self._unavailable_result()

        try:
            tensor = self._prepare_tensor(image_path, image_tensor)
            with torch.no_grad():
                logits = self._model(tensor)
                probs = torch.nn.functional.softmax(logits, dim=1).squeeze(0)

            leukemia_prob = float(probs[1].item())
            normal_prob   = float(probs[0].item())
            confidence    = float(probs.max().item())
            risk_level    = self._classify_risk(leukemia_prob)

            return {
                "leukemia_probability": leukemia_prob,
                "leukemia_type":        "ALL" if leukemia_prob >= 0.5 else None,
                "risk_level":           risk_level,
                "confidence_score":     confidence,
                "key_findings": [
                    f"Вероятность лейкемии (ALL): {leukemia_prob:.1%}",
                    f"Вероятность нормы: {normal_prob:.1%}",
                ],
                "recommendations":      self._generate_recommendation(risk_level),
                "model_version":        "efficientnet_b3_colab_v1",
            }
        except Exception as exc:
            logger.error("Vision inference error: %s", exc)
            return self._unavailable_result()

    def _prepare_tensor(
        self,
        image_path: "str | Path | None",
        image_tensor: "torch.Tensor | None",
    ) -> "torch.Tensor":
        if image_tensor is not None:
            return image_tensor.to(self._device)

        if image_path is None:
            raise ValueError("Provide image_path or image_tensor")

        from PIL import Image as PILImage  # lazy import

        transform = transforms.Compose([
            transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ])
        img = PILImage.open(image_path).convert("RGB")
        return transform(img).unsqueeze(0).to(self._device)

    @staticmethod
    def _classify_risk(probability: float) -> str:
        if probability >= 0.7:
            return "HIGH"
        elif probability >= 0.4:
            return "MEDIUM"
        return "LOW"

    @staticmethod
    def _generate_recommendation(risk_level: str) -> str:
        recs = {
            "LOW":    "Признаков лейкемии не обнаружено. Плановое наблюдение.",
            "MEDIUM": "Обнаружены подозрительные изменения. Рекомендуется повторный анализ и периферический мазок.",
            "HIGH":   "Высокий риск ALL. Немедленно направьте на биопсию костного мозга и консультацию гематолога.",
        }
        return recs.get(risk_level, "")

    def predict_image_with_gradcam(
        self,
        image_path: "str | Path | None" = None,
        image_tensor: "torch.Tensor | None" = None,
    ) -> "tuple[dict[str, Any], str | None]":
        """
        Run inference and generate a Grad-CAM heatmap overlay.

        Returns:
            (result_dict, gradcam_b64)  where gradcam_b64 is a base64-encoded
            PNG string, or None if Grad-CAM generation failed.
        """
        if not self._loaded or self._model is None:
            return self._unavailable_result(), None

        try:
            tensor = self._prepare_tensor(image_path, image_tensor)
        except Exception as exc:
            logger.error("Image preparation failed: %s", exc)
            return self._unavailable_result(), None

        # --- inference ---
        with torch.no_grad():
            logits = self._model(tensor)
            probs = torch.nn.functional.softmax(logits, dim=1).squeeze(0)

        leukemia_prob = float(probs[1].item())
        normal_prob   = float(probs[0].item())
        confidence    = float(probs.max().item())
        risk_level    = self._classify_risk(leukemia_prob)
        target_class  = int(probs.argmax().item())

        result = {
            "leukemia_probability": leukemia_prob,
            "leukemia_type":        "ALL" if leukemia_prob >= 0.5 else None,
            "risk_level":           risk_level,
            "confidence_score":     confidence,
            "key_findings": [
                f"Вероятность лейкемии (ALL): {leukemia_prob:.1%}",
                f"Вероятность нормы: {normal_prob:.1%}",
            ],
            "recommendations":      self._generate_recommendation(risk_level),
            "model_version":        "efficientnet_b3_colab_v1",
        }

        gradcam_b64 = self._generate_gradcam_b64(tensor, target_class)
        return result, gradcam_b64

    def _generate_gradcam_b64(
        self,
        tensor: "torch.Tensor",
        target_class: int,
    ) -> "str | None":
        """
        Compute Grad-CAM for the given tensor and class index.

        Returns base64-encoded PNG heatmap overlay, or None on failure.
        """
        try:
            import base64
            import cv2

            gradients: dict[str, torch.Tensor] = {}
            activations: dict[str, torch.Tensor] = {}

            target_layer = self._model.features[-1]  # type: ignore[attr-defined]

            fwd = target_layer.register_forward_hook(
                lambda _m, _i, o: activations.__setitem__("feat", o.detach())
            )
            bwd = target_layer.register_full_backward_hook(
                lambda _m, _gi, go: gradients.__setitem__("feat", go[0].detach())
            )

            tensor_grad = tensor.requires_grad_(True)
            self._model.eval()
            logits = self._model(tensor_grad)
            self._model.zero_grad()
            logits[0, target_class].backward()

            fwd.remove()
            bwd.remove()

            if "feat" not in gradients or "feat" not in activations:
                return None

            grad = gradients["feat"]        # (1, C, H, W)
            act  = activations["feat"]      # (1, C, H, W)

            weights = grad.mean(dim=(2, 3), keepdim=True)
            cam = torch.nn.functional.relu((weights * act).sum(dim=1)).squeeze().cpu().numpy()

            if cam.max() > 0:
                cam = cam / cam.max()

            cam_u8 = (cam * 255).astype(np.uint8)
            cam_resized = cv2.resize(cam_u8, (IMAGE_SIZE, IMAGE_SIZE))
            heatmap = cv2.applyColorMap(cam_resized, cv2.COLORMAP_JET)

            _, buf = cv2.imencode(".png", heatmap)
            return base64.b64encode(buf).decode()

        except Exception as exc:
            logger.warning("Grad-CAM generation failed: %s", exc)
            return None

    @staticmethod
    def _unavailable_result() -> "dict[str, Any]":
        return {
            "leukemia_probability": 0.0,
            "leukemia_type":        None,
            "risk_level":           "UNAVAILABLE",
            "confidence_score":     0.0,
            "key_findings":         [],
            "recommendations":      "Vision model not loaded.",
            "model_version":        "unavailable",
        }


# ──────────────────────────────────────────────────────────────
# Quick smoke test
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    model = BloodSmearClassifier()
    print(model)
    print(f"\nConfig: {model.get_config()}")

    # Forward pass smoke test
    batch = torch.randn(2, 3, IMAGE_SIZE, IMAGE_SIZE)
    logits = model(batch)
    probs  = model.predict_proba(batch)
    preds, conf = model.predict(batch)

    print(f"\nForward: input={tuple(batch.shape)}  logits={tuple(logits.shape)}")
    print(f"Probs:   {probs.numpy().round(3)}")
    print(f"Preds:   {[CLASSES[i] for i in preds.tolist()]}  conf={conf.tolist()}")

    # Grad-CAM smoke test
    single = torch.randn(1, 3, IMAGE_SIZE, IMAGE_SIZE)
    cam = model.generate_gradcam(single, target_class=0)
    print(f"\nGrad-CAM: shape={cam.shape}  min={cam.min():.3f}  max={cam.max():.3f}")
    print("\nSmoke test passed.")
