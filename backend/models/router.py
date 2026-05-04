"""Model router — selects between Ollama, proprietary CBC model, and vision model."""

import logging
from enum import Enum
from pathlib import Path
from typing import Any

from backend.config import settings

logger = logging.getLogger(__name__)


class ModelType(str, Enum):
    OLLAMA = "ollama"
    PROPRIETARY = "proprietary"
    VISION = "vision"
    AUTO = "auto"


class ModelRouter:
    """
    Routes inference requests to the appropriate backend model.

    AUTO strategy (CBC input):   prefers proprietary if loaded, falls back to Ollama.
    AUTO strategy (image input): uses vision model if loaded, falls back to Ollama.
    """

    def __init__(self) -> None:
        from backend.models.ollama_client import OllamaClient
        from backend.models.proprietary import ProprietaryModel
        from backend.models.vision.efficientnet import ColabVisionModel

        self._ollama = OllamaClient()
        self._proprietary = ProprietaryModel()
        self._vision = ColabVisionModel(
            path=settings.VISION_MODEL_PATH,
            device="cpu",
        )
        if self._vision.is_loaded:
            logger.info(
                "Vision model ready: %s (binary EfficientNetB3, 2 classes)",
                settings.VISION_MODEL_PATH,
            )
        else:
            logger.warning("Vision model not loaded — image inference unavailable")

    @property
    def vision_model(self) -> "ColabVisionModel":
        return self._vision

    async def predict(
        self,
        normalized_cbc: dict[str, float],
        model_type: ModelType = ModelType.AUTO,
    ) -> dict[str, Any]:
        """
        Route CBC-based prediction to the selected model.

        Args:
            normalized_cbc: Normalized CBC field dict.
            model_type: Which model to use.

        Returns:
            Prediction result dict including model_type and model_version.
        """
        effective_type = self._resolve_cbc_model(model_type)
        logger.info("Routing CBC inference to model=%s", effective_type.value)

        if effective_type == ModelType.OLLAMA:
            result = await self._ollama.analyze_cbc(normalized_cbc)
            result["model_type"] = ModelType.OLLAMA.value
            result.setdefault("model_version", settings.OLLAMA_MODEL)
            result.setdefault("confidence_score", self._estimate_confidence(result))
        else:
            result = self._proprietary.predict(normalized_cbc)
            result["model_type"] = ModelType.PROPRIETARY.value

        return result

    def predict_image(
        self,
        image_path: str | Path | None = None,
        image_tensor: Any = None,
    ) -> dict[str, Any]:
        """
        Run image-based inference using the vision model.

        Args:
            image_path:   Path to JPEG/PNG blood smear image.
            image_tensor: Pre-processed tensor (1, 3, 300, 300).

        Returns:
            Prediction result dict, or unavailable result if model not loaded.
        """
        result = self._vision.predict_image(
            image_path=image_path,
            image_tensor=image_tensor,
        )
        result["model_type"] = ModelType.VISION.value
        return result

    def _resolve_cbc_model(self, model_type: ModelType) -> ModelType:
        if model_type == ModelType.AUTO:
            return (
                ModelType.PROPRIETARY
                if self._proprietary.is_loaded
                else ModelType.OLLAMA
            )
        if model_type == ModelType.VISION:
            # Vision model doesn't process CBC — fall back to Ollama
            logger.warning("VISION model type requested for CBC input — falling back to Ollama")
            return ModelType.OLLAMA
        return model_type

    @staticmethod
    def _estimate_confidence(ollama_result: dict[str, Any]) -> float:
        """Estimate confidence from Ollama probability output."""
        prob = ollama_result.get("leukemia_probability", 0.5)
        # Confidence is highest when model is decisive (near 0 or 1)
        return float(abs(prob - 0.5) * 2)
