"""Shared request validation and pagination helpers for Flask endpoints."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

VALID_ISSUE_CATEGORIES: frozenset[str] = frozenset(
    {
        "power interruption",
        "billing",
        "voltage fluctuation",
        "supply quality",
        "customer service",
        "renewable energy",
        "electricity pricing",
        "other",
    }
)

VALID_SENTIMENTS: frozenset[str] = frozenset({"positive", "negative", "neutral"})
VALID_ROLES: frozenset[str] = frozenset({"admin", "analyst", "customer"})
VALID_SOURCES: frozenset[str] = frozenset({"web_portal", "csv_upload", "public_dataset", "synthetic"})

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > 190 or not EMAIL_RE.match(cleaned):
        return None
    return cleaned


def parse_iso_date(value: Any, field_name: str, errors: list[str]) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    raw = str(value).strip()
    try:
        datetime.strptime(raw, "%Y-%m-%d")
        return raw
    except ValueError:
        errors.append(f"{field_name} must use YYYY-MM-DD format.")
        return None


def parse_datetime_str(value: Any) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    raw = str(value).strip().replace("T", " ").rstrip("Z")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(raw[:19], fmt)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return None


def validate_feedback_payload(payload: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate feedback creation payload and return normalized values or errors."""
    errors: list[str] = []

    text = payload.get("feedback_text")
    if not isinstance(text, str) or len(text.strip()) < 5 or len(text.strip()) > 4000:
        errors.append("feedback_text must be between 5 and 4000 characters.")

    state = payload.get("state")
    if not isinstance(state, str) or not state.strip() or len(state.strip()) > 100:
        errors.append("state is required (max 100 characters).")

    district = payload.get("district")
    if not isinstance(district, str) or not district.strip() or len(district.strip()) > 100:
        errors.append("district is required (max 100 characters).")

    raw_issue = payload.get("issue_category")
    issue_category: str | None = None
    if raw_issue is not None and str(raw_issue).strip() != "":
        norm_issue = str(raw_issue).strip().lower()
        if norm_issue not in VALID_ISSUE_CATEGORIES:
            errors.append(f"issue_category must be one of: {', '.join(sorted(VALID_ISSUE_CATEGORIES))}.")
        else:
            issue_category = norm_issue

    raw_source = payload.get("source")
    source = "web_portal"
    if raw_source is not None and str(raw_source).strip() != "":
        norm_source = str(raw_source).strip().lower()
        if norm_source not in VALID_SOURCES:
            errors.append(f"source must be one of: {', '.join(sorted(VALID_SOURCES))}.")
        else:
            source = norm_source

    raw_ts = payload.get("submitted_at")
    submitted_at: str | None = None
    if raw_ts is not None and str(raw_ts).strip() != "":
        submitted_at = parse_datetime_str(raw_ts)
        if submitted_at is None:
            errors.append("submitted_at must be a valid ISO timestamp or YYYY-MM-DD HH:MM:SS.")

    if errors:
        return None, errors

    return {
        "feedback_text": " ".join(str(text).strip().split()),
        "state": " ".join(str(state).strip().split()),
        "district": " ".join(str(district).strip().split()),
        "issue_category": issue_category,
        "source": source,
        "submitted_at": submitted_at,
    }, []


def parse_pagination(args: dict[str, Any]) -> tuple[int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(100, max(1, int(args.get("per_page", 20))))
    except (TypeError, ValueError):
        per_page = 20
    return page, per_page


def parse_report_filters(raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Validate common analytics/report filter parameters."""
    errors: list[str] = []
    filters: dict[str, Any] = {}

    date_from = parse_iso_date(raw.get("date_from"), "date_from", errors)
    date_to = parse_iso_date(raw.get("date_to"), "date_to", errors)
    if date_from and date_to and date_from > date_to:
        errors.append("date_from cannot be after date_to.")
    if date_from:
        filters["date_from"] = date_from
    if date_to:
        filters["date_to"] = date_to

    for loc_field in ("state", "district"):
        val = raw.get(loc_field)
        if isinstance(val, str) and val.strip():
            filters[loc_field] = val.strip()[:100]

    sentiment = raw.get("sentiment")
    if isinstance(sentiment, str) and sentiment.strip():
        norm = sentiment.strip().lower()
        if norm not in VALID_SENTIMENTS:
            errors.append("sentiment must be positive, negative, or neutral.")
        else:
            filters["sentiment"] = norm

    issue = raw.get("issue_category")
    if isinstance(issue, str) and issue.strip():
        norm_issue = issue.strip().lower()
        if norm_issue not in VALID_ISSUE_CATEGORIES:
            errors.append("Invalid issue_category filter.")
        else:
            filters["issue_category"] = norm_issue

    source = raw.get("source")
    if isinstance(source, str) and source.strip():
        norm_src = source.strip().lower()
        if norm_src not in VALID_SOURCES:
            errors.append("Invalid source filter.")
        else:
            filters["source"] = norm_src

    search = raw.get("search")
    if isinstance(search, str) and search.strip():
        filters["search"] = search.strip()[:120]

    return filters, errors
