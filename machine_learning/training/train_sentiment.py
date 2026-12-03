"""Train and evaluate Phase 3 Sentiment Classifiers (NB, Logistic Regression, SVM).

Uses real-world CC BY 4.0 OSF reviews (weak-supervision rating proxy) paired with
clearly labeled synthetic grid feedback. Evaluates real-world and synthetic test
splits separately as well as combined, selecting the best model by validation
macro-F1 (class-wise performance) rather than accuracy alone.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from machine_learning.preprocessing.text_preprocessor import (  # noqa: E402
    deduplicate_records,
    load_csv_records,
    preprocess_corpus,
    split_grouped_records,
    split_stratified_records,
    verify_no_leakage,
)
from machine_learning.training.evaluate_utils import (  # noqa: E402
    build_candidate_pipelines,
    evaluate_classifier,
    select_best_model_by_macro_f1,
)

SENTIMENT_LABELS = ["negative", "neutral", "positive"]
MODEL_VERSION = "sentiment-v1.0.0"

DATASETS_DIR = REPO_ROOT / "machine_learning" / "datasets"
MODELS_DIR = REPO_ROOT / "machine_learning" / "models"
EVAL_DIR = REPO_ROOT / "machine_learning" / "evaluation"


def main() -> None:
    real_raw = load_csv_records(DATASETS_DIR / "realworld_energy_reviews_cleaned.csv")
    for row in real_raw:
        row["sentiment"] = row["weak_sentiment_from_rating"]
    real_rows, real_dedup_stats = deduplicate_records(real_raw, text_col="text")

    syn_raw = load_csv_records(DATASETS_DIR / "synthetic_energy_feedback.csv")
    syn_rows, syn_dedup_stats = deduplicate_records(syn_raw, text_col="text")

    real_train, real_val, real_test = split_stratified_records(real_rows, label_col="sentiment", random_state=42)
    syn_train, syn_val, syn_test = split_grouped_records(
        syn_rows, label_col="sentiment", group_col="template_group", random_state=42
    )

    real_leak = verify_no_leakage(real_train, real_val, real_test, text_col="text")
    syn_leak = verify_no_leakage(syn_train, syn_val, syn_test, text_col="text", group_col="template_group")

    train_rows = real_train + syn_train
    val_rows = real_val + syn_val
    test_rows = real_test + syn_test
    combined_leak = verify_no_leakage(train_rows, val_rows, test_rows, text_col="text")

    x_train = preprocess_corpus(r["text"] for r in train_rows)
    y_train = [r["sentiment"] for r in train_rows]

    x_val = preprocess_corpus(r["text"] for r in val_rows)
    y_val = [r["sentiment"] for r in val_rows]

    x_test_real = preprocess_corpus(r["text"] for r in real_test)
    y_test_real = [r["sentiment"] for r in real_test]

    x_test_syn = preprocess_corpus(r["text"] for r in syn_test)
    y_test_syn = [r["sentiment"] for r in syn_test]

    x_test_comb = preprocess_corpus(r["text"] for r in test_rows)
    y_test_comb = [r["sentiment"] for r in test_rows]

    candidates = build_candidate_pipelines(min_df=2)
    val_metrics: dict[str, dict] = {}
    test_metrics_real: dict[str, dict] = {}
    test_metrics_syn: dict[str, dict] = {}
    test_metrics_comb: dict[str, dict] = {}

    for name, pipe in candidates.items():
        pipe.fit(x_train, y_train)
        val_metrics[name] = evaluate_classifier(pipe, x_val, y_val, SENTIMENT_LABELS)
        test_metrics_real[name] = evaluate_classifier(pipe, x_test_real, y_test_real, SENTIMENT_LABELS)
        test_metrics_syn[name] = evaluate_classifier(pipe, x_test_syn, y_test_syn, SENTIMENT_LABELS)
        test_metrics_comb[name] = evaluate_classifier(pipe, x_test_comb, y_test_comb, SENTIMENT_LABELS)

    best_name = select_best_model_by_macro_f1(val_metrics)
    best_model = candidates[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    artifact = {
        "task": "sentiment_classification",
        "model_version": MODEL_VERSION,
        "selected_algorithm": best_name,
        "classes": SENTIMENT_LABELS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline": best_model,
        "preprocessing_config": {"tag_negation_scope": True},
        "dataset_provenance": {
            "realworld": "OSF Household Energy App Reviews (CC BY 4.0, weak star-rating proxy)",
            "synthetic": "EnergyPulse synthetic grid feedback (is_synthetic=True)",
        },
    }
    model_path = MODELS_DIR / "sentiment_model.joblib"
    joblib.dump(artifact, model_path)

    report = {
        "model_version": MODEL_VERSION,
        "selected_algorithm": best_name,
        "selection_criterion": "validation_macro_f1",
        "splits": {
            "realworld_dedup": real_dedup_stats,
            "synthetic_dedup": syn_dedup_stats,
            "train_rows": len(train_rows),
            "val_rows": len(val_rows),
            "test_realworld_rows": len(real_test),
            "test_synthetic_rows": len(syn_test),
            "test_combined_rows": len(test_rows),
            "leakage_checks": {
                "realworld": real_leak,
                "synthetic": syn_leak,
                "combined": combined_leak,
            },
        },
        "validation_metrics": val_metrics,
        "test_realworld_metrics": test_metrics_real,
        "test_synthetic_metrics": test_metrics_syn,
        "test_combined_metrics": test_metrics_comb,
    }
    metrics_path = EVAL_DIR / "sentiment_metrics.json"
    metrics_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"[train_sentiment] Selected '{best_name}' ({MODEL_VERSION}) by validation macro-F1.")
    for name in candidates:
        print(
            f"  - {name}: val_macro_f1={val_metrics[name]['macro_f1']}, "
            f"real_test_macro_f1={test_metrics_real[name]['macro_f1']} (acc={test_metrics_real[name]['accuracy']}), "
            f"comb_test_macro_f1={test_metrics_comb[name]['macro_f1']} (acc={test_metrics_comb[name]['accuracy']})"
        )
    print(f"[train_sentiment] Saved model -> {model_path}")
    print(f"[train_sentiment] Saved metrics -> {metrics_path}")


if __name__ == "__main__":
    main()
