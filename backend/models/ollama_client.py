"""Wrapper around the Ollama local inference API."""

import logging
from typing import Any

import httpx

from backend.config import settings

logger = logging.getLogger(__name__)

_LEUKEMIA_SYSTEM_PROMPT = """You are a medical AI assistant specializing in leukemia diagnostics.
Analyze the Complete Blood Count (CBC) data provided and return a JSON response with:
{
  "leukemia_probability": float (0.0-1.0),
  "leukemia_type": string or null (e.g. "ALL", "AML", "CLL", "CML"),
  "risk_level": "LOW" | "MEDIUM" | "HIGH",
  "key_findings": [list of strings],
  "recommendations": string
}
Be precise, conservative, and always recommend confirmatory bone marrow biopsy for HIGH risk.
Return ONLY valid JSON, no markdown, no explanation outside JSON."""


class OllamaClient:
    """HTTP client for the Ollama local inference server."""

    def __init__(self) -> None:
        self._base_url = settings.OLLAMA_HOST
        self._model = settings.OLLAMA_MODEL
        self._timeout = settings.OLLAMA_TIMEOUT

    async def analyze_cbc(self, normalized_cbc: dict[str, float]) -> dict[str, Any]:
        """
        Send normalized CBC data to Ollama for leukemia screening.

        Args:
            normalized_cbc: Normalized CBC field values (see preprocessor).

        Returns:
            Parsed model response dict with leukemia assessment.

        Raises:
            httpx.HTTPError: On network/server failure.
            ValueError: If model returns unparseable JSON.
        """
        prompt = self._build_prompt(normalized_cbc)
        logger.info("Sending CBC to Ollama model=%s", self._model)

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/api/generate",
                json={
                    "model": self._model,
                    "prompt": prompt,
                    "system": _LEUKEMIA_SYSTEM_PROMPT,
                    "stream": False,
                    "format": "json",
                },
            )
            response.raise_for_status()

        raw = response.json()
        model_text = raw.get("response", "{}")

        import json

        try:
            result: dict[str, Any] = json.loads(model_text)
        except json.JSONDecodeError as exc:
            logger.error("Ollama returned invalid JSON: %s", model_text[:200])
            raise ValueError(f"Invalid JSON from Ollama: {exc}") from exc

        logger.info(
            "Ollama response: risk=%s probability=%.3f",
            result.get("risk_level"),
            result.get("leukemia_probability", 0.0),
        )
        return result

    def _build_prompt(self, cbc: dict[str, float]) -> str:
        lines = ["CBC Analysis Request:", ""]
        field_labels = {
            "wbc": "WBC (Лейкоциты, 10⁹/л)",
            "rbc": "RBC (Эритроциты, 10¹²/л)",
            "hgb": "HGB (Гемоглобин, г/л)",
            "hct": "HCT (Гематокрит, %)",
            "plt": "PLT (Тромбоциты, 10⁹/л)",
            "neut_pct": "Нейтрофилы (%)",
            "lymph_pct": "Лимфоциты (%)",
            "mono_pct": "Моноциты (%)",
            "eos_pct": "Эозинофилы (%)",
            "baso_pct": "Базофилы (%)",
        }
        for field, label in field_labels.items():
            value = cbc.get(field)
            if value is not None:
                lines.append(f"  {label}: {value:.2f}")
        lines.append("")
        lines.append("Please analyze for leukemia risk and return JSON.")
        return "\n".join(lines)

    async def health_check(self) -> bool:
        """Check if Ollama server is reachable."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self._base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False
