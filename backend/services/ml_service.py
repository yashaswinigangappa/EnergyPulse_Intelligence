"""ML inference service wrapping Phase 3 versioned sentiment & issue predictors."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from machine_learning.models.predictor import predict_feedback


class MLService:
    """Loads and invokes the Phase 3 sentiment and issue classification models."""

    def __init__(self, models_dir: Path) -> None:
        self.models_dir = models_dir

    def analyze(self, text: str) -> dict[str, Any]:
        return predict_feedback(text, models_dir=self.models_dir)
