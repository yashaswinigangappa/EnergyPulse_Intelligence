"""Filtered reporting and CSV/PDF export endpoints."""
from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from backend.middleware.auth import error_response, require_roles
from backend.models.db import get_db
from backend.services.report_service import (
    LATEST_SENTIMENT_JOIN,
    build_feedback_filters,
    render_csv_report,
    render_pdf_report,
)
from backend.services.validation import parse_pagination, parse_report_filters

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.get("")
@require_roles("admin", "analyst")
def get_reports():
    filters, errors = parse_report_filters(request.args)
    if errors:
        return error_response(422, "VALIDATION_ERROR", "Invalid report filter parameters.", errors)

    page, per_page = parse_pagination(request.args)
    offset = (page - 1) * per_page
    where_sql, params = build_feedback_filters(filters)

    db = get_db()
    summary = db.query_one(
        f"""
        SELECT
          COUNT(*) AS total,
          SUM(CASE WHEN sr.sentiment = 'positive' THEN 1 ELSE 0 END) AS positive,
          SUM(CASE WHEN sr.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative,
          SUM(CASE WHEN sr.sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        {where_sql}
        """,
        params,
    ) or {}

    rows = db.query_all(
        f"""
        SELECT f.feedback_id, f.feedback_text, f.source, f.state, f.district,
               f.issue_category, f.submitted_at,
               sr.sentiment, sr.confidence, sr.model_version
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        {where_sql}
        ORDER BY f.submitted_at DESC, f.feedback_id DESC
        LIMIT %s OFFSET %s
        """,
        [*params, per_page, offset],
    )
    for r in rows:
        r["submitted_at"] = str(r["submitted_at"])
        if r.get("confidence") is not None:
            r["confidence"] = float(r["confidence"])

    total = int(summary.get("total") or 0)
    return jsonify(
        {
            "summary": {
                "total": total,
                "positive": int(summary.get("positive") or 0),
                "negative": int(summary.get("negative") or 0),
                "neutral": int(summary.get("neutral") or 0),
            },
            "items": rows,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "total_pages": max(1, (total + per_page - 1) // per_page),
            },
            "filters": filters,
        }
    ), 200


@reports_bp.post("/export")
@require_roles("admin", "analyst")
def export_report():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error_response(400, "INVALID_JSON", "Request body must be JSON.")

    export_format = str(payload.get("format", "csv")).strip().lower()
    if export_format not in {"csv", "pdf"}:
        return error_response(422, "VALIDATION_ERROR", "format must be 'csv' or 'pdf'.")

    filters, errors = parse_report_filters(payload)
    if errors:
        return error_response(422, "VALIDATION_ERROR", "Invalid export filter parameters.", errors)

    where_sql, params = build_feedback_filters(filters)
    db = get_db()
    rows = db.query_all(
        f"""
        SELECT f.feedback_id, f.feedback_text, f.source, f.state, f.district,
               f.issue_category, f.submitted_at,
               sr.sentiment, sr.confidence, sr.model_version
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        {where_sql}
        ORDER BY f.submitted_at DESC, f.feedback_id DESC
        LIMIT 5000
        """,
        params,
    )

    if export_format == "csv":
        data = render_csv_report(rows)
        return Response(
            data,
            status=200,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="energypulse_report.csv"'},
        )

    pdf_bytes = render_pdf_report(rows, filters)
    return Response(
        pdf_bytes,
        status=200,
        mimetype="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="energypulse_report.pdf"'},
    )
