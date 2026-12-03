"""Analytics endpoints computed directly from real stored database records."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.middleware.auth import error_response, require_roles
from backend.models.db import get_db
from backend.services.report_service import LATEST_SENTIMENT_JOIN, build_feedback_filters
from backend.services.validation import parse_report_filters

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")

DISCLAIMER_NOTE = (
    "Sentiment analysis reports what customers state in feedback and does not confirm physical outages or grid faults."
)


@analytics_bp.get("/dashboard")
@require_roles("admin", "analyst")
def dashboard():
    db = get_db()

    kpis = db.query_one(
        f"""
        SELECT
          COUNT(*) AS total_feedback,
          SUM(CASE WHEN f.source = 'synthetic' THEN 1 ELSE 0 END) AS synthetic_count,
          SUM(CASE WHEN f.source <> 'synthetic' THEN 1 ELSE 0 END) AS real_count,
          SUM(CASE WHEN sr.sentiment = 'positive' THEN 1 ELSE 0 END) AS positive_count,
          SUM(CASE WHEN sr.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_count,
          SUM(CASE WHEN sr.sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral_count,
          SUM(CASE WHEN sr.sentiment IS NULL THEN 1 ELSE 0 END) AS unanalyzed_count,
          AVG(sr.confidence) AS avg_confidence
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        """
    ) or {}

    sentiment_dist = db.query_all(
        f"""
        SELECT COALESCE(sr.sentiment, 'unanalyzed') AS sentiment, COUNT(*) AS count
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        GROUP BY COALESCE(sr.sentiment, 'unanalyzed')
        ORDER BY count DESC
        """
    )

    issue_dist = db.query_all(
        """
        SELECT COALESCE(issue_category, 'unspecified') AS issue_category, COUNT(*) AS count
        FROM feedback
        GROUP BY COALESCE(issue_category, 'unspecified')
        ORDER BY count DESC
        """
    )

    trends = db.query_all(
        f"""
        SELECT
          DATE_FORMAT(f.submitted_at, '%%Y-%%m-%%d') AS date,
          SUM(CASE WHEN sr.sentiment = 'positive' THEN 1 ELSE 0 END) AS positive,
          SUM(CASE WHEN sr.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative,
          SUM(CASE WHEN sr.sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral,
          COUNT(*) AS total
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        GROUP BY DATE_FORMAT(f.submitted_at, '%%Y-%%m-%%d')
        ORDER BY date ASC
        """
    )

    location_summary = db.query_all(
        f"""
        SELECT
          f.state,
          f.district,
          COUNT(*) AS total,
          SUM(CASE WHEN sr.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_count
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        GROUP BY f.state, f.district
        ORDER BY total DESC, f.state ASC, f.district ASC
        LIMIT 20
        """
    )

    recent_feedback = db.query_all(
        f"""
        SELECT f.feedback_id, f.feedback_text, f.source, f.state, f.district,
               f.issue_category, f.submitted_at,
               sr.sentiment, sr.confidence, sr.model_version
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        ORDER BY f.submitted_at DESC, f.feedback_id DESC
        LIMIT 10
        """
    )

    for r in recent_feedback:
        r["submitted_at"] = str(r["submitted_at"])
        if r.get("confidence") is not None:
            r["confidence"] = float(r["confidence"])

    total = int(kpis.get("total_feedback") or 0)
    return jsonify(
        {
            "kpis": {
                "total_feedback": total,
                "synthetic_count": int(kpis.get("synthetic_count") or 0),
                "real_count": int(kpis.get("real_count") or 0),
                "positive_count": int(kpis.get("positive_count") or 0),
                "negative_count": int(kpis.get("negative_count") or 0),
                "neutral_count": int(kpis.get("neutral_count") or 0),
                "unanalyzed_count": int(kpis.get("unanalyzed_count") or 0),
                "avg_confidence": round(float(kpis["avg_confidence"]), 4)
                if kpis.get("avg_confidence") is not None
                else None,
            },
            "sentiment_distribution": [
                {"sentiment": r["sentiment"], "count": int(r["count"])} for r in sentiment_dist
            ],
            "issue_distribution": [
                {"issue_category": r["issue_category"], "count": int(r["count"])} for r in issue_dist
            ],
            "trends": [
                {
                    "date": r["date"],
                    "positive": int(r["positive"] or 0),
                    "negative": int(r["negative"] or 0),
                    "neutral": int(r["neutral"] or 0),
                    "total": int(r["total"] or 0),
                }
                for r in trends
            ],
            "location_summary": [
                {
                    "state": r["state"],
                    "district": r["district"],
                    "total": int(r["total"] or 0),
                    "negative_count": int(r["negative_count"] or 0),
                }
                for r in location_summary
            ],
            "recent_feedback": recent_feedback,
            "disclaimer": DISCLAIMER_NOTE,
        }
    ), 200


@analytics_bp.get("/sentiment-trends")
@require_roles("admin", "analyst")
def sentiment_trends():
    filters, errors = parse_report_filters(request.args)
    if errors:
        return error_response(422, "VALIDATION_ERROR", "Invalid filter parameters.", errors)

    where_sql, params = build_feedback_filters(filters)
    db = get_db()
    rows = db.query_all(
        f"""
        SELECT
          DATE_FORMAT(f.submitted_at, '%%Y-%%m-%%d') AS date,
          SUM(CASE WHEN sr.sentiment = 'positive' THEN 1 ELSE 0 END) AS positive,
          SUM(CASE WHEN sr.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative,
          SUM(CASE WHEN sr.sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral,
          COUNT(*) AS total
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        {where_sql}
        GROUP BY DATE_FORMAT(f.submitted_at, '%%Y-%%m-%%d')
        ORDER BY date ASC
        """,
        params,
    )
    return jsonify(
        {
            "trends": [
                {
                    "date": r["date"],
                    "positive": int(r["positive"] or 0),
                    "negative": int(r["negative"] or 0),
                    "neutral": int(r["neutral"] or 0),
                    "total": int(r["total"] or 0),
                }
                for r in rows
            ],
            "disclaimer": DISCLAIMER_NOTE,
        }
    ), 200


@analytics_bp.get("/issues")
@require_roles("admin", "analyst")
def issue_analytics():
    filters, errors = parse_report_filters(request.args)
    if errors:
        return error_response(422, "VALIDATION_ERROR", "Invalid filter parameters.", errors)

    where_sql, params = build_feedback_filters(filters)
    db = get_db()
    rows = db.query_all(
        f"""
        SELECT
          COALESCE(f.issue_category, 'unspecified') AS issue_category,
          COUNT(*) AS total,
          SUM(CASE WHEN sr.sentiment = 'positive' THEN 1 ELSE 0 END) AS positive,
          SUM(CASE WHEN sr.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative,
          SUM(CASE WHEN sr.sentiment = 'neutral' THEN 1 ELSE 0 END) AS neutral,
          AVG(sr.confidence) AS avg_confidence
        FROM feedback f
        {LATEST_SENTIMENT_JOIN}
        {where_sql}
        GROUP BY COALESCE(f.issue_category, 'unspecified')
        ORDER BY total DESC
        """,
        params,
    )
    return jsonify(
        {
            "issues": [
                {
                    "issue_category": r["issue_category"],
                    "total": int(r["total"] or 0),
                    "positive": int(r["positive"] or 0),
                    "negative": int(r["negative"] or 0),
                    "neutral": int(r["neutral"] or 0),
                    "avg_confidence": round(float(r["avg_confidence"]), 4)
                    if r.get("avg_confidence") is not None
                    else None,
                }
                for r in rows
            ],
            "disclaimer": DISCLAIMER_NOTE,
        }
    ), 200
