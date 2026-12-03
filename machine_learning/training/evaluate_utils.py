"""Shared training and class-wise evaluation utilities for EnergyPulse ML models."""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC


def build_candidate_pipelines(min_df: int = 2) -> dict[str, Pipeline]:
    """Construct the three required baseline TF-IDF classifier pipelines."""
    def make_vectorizer() -> TfidfVectorizer:
        return TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=min_df,
            max_features=20000,
            sublinear_tf=True,
            token_pattern=r"(?u)\b\w+\b",
        )

    return {
        "multinomial_nb": Pipeline(
            [
                ("tfidf", make_vectorizer()),
                ("clf", MultinomialNB(alpha=0.5)),
            ]
        ),
        "logistic_regression": Pipeline(
            [
                ("tfidf", make_vectorizer()),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1500,
                        C=1.5,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        ),
        "linear_svm": Pipeline(
            [
                ("tfidf", make_vectorizer()),
                (
                    "clf",
                    SVC(
                        kernel="linear",
                        C=1.0,
                        class_weight="balanced",
                        probability=True,
                        random_state=42,
                    ),
                ),
            ]
        ),
    }


def evaluate_classifier(
    model: Pipeline,
    texts: list[str],
    y_true: list[str],
    labels: list[str],
) -> dict[str, Any]:
    """Evaluate accuracy, macro/weighted F1, per-class P/R/F1, and confusion matrix."""
    y_pred = model.predict(texts)
    acc = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0))
    report = classification_report(
        y_true,
        y_pred,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()

    per_class = {
        lbl: {
            "precision": round(float(report[lbl]["precision"]), 4),
            "recall": round(float(report[lbl]["recall"]), 4),
            "f1": round(float(report[lbl]["f1-score"]), 4),
            "support": int(report[lbl]["support"]),
        }
        for lbl in labels
    }

    return {
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "per_class": per_class,
        "confusion_matrix_labels": labels,
        "confusion_matrix": cm,
        "n_samples": len(y_true),
    }


def select_best_model_by_macro_f1(
    val_results: dict[str, dict[str, Any]],
) -> str:
    """Select the model with highest validation macro-F1 (class-wise performance)."""
    ranked = sorted(
        val_results.items(),
        key=lambda item: (item[1]["macro_f1"], item[1]["weighted_f1"], item[1]["accuracy"]),
        reverse=True,
    )
    return ranked[0][0]


def format_proba_summary(model: Pipeline, preprocessed_text: str) -> tuple[str, float, dict[str, float]]:
    """Compute real probability-based prediction from a fitted scikit-learn pipeline."""
    probs = model.predict_proba([preprocessed_text])[0]
    classes = [str(c) for c in model.classes_]
    best_idx = int(np.argmax(probs))
    prob_map = {cls: round(float(p), 6) for cls, p in zip(classes, probs)}
    return classes[best_idx], round(float(probs[best_idx]), 6), prob_map
