"""Negation-preserving NLP preprocessing and leakage-free dataset splitting.

Key design choices:
1. Missing/malformed inputs (None, NaN, non-string, whitespace-only) are handled
   gracefully without raising exceptions.
2. Contractions containing negation (e.g., don't, isn't, can't, won't) are expanded
   BEFORE punctuation stripping so negation signals are never deleted.
3. Negation words (not, no, nor, never, none, nothing, neither, nowhere, cannot,
   without, hardly, barely, scarcely, zero, lack) are strictly PRESERVED during
   stop-word filtering.
4. Scoped negation tagging appends 'neg_<token>' to the next two content tokens
   following a negation word within a clause, preserving polarity inversions like
   'not reliable' vs 'reliable'.
5. Exact deduplication runs BEFORE train/validation/test splitting, and split
   verification asserts zero normalized-text overlap and zero template_group overlap.
"""
from __future__ import annotations

import csv
import math
import re
from pathlib import Path
from typing import Iterable

from sklearn.model_selection import StratifiedGroupKFold, StratifiedShuffleSplit

NEGATION_WORDS: frozenset[str] = frozenset(
    {
        "no",
        "not",
        "nor",
        "never",
        "none",
        "nothing",
        "neither",
        "nowhere",
        "cannot",
        "without",
        "hardly",
        "barely",
        "scarcely",
        "zero",
        "lack",
        "lacking",
    }
)

# Standard English function words EXCLUDING negation cues
STOPWORDS_NON_NEGATION: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "while",
        "of",
        "at",
        "by",
        "for",
        "with",
        "about",
        "against",
        "between",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "to",
        "from",
        "up",
        "down",
        "in",
        "out",
        "on",
        "off",
        "over",
        "under",
        "again",
        "further",
        "then",
        "once",
        "here",
        "there",
        "when",
        "where",
        "why",
        "how",
        "all",
        "any",
        "both",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "only",
        "own",
        "same",
        "so",
        "than",
        "too",
        "very",
        "just",
        "also",
        "am",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "having",
        "do",
        "does",
        "did",
        "doing",
        "will",
        "would",
        "shall",
        "should",
        "can",
        "could",
        "may",
        "might",
        "must",
        "i",
        "me",
        "my",
        "myself",
        "we",
        "our",
        "ours",
        "ourselves",
        "you",
        "your",
        "yours",
        "yourself",
        "he",
        "him",
        "his",
        "she",
        "her",
        "hers",
        "it",
        "its",
        "itself",
        "they",
        "them",
        "their",
        "theirs",
        "what",
        "which",
        "who",
        "whom",
        "this",
        "that",
        "these",
        "those",
        "as",
        "until",
        "because",
    }
)

CLAUSE_BREAK_RE = re.compile(r"[,.;:!?]+")
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
TOKEN_RE = re.compile(r"[a-z0-9]+")

CONTRACTION_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bcan't\b", re.IGNORECASE), "cannot"),
    (re.compile(r"\bwon't\b", re.IGNORECASE), "will not"),
    (re.compile(r"\bshan't\b", re.IGNORECASE), "shall not"),
    (re.compile(r"\bain't\b", re.IGNORECASE), "is not"),
    (re.compile(r"n't\b", re.IGNORECASE), " not"),
    (re.compile(r"'re\b", re.IGNORECASE), " are"),
    (re.compile(r"'ve\b", re.IGNORECASE), " have"),
    (re.compile(r"'ll\b", re.IGNORECASE), " will"),
    (re.compile(r"'d\b", re.IGNORECASE), " would"),
    (re.compile(r"'m\b", re.IGNORECASE), " am"),
    (re.compile(r"'s\b", re.IGNORECASE), ""),
)


def load_csv_records(path: Path) -> list[dict[str, str]]:
    """Read a UTF-8 CSV file into a list of dictionaries."""
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def is_valid_text(value: object) -> bool:
    """Return True if value is a non-missing string containing alphanumeric characters."""
    if value is None:
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    text = str(value).strip()
    if not text:
        return False
    return bool(re.search(r"[a-zA-Z0-9]", text))


