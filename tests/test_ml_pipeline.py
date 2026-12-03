"""Tests for Phase 3 NLP preprocessing, leakage prevention, and versioned inference."""
from __future__ import annotations

import math

import pytest

from machine_learning.models.predictor import predict_feedback
from machine_learning.preprocessing.text_preprocessor import (
    deduplicate_records,
    is_valid_text,
    normalize_and_tokenize,
    preprocess_text,
    verify_no_leakage,
)


def test_handles_missing_and_malformed_text() -> None:
    assert not is_valid_text(None)
    assert not is_valid_text(float("nan"))
    assert not is_valid_text("   ")
    assert not is_valid_text("!!! ??? ---")
    assert preprocess_text(None) == ""
    assert preprocess_text("!!!") == ""


def test_preserves_negation_words_and_expands_contractions() -> None:
    tokens_1 = normalize_and_tokenize("Power hasn't returned and service is not reliable.")
    assert "not" in tokens_1
    assert "neg_returned" in tokens_1
    assert "neg_reliable" in tokens_1

    tokens_2 = normalize_and_tokenize("Never received a bill correction; no response from support.")
    assert "never" in tokens_2
    assert "no" in tokens_2
    assert "neg_received" in tokens_2
    assert "neg_response" in tokens_2


def test_deduplicate_and_leakage_checks() -> None:
    rows = [
        {"text": "Power cut in Pune!", "group": "g1"},
        {"text": "  power cut in pune! ", "group": "g1"},
        {"text": "   ", "group": "g2"},
        {"text": "Billing was accurate.", "group": "g3"},
    ]
    clean, stats = deduplicate_records(rows, text_col="text")
    assert stats["initial_rows"] == 4
    assert stats["malformed_dropped"] == 1
    assert stats["duplicates_dropped"] == 1
    assert len(clean) == 2

    leak = verify_no_leakage([clean[0]], [clean[1]], [], text_col="text", group_col="group")
    assert leak == {
        "train_val_text_overlap": 0,
        "train_test_text_overlap": 0,
        "val_test_text_overlap": 0,
        "group_overlap": 0,
    }


def test_predict_feedback_returns_real_probabilities_and_unseen_sentences() -> None:
    cases = [
        ("There have been frequent power cuts in our area for three days.", "negative", "power interruption"),
        ("The electricity service has been reliable this month.", "positive", "supply quality"),
        ("The scheduled maintenance is tomorrow.", "neutral", None),
        ("The electricity service has NOT been reliable this month.", "negative", None),
    ]
    for sentence, expected_sent, expected_issue in cases:
        res = predict_feedback(sentence)
        assert res["sentiment"] == expected_sent
        assert 0.0 < res["sentiment_confidence"] <= 1.0
        assert math.isclose(sum(res["sentiment_probabilities"].values()), 1.0, rel_tol=1e-4, abs_tol=1e-4)
        assert 0.0 < res["issue_confidence"] <= 1.0
        assert math.isclose(sum(res["issue_probabilities"].values()), 1.0, rel_tol=1e-4, abs_tol=1e-4)
        assert res["sentiment_model_version"] == "sentiment-v1.0.0"
        assert res["issue_model_version"] == "issue-v1.0.0"
        if expected_issue is not None:
            assert res["issue_category"] == expected_issue

    with pytest.raises(ValueError):
        predict_feedback("   ")
