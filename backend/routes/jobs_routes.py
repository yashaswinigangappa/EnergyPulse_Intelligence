"""Controlled batch job endpoints: Sqoop import runner, pending ML scoring, and job status."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify

from backend.middleware.auth import error_response, require_roles
from backend.models.db import get_db

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api")


def _serialize_job(row: dict) -> dict:
    out = dict(row)
    for key in ("started_at", "completed_at"):
        if out.get(key) is not None:
            out[key] = str(out[key])
    return out


@jobs_bp.post("/sqoop/import")
@require_roles("admin")
def trigger_sqoop_import():
    """Admin-only controlled Sqoop import using fixed server-side configuration."""
    job_manager = current_app.extensions["job_manager"]
    try:
        job = job_manager.trigger_import()
    except RuntimeError as exc:
        return error_response(409, "JOB_ALREADY_RUNNING", str(exc))
    return jsonify(
        {
            "job": job,
            "message": "Controlled Sqoop import job started using server-defined configuration.",
        }
    ), 202


@jobs_bp.post("/jobs/analyze-pending")
@require_roles("admin")
def analyze_pending_feedback():
    """Run real Phase 3 ML models on feedback rows lacking sentiment_results."""
    db = get_db()
    ml_service = current_app.extensions["ml_service"]
    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    pending = db.query_all(
        """
        SELECT f.feedback_id, f.feedback_text
        FROM feedback f
        LEFT JOIN sentiment_results sr ON sr.feedback_id = f.feedback_id
        WHERE sr.result_id IS NULL
        ORDER BY f.feedback_id ASC
        """
    )

    processed = 0
    with db.transaction() as cur:
        for row in pending:
            pred = ml_service.analyze(row["feedback_text"])
            cur.execute(
                """
                INSERT INTO sentiment_results (feedback_id, sentiment, confidence, model_version, analyzed_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    row["feedback_id"],
                    pred["sentiment"],
                    round(float(pred["sentiment_confidence"]), 4),
                    pred["model_version"],
                    datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            processed += 1

        completed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            """
            INSERT INTO processing_jobs (job_type, job_status, started_at, completed_at, records_processed, error_message)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            ("ml_batch_inference", "completed", started_at, completed_at, processed, None),
        )
        job_id = int(cur.lastrowid)

    return jsonify({"job_id": job_id, "records_processed": processed}), 200


@jobs_bp.get("/jobs/<int:job_id>")
@require_roles("admin", "analyst")
def get_job_status(job_id: int):
    db = get_db()
    row = db.query_one(
        """
        SELECT job_id, job_type, job_status, started_at, completed_at, records_processed, error_message
        FROM processing_jobs
        WHERE job_id = %s
        """,
        (job_id,),
    )
    if not row:
        return error_response(404, "NOT_FOUND", f"Job #{job_id} not found.")
    return jsonify({"job": _serialize_job(row)}), 200


@jobs_bp.get("/jobs")
@require_roles("admin", "analyst")
def list_jobs():
    db = get_db()
    rows = db.query_all(
        """
        SELECT job_id, job_type, job_status, started_at, completed_at, records_processed, error_message
        FROM processing_jobs
        ORDER BY job_id DESC
        LIMIT 50
        """
    )
    return jsonify({"jobs": [_serialize_job(r) for r in rows]}), 200