def normalize_raw_text(value: object) -> str:
    """Normalize text for deduplication and contraction expansion."""
    if not is_valid_text(value):
        return ""
    text = str(value)
    text = URL_RE.sub(" ", text)
    text = EMAIL_RE.sub(" ", text)
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.lower()
    for pattern, replacement in CONTRACTION_MAP:
        text = pattern.sub(replacement, text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_and_tokenize(value: object, tag_negation_scope: bool = True) -> list[str]:
    """Normalize, remove non-negation stopwords, and preserve/tag negation scope."""
    normalized = normalize_raw_text(value)
    if not normalized:
        return []

    tokens_out: list[str] = []
    # Split on clause punctuation so negation scope resets at clause boundaries
    for clause in CLAUSE_BREAK_RE.split(normalized):
        clause = clause.strip()
        if not clause:
            continue
        raw_tokens = TOKEN_RE.findall(clause)
        neg_window = 0
        for tok in raw_tokens:
            if tok in NEGATION_WORDS:
                tokens_out.append(tok)
                neg_window = 2
                continue
            if tok in STOPWORDS_NON_NEGATION:
                continue
            if len(tok) == 1 and not tok.isdigit():
                continue
            tokens_out.append(tok)
            if tag_negation_scope and neg_window > 0:
                tokens_out.append(f"neg_{tok}")
                neg_window -= 1

    return tokens_out


def preprocess_text(value: object, tag_negation_scope: bool = True) -> str:
    """Return space-joined normalized tokens suitable for TF-IDF vectorizers."""
    return " ".join(normalize_and_tokenize(value, tag_negation_scope=tag_negation_scope))


def preprocess_corpus(texts: Iterable[object], tag_negation_scope: bool = True) -> list[str]:
    """Preprocess an iterable of texts deterministically."""
    return [preprocess_text(t, tag_negation_scope=tag_negation_scope) for t in texts]


def deduplicate_records(
    records: list[dict[str, str]],
    text_col: str = "text",
) -> tuple[list[dict[str, str]], dict[str, int]]:
    """Drop missing/malformed texts and exact normalized duplicates prior to splitting."""
    initial_rows = len(records)
    seen: set[str] = set()
    clean: list[dict[str, str]] = []
    malformed_dropped = 0
    duplicates_dropped = 0

    for row in records:
        raw_val = row.get(text_col)
        if not is_valid_text(raw_val):
            malformed_dropped += 1
            continue
        norm_key = normalize_raw_text(raw_val)
        if not norm_key:
            malformed_dropped += 1
            continue
        if norm_key in seen:
            duplicates_dropped += 1
            continue
        seen.add(norm_key)
        clean.append(row)

    return clean, {
        "initial_rows": initial_rows,
        "malformed_dropped": malformed_dropped,
        "duplicates_dropped": duplicates_dropped,
        "clean_rows": len(clean),
    }


def split_stratified_records(
    records: list[dict[str, str]],
    label_col: str,
    val_size: float = 0.15,
    test_size: float = 0.15,
    random_state: int = 42,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Stratified 70/15/15 split by label_col."""
    labels = [r[label_col] for r in records]
    holdout_frac = val_size + test_size
    splitter1 = StratifiedShuffleSplit(n_splits=1, test_size=holdout_frac, random_state=random_state)
    train_idx, holdout_idx = next(splitter1.split(records, labels))
    train_rows = [records[i] for i in train_idx]
    holdout_rows = [records[i] for i in holdout_idx]

    holdout_labels = [r[label_col] for r in holdout_rows]
    rel_test = test_size / holdout_frac
    splitter2 = StratifiedShuffleSplit(n_splits=1, test_size=rel_test, random_state=random_state)
    val_idx, test_idx = next(splitter2.split(holdout_rows, holdout_labels))
    val_rows = [holdout_rows[i] for i in val_idx]
    test_rows = [holdout_rows[i] for i in test_idx]
    return train_rows, val_rows, test_rows


def split_grouped_records(
    records: list[dict[str, str]],
    label_col: str,
    group_col: str = "template_group",
    random_state: int = 42,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Stratified group-disjoint ~67/16.7/16.7 split preventing template leakage."""
    labels = [r[label_col] for r in records]
    groups = [r[group_col] for r in records]
    sgkf = StratifiedGroupKFold(n_splits=6, shuffle=True, random_state=random_state)
    fold_assignments = [-1] * len(records)
    for fold_id, (_, fold_idx) in enumerate(sgkf.split(records, labels, groups)):
        for idx in fold_idx:
            fold_assignments[idx] = fold_id

    test_rows = [records[i] for i, f in enumerate(fold_assignments) if f == 0]
    val_rows = [records[i] for i, f in enumerate(fold_assignments) if f == 1]
    train_rows = [records[i] for i, f in enumerate(fold_assignments) if f >= 2]
    return train_rows, val_rows, test_rows


def verify_no_leakage(
    train_rows: list[dict[str, str]],
    val_rows: list[dict[str, str]],
    test_rows: list[dict[str, str]],
    text_col: str = "text",
    group_col: str | None = None,
) -> dict[str, int]:
    """Verify zero normalized text overlap and zero group overlap across splits."""
    train_texts = {normalize_raw_text(r[text_col]) for r in train_rows}
    val_texts = {normalize_raw_text(r[text_col]) for r in val_rows}
    test_texts = {normalize_raw_text(r[text_col]) for r in test_rows}

    overlap_tv = len(train_texts & val_texts)
    overlap_tt = len(train_texts & test_texts)
    overlap_vt = len(val_texts & test_texts)
    assert overlap_tv == 0 and overlap_tt == 0 and overlap_vt == 0, (
        f"Text leakage detected across splits: tv={overlap_tv}, tt={overlap_tt}, vt={overlap_vt}"
    )

    group_overlap = 0
    if group_col and train_rows and group_col in train_rows[0]:
        tg = {r[group_col] for r in train_rows}
        vg = {r[group_col] for r in val_rows}
        xg = {r[group_col] for r in test_rows}
        group_overlap = len(tg & vg) + len(tg & xg) + len(vg & xg)
        assert group_overlap == 0, f"Group leakage detected across splits: {group_overlap}"

    return {
        "train_val_text_overlap": overlap_tv,
        "train_test_text_overlap": overlap_tt,
        "val_test_text_overlap": overlap_vt,
        "group_overlap": group_overlap,
    }
