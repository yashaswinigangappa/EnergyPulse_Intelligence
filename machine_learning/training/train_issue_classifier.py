"""Train and evaluate Phase 3 8-Class Issue Classifier independently.

Trains TF-IDF + Multinomial NB, Logistic Regression, and Calibrated Linear SVM
on the clearly labeled synthetic grid dataset using group-disjoint splits by
template_group so no phrasing structure leaks across train/val/test.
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
    verify_no_leakage,
)
from machine_learning.training.evaluate_utils import (  # noqa: E402
    build_candidate_pipelines,
    evaluate_classifier,
    format_proba_summary,
    select_best_model_by_macro_f1,
)

ISSUE_LABELS = [
    "billing",
    "customer service",
    "electricity pricing",
    "other",
    "power interruption",
    "renewable energy",
    "supply quality",
    "voltage fluctuation",
]
MODEL_VERSION = "issue-v1.0.0"

DATASETS_DIR = REPO_ROOT / "machine_learning" / "datasets"
MODELS_DIR = REPO_ROOT / "machine_learning" / "models"
EVAL_DIR = REPO_ROOT / "machine_learning" / "evaluation"


def main() -> None:
    syn_raw = load_csv_records(DATASETS_DIR / "synthetic_energy_feedback.csv")
    syn_rows, dedup_stats = deduplicate_records(syn_raw, text_col="text")

    train_rows, val_rows, test_rows = split_grouped_records(
        syn_rows, label_col="issue_category", group_col="template_group", random_state=42
    )
    leak_stats = verify_no_leakage(train_rows, val_rows, test_rows, text_col="text", group_col="template_group")

    x_train = preprocess_corpus(r["text"] for r in train_rows)
    y_train = [r["issue_category"] for r in train_rows]

    x_val = preprocess_corpus(r["text"] for r in val_rows)
    y_val = [r["issue_category"] for r in val_rows]

    x_test = preprocess_corpus(r["text"] for r in test_rows)
    y_test = [r["issue_category"] for r in test_rows]

    # min_df=1 keeps specialized single-occurrence domain terms across smaller 8-class splits
    candidates = build_candidate_pipelines(min_df=1)
    val_metrics: dict[str, dict] = {}
    test_metrics: dict[str, dict] = {}

    for name, pipe in candidates.items():
        pipe.fit(x_train, y_train)
        val_metrics[name] = evaluate_classifier(pipe, x_val, y_val, ISSUE_LABELS)
        test_metrics[name] = evaluate_classifier(pipe, x_test, y_test, ISSUE_LABELS)

    best_name = select_best_model_by_macro_f1(val_metrics)
    best_model = candidates[best_name]

    # Exploratory domain-shift check on 10 real-world OSF reviews (unlabeled for 8-class issue)
    real_rows = load_csv_records(DATASETS_DIR / "realworld_energy_reviews_cleaned.csv")[:10]
    exploratory_realworld = []
    for row in real_rows:
        prep = preprocess_corpus([row["text"]])[0]
        pred_lbl, pred_conf, _ = format_proba_summary(best_model, prep)
        exploratory_realworld.append(
            {
                "app_name": row["app_name"],
                "text_snippet": row["text"][:140],
                "predicted_issue": pred_lbl,
                "confidence": pred_conf,
                "note": "Unlabeled real-world OSF app review (exploratory domain-shift check only)",
            }
        )

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    artifact = {
        "task": "issue_classification",
        "model_version": MODEL_VERSION,
        "selected_algorithm": best_name,
        "classes": ISSUE_LABELS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline": best_model,
        "preprocessing_config": {"tag_negation_scope": True},
        "dataset_provenance": {
            "synthetic": "EnergyPulse synthetic grid feedback (is_synthetic=True); no public 8-class grid-issue ground-truth dataset available",
        },
    }
    model_path = MODELS_DIR / "issue_model.joblib"
    joblib.dump(artifact, model_path)

    report = {
        "model_version": MODEL_VERSION,
        "selected_algorithm": best_name,
        "selection_criterion": "validation_macro_f1",
        "warning": "Trained and evaluated solely on clearly labeled SYNTHETIC group-disjoint data. Metrics do not reflect real-world production accuracy.",
        "splits": {
            "dedup": dedup_stats,
            "train_rows": len(train_rows),
            "val_rows": len(val_rows),
            "test_rows": len(test_rows),
            "leakage_checks": leak_stats,
        },
        "validation_metrics": val_metrics,
        "test_metrics": test_metrics,
        "exploratory_realworld_sample": exploratory_realworld,
    }
    metrics_path = EVAL_DIR / "issue_metrics.json"
    metrics_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"[train_issue_classifier] Selected '{best_name}' ({MODEL_VERSION}) by validation macro-F1.")
    for name in candidates:
        print(
            f"  - {name}: val_macro_f1={val_metrics[name]['macro_f1']}, "
            f"test_macro_f1={test_metrics[name]['macro_f1']} (acc={test_metrics[name]['accuracy']})"
        )
    print(f"[train_issue_classifier] Saved model -> {model_path}")
    print(f"[train_issue_classifier] Saved metrics -> {metrics_path}")


if __name__ == "__main__":
    main()
