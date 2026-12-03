"""Versioned inference interface for EnergyPulse Sentiment and Issue models."""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from machine_learning.preprocessing.text_preprocessor import is_valid_text, preprocess_text  # noqa: E402
from machine_learning.training.evaluate_utils import format_proba_summary  # noqa: E402

MODELS_DIR = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def load_models(models_dir: Path = MODELS_DIR) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load saved versioned sentiment and issue model artifacts once."""
    sentiment_path = models_dir / "sentiment_model.joblib"
    issue_path = models_dir / "issue_model.joblib"
    if not sentiment_path.exists():
        raise FileNotFoundError(f"Sentiment model artifact not found: {sentiment_path}")
    if not issue_path.exists():
        raise FileNotFoundError(f"Issue model artifact not found: {issue_path}")
    return joblib.load(sentiment_path), joblib.load(issue_path)


def predict_feedback(text: str, models_dir: Path = MODELS_DIR) -> dict[str, Any]:
    """Predict sentiment and issue category with real probability-based confidence."""
    if not is_valid_text(text):
        raise ValueError("Input feedback text must be a non-empty string with alphanumeric content.")

    cleaned = preprocess_text(text, tag_negation_scope=True)
    if not cleaned:
        raise ValueError("Input feedback text yielded no valid tokens after preprocessing.")

    sent_art, issue_art = load_models(models_dir)
    sentiment, sent_conf, sent_probs = format_proba_summary(sent_art["pipeline"], cleaned)
    issue_cat, issue_conf, issue_probs = format_proba_summary(issue_art["pipeline"], cleaned)

    return {
        "input_text": text,
        "preprocessed_text": cleaned,
        "sentiment": sentiment,
        "sentiment_confidence": sent_conf,
        "sentiment_probabilities": sent_probs,
        "sentiment_model_version": sent_art["model_version"],
        "issue_category": issue_cat,
        "issue_confidence": issue_conf,
        "issue_probabilities": issue_probs,
        "issue_model_version": issue_art["model_version"],
        "model_version": f"{sent_art['model_version']}+{issue_art['model_version']}",
    }


def main() -> None:
    unseen_sentences = [
        "There have been frequent power cuts in our area for three days.",
        "The electricity service has been reliable this month.",
        "The scheduled maintenance is tomorrow.",
        "The electricity service has NOT been reliable this month.",
        "My bill was double the usual amount and no one fixed it.",
        "Voltage spikes damaged our refrigerator last night.",
        "Solar net metering credits showed up accurately on my bill.",
    ]
    results = [predict_feedback(s) for s in unseen_sentences]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
