"""Model router — selects between Ollama and proprietary model."""

import logging
from enum import Enum
from typing import Any

from backend.config import settings

logger = logging.getLogger(__name__)


class ModelType(str, Enum):
    OLLAMA = "ollama"
    PROPRIETARY = "proprietary"
    AUTO = "auto"


class ModelRouter:
    """
    Routes inference requests to the appropriate backend model.

    AUTO strategy: prefers proprietary if loaded, falls back to Ollama.
    """

    def __init__(self) -> None:
        from backend.models.ollama_client import OllamaClient
        from backend.models.proprietary import ProprietaryModel

        self._ollama = OllamaClient()
        self._proprietary = ProprietaryModel()

    async def predict(
        self,
        normalized_cbc: dict[str, float],
        model_type: ModelType = ModelType.AUTO,
    ) -> dict[str, Any]:
        """
        Route the prediction request to the selected model.

        Args:
            normalized_cbc: Normalized CBC field dict.
            model_type: Which model to use.

        Returns:
            Prediction result dict including model_type and model_version.
        """
        effective_type = self._resolve_model(model_type)
        logger.info("Routing to model=%s", effective_type.value)

        if effective_type == ModelType.OLLAMA:
            result = await self._ollama.analyze_cbc(normalized_cbc)
            result["model_type"] = ModelType.OLLAMA.value
            result.setdefault("model_version", settings.OLLAMA_MODEL)
            result.setdefault("confidence_score", self._estimate_confidence(result))
        else:
            result = self._proprietary.predict(normalized_cbc)
            result["model_type"] = ModelType.PROPRIETARY.value

        return result

    def _resolve_model(self, model_type: ModelType) -> ModelType:
        if model_type == ModelType.AUTO:
            return (
                ModelType.PROPRIETARY
                if self._proprietary.is_loaded
                else ModelType.OLLAMA
            )
        return model_type

    @staticmethod
    def _estimate_confidence(ollama_result: dict[str, Any]) -> float:
        """Estimate confidence from Ollama probability output."""
        prob = ollama_result.get("leukemia_probability", 0.5)
        # Confidence is highest when model is decisive (near 0 or 1)
        return float(abs(prob - 0.5) * 2)
