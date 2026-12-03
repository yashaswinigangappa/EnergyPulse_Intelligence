"""Feedback CRUD and live ML prediction endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify, request

from backend.middleware.auth import error_response, require_auth, require_roles
from backend.models.db import get_db
from backend.services.report_service import LATEST_SENTIMENT_JOIN, build_feedback_filters
from backend.services.validation import parse_pagination, parse_report_filters, validate_feedback_payload

feedback_bp = Blueprint("feedback", __name__, url_prefix="/api")


def _serialize_row(row: dict) -> dict:
    out = dict(row)
    for dt_key in ("submitted_at", "analyzed_at"):
        if out.get(dt_key) is not None:
            out[dt_key] = str(out[dt_key])
    if out.get("confidence") is not None:
        out["confidence"] = float(out["confidence"])
    return out


@feedback_bp.post("/feedback")
@require_auth
def submit_feedback():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response(400, "INVALID_JSON", "Request body must be valid JSON.")

    cleaned, errors = validate_feedback_payload(payload)
    if errors or cleaned is None:
        return error_response(422, "VALIDATION_ERROR", "Feedback validation failed.", errors)

    # Prevent customer callers from spoofing dataset provenance sources
    if g.current_user.get("role") == "customer":
        cleaned["source"] = "web_portal"

    ml_service = current_app.extensions["ml_service"]
    try:
        prediction = ml_service.analyze(cleaned["feedback_text"])
    except ValueError as exc:
        return error_response(422, "VALIDATION_ERROR", str(exc))

    submitted_at = cleaned["submitted_at"] or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db = get_db()
    with db.transaction() as cur:
        cur.execute(
            """
            INSERT INTO feedback (feedback_text, source, state, district, issue_category, submitted_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                cleaned["feedback_text"],
                cleaned["source"],
                cleaned["state"],
                cleaned["district"],
                cleaned["issue_category"],
                submitted_at,
            ),
        )
        feedback_id = int(cur.lastrowid)

        cur.execute(
            """
            INSERT INTO sentiment_results (feedback_id, sentiment, confidence, model_version, analyzed_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                feedback_id,
                prediction["sentiment"],
                round(float(prediction["sentiment_confidence"]), 4),
                prediction["model_version"],
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        result_id = int(cur.lastrowid)

    return jsonify(
        {
            "feedback": {
                "feedback_id": feedback_id,
                "feedback_text": cleaned["feedback_text"],
                "source": cleaned["source"],
                "state": cleaned["state"],
                "district": cleaned["district"],
                "issue_category": cleaned["issue_category"],
                "submitted_at": submitted_at,
            },
            "prediction": {
                "result_id": result_id,
                "sentiment": prediction["sentiment"],
                "confidence": prediction["sentiment_confidence"],
                "sentiment_probabilities": prediction["sentiment_probabilities"],
                "predicted_issue_category": prediction["issue_category"],
                "issue_confidence": prediction["issue_confidence"],
                "model_version": prediction["model_version"],
            },
            "disclaimer": "Sentiment and issue predictions reflect customer feedback text and do not confirm physical grid outages.",
        }
    ), 201


@feedback_bp.get("/feedback")
@require_roles("admin", "analyst")
def list_feedback():
    filters, errors = parse_report_filters(request.args)
    if errors:
        return error_response(422, "VALIDATION_ERROR", "Invalid query parameters.", errors)

    page, per_page = parse_pagination(request.args)
    offset = (page - 1) * per_page
    where_sql, params = build_feedback_filters(filters)

    db = get_db()
    count_row = db.query_one(
        f"SELECT COUNT(*) AS total FROM feedback f {LATEST_SENTIMENT_JOIN} {where_sql}",
        params,
    )
    total = int(count_row["total"]) if count_row else 0

    rows = db.query_all(
        f"""
        SELECT f.feedback_id, f.feedback_text, f.source, f.state, f.district,
               f.issue_category, f.submitted_at,
               sr.sentiment, sr.confidence, sr.model_version, sr.analyzed_at
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        {where_sql}
        ORDER BY f.submitted_at DESC, f.feedback_id DESC
        LIMIT %s OFFSET %s
        """,
        [*params, per_page, offset],
    )

    return jsonify(
        {
            "items": [_serialize_row(r) for r in rows],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "total_pages": max(1, (total + per_page - 1) // per_page),
            },
        }
    ), 200


@feedback_bp.get("/feedback/<int:feedback_id>")
@require_roles("admin", "analyst")
def get_feedback_detail(feedback_id: int):
    db = get_db()
    row = db.query_one(
        """
        SELECT feedback_id, feedback_text, source, state, district, issue_category, submitted_at
        FROM feedback
        WHERE feedback_id = %s
        """,
        (feedback_id,),
    )
    if not row:
        return error_response(404, "NOT_FOUND", f"Feedback #{feedback_id} not found.")

    predictions = db.query_all(
        """
        SELECT result_id, sentiment, confidence, model_version, analyzed_at
        FROM sentiment_results
        WHERE feedback_id = %s
        ORDER BY result_id DESC
        """,
        (feedback_id,),
    )
    return jsonify(
        {
            "feedback": _serialize_row(row),
            "predictions": [_serialize_row(p) for p in predictions],
        }
    ), 200


@feedback_bp.post("/analyze")
@require_auth
def analyze_text():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response(400, "INVALID_JSON", "Request body must be valid JSON.")

    text = payload.get("feedback_text") or payload.get("text")
    if not isinstance(text, str) or len(text.strip()) < 5 or len(text.strip()) > 4000:
        return error_response(
            422, "VALIDATION_ERROR", "feedback_text must be between 5 and 4000 characters."
        )

    ml_service = current_app.extensions["ml_service"]
    try:
        prediction = ml_service.analyze(text.strip())
    except ValueError as exc:
        return error_response(422, "VALIDATION_ERROR", str(exc))

    return jsonify(
        {
            "prediction": prediction,
            "disclaimer": "Sentiment analysis reflects customer feedback text and does not confirm physical grid outages.",
        }
    ), 200
