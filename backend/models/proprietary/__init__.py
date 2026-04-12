"""Proprietary leukemia classification model — inference module."""

import logging
from pathlib import Path
from typing import Any

import numpy as np

from backend.config import settings

logger = logging.getLogger(__name__)

# CBC feature order must match training order
FEATURE_ORDER = [
    "wbc", "rbc", "hgb", "hct", "plt",
    "neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct",
]


class ProprietaryModel:
    """
    Wrapper for the in-house trained leukemia classifier.

    Falls back gracefully if model weights are not yet available,
    returning a clearly marked 'unavailable' result.
    """

    def __init__(self) -> None:
        self._model_path = Path(settings.PROPRIETARY_MODEL_PATH)
        self._version = settings.MODEL_VERSION
        self._model = None
        self._loaded = False
        self._try_load()

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def _try_load(self) -> None:
        weights_path = self._model_path / "model.pt"
        if not weights_path.exists():
            logger.warning(
                "Proprietary model weights not found at %s — inference unavailable", weights_path
            )
            return
        try:
            import torch

            self._model = torch.load(weights_path, map_location="cpu")
            self._model.eval()
            self._loaded = True
            logger.info("Proprietary model v%s loaded from %s", self._version, weights_path)
        except Exception as exc:
            logger.error("Failed to load proprietary model: %s", exc)

    def predict(self, normalized_cbc: dict[str, float]) -> dict[str, Any]:
        """
        Run inference on normalized CBC data.

        Args:
            normalized_cbc: Normalized CBC values.

        Returns:
            Prediction dict with probability, risk level, and confidence.
        """
        if not self._loaded or self._model is None:
            return self._unavailable_result()

        import torch

        features = np.array(
            [normalized_cbc.get(f, 0.0) for f in FEATURE_ORDER], dtype=np.float32
        )
        tensor = torch.from_numpy(features).unsqueeze(0)

        with torch.no_grad():
            logits = self._model(tensor)
            probs = torch.softmax(logits, dim=1).numpy()[0]

        leukemia_prob = float(probs[1]) if len(probs) > 1 else float(probs[0])
        risk_level = self._classify_risk(leukemia_prob)

        return {
            "leukemia_probability": leukemia_prob,
            "leukemia_type": self._infer_type(normalized_cbc, leukemia_prob),
            "risk_level": risk_level,
            "confidence_score": float(np.max(probs)),
            "key_findings": [],
            "recommendations": self._generate_recommendation(risk_level),
            "model_version": self._version,
        }

    @staticmethod
    def _classify_risk(probability: float) -> str:
        if probability >= 0.7:
            return "HIGH"
        elif probability >= 0.4:
            return "MEDIUM"
        return "LOW"

    @staticmethod
    def _infer_type(cbc: dict[str, float], probability: float) -> str | None:
        if probability < 0.4:
            return None
        wbc = cbc.get("wbc", 0)
        lymph = cbc.get("lymph_pct", 0)
        if wbc > 30 and lymph > 70:
            return "CLL"
        elif wbc > 50:
            return "CML"
        elif lymph > 80:
            return "ALL"
        return "AML"

    @staticmethod
    def _generate_recommendation(risk_level: str) -> str:
        recs = {
            "LOW": "Показатели в допустимых пределах. Рекомендуется плановый повторный анализ через 6 месяцев.",
            "MEDIUM": "Обнаружены отклонения. Рекомендуется дополнительное обследование: периферический мазок крови, повторный CBC через 2 недели.",
            "HIGH": "Высокий риск лейкемии. Немедленно направьте пациента на биопсию костного мозга и консультацию гематолога.",
        }
        return recs.get(risk_level, "")

    @staticmethod
    def _unavailable_result() -> dict[str, Any]:
        return {
            "leukemia_probability": 0.0,
            "leukemia_type": None,
            "risk_level": "UNAVAILABLE",
            "confidence_score": 0.0,
            "key_findings": [],
            "recommendations": "Proprietary model not loaded. Use Ollama for inference.",
            "model_version": "unavailable",
        }
