"""CSV upload endpoint with file validation, column checks, preview, duplicate detection, and import history."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request

from backend.middleware.auth import error_response, require_roles
from backend.models.db import get_db
from backend.services.validation import validate_feedback_payload

upload_bp = Blueprint("upload", __name__, url_prefix="/api")

REQUIRED_COLUMNS = {"feedback_text", "state", "district"}


def _dedup_key(text: str, state: str, district: str) -> tuple[str, str, str]:
    return (
        " ".join(text.strip().lower().split()),
        " ".join(state.strip().lower().split()),
        " ".join(district.strip().lower().split()),
    )


@upload_bp.post("/upload")
@require_roles("admin", "analyst")
def upload_csv():
    settings = current_app.extensions["settings"]
    mode = (request.form.get("mode") or request.args.get("mode") or "preview").strip().lower()
    if mode not in {"preview", "commit"}:
        return error_response(422, "VALIDATION_ERROR", "mode must be 'preview' or 'commit'.")

    if "file" not in request.files:
        return error_response(400, "MISSING_FILE", "Multipart form field 'file' is required.")

    file = request.files["file"]
    filename = (file.filename or "").strip()
    if not filename or not filename.lower().endswith(".csv"):
        return error_response(415, "INVALID_FILE_TYPE", "Only .csv files are accepted.")

    raw_bytes = file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) == 0:
        return error_response(400, "EMPTY_FILE", "Uploaded CSV file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        return error_response(
            413,
            "FILE_TOO_LARGE",
            f"CSV exceeds maximum allowed size of {settings.max_upload_bytes} bytes.",
        )

    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return error_response(400, "INVALID_ENCODING", "CSV must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        return error_response(422, "INVALID_CSV", "CSV header row is missing.")

    normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h and h.strip()}
    missing_cols = sorted(REQUIRED_COLUMNS - set(normalized_headers.keys()))
    if missing_cols:
        return error_response(
            422,
            "MISSING_COLUMNS",
            f"CSV is missing required columns: {', '.join(missing_cols)}.",
            {"required": sorted(REQUIRED_COLUMNS), "found": sorted(normalized_headers.keys())},
        )

    db = get_db()
    existing_rows = db.query_all("SELECT feedback_text, state, district FROM feedback")
    existing_keys = {
        _dedup_key(r["feedback_text"], r["state"], r["district"]) for r in existing_rows
    }

    seen_in_file: set[tuple[str, str, str]] = set()
    valid_records: list[dict] = []
    invalid_rows: list[dict] = []
    duplicate_rows: list[dict] = []
    preview_rows: list[dict] = []

    total_rows = 0
    for idx, raw_row in enumerate(reader, start=2):
        total_rows += 1
        if total_rows > settings.max_upload_rows:
            return error_response(
                422,
                "ROW_LIMIT_EXCEEDED",
                f"CSV exceeds maximum row limit of {settings.max_upload_rows} rows.",
            )

        mapped = {norm: raw_row.get(orig) for norm, orig in normalized_headers.items()}
        if not mapped.get("source"):
            mapped["source"] = "csv_upload"

        cleaned, row_errors = validate_feedback_payload(mapped)
        if row_errors or cleaned is None:
            invalid_rows.append({"row_number": idx, "errors": row_errors})
            if len(preview_rows) < 10:
                preview_rows.append({"row_number": idx, "status": "invalid", "errors": row_errors})
            continue

        key = _dedup_key(cleaned["feedback_text"], cleaned["state"], cleaned["district"])
        if key in existing_keys or key in seen_in_file:
            dup_reason = "Already exists in database" if key in existing_keys else "Duplicate within CSV file"
            duplicate_rows.append({"row_number": idx, "reason": dup_reason})
            if len(preview_rows) < 10:
                preview_rows.append(
                    {
                        "row_number": idx,
                        "status": "duplicate",
                        "reason": dup_reason,
                        "feedback_text": cleaned["feedback_text"][:100],
                        "state": cleaned["state"],
                        "district": cleaned["district"],
                    }
                )
            continue

        seen_in_file.add(key)
        valid_records.append(cleaned)
        if len(preview_rows) < 10:
            preview_rows.append(
                {
                    "row_number": idx,
                    "status": "valid",
                    "feedback_text": cleaned["feedback_text"][:100],
                    "source": cleaned["source"],
                    "state": cleaned["state"],
                    "district": cleaned["district"],
                    "issue_category": cleaned["issue_category"],
                    "submitted_at": cleaned["submitted_at"],
                }
            )

    inserted_count = 0
    job_id: int | None = None
    if mode == "commit":
        started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        ml_service = current_app.extensions["ml_service"]
        with db.transaction() as cur:
            for item in valid_records:
                ts = item["submitted_at"] or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                pred = ml_service.analyze(item["feedback_text"])
                cur.execute(
                    """
                    INSERT INTO feedback (feedback_text, source, state, district, issue_category, submitted_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        item["feedback_text"],
                        item["source"],
                        item["state"],
                        item["district"],
                        item["issue_category"],
                        ts,
                    ),
                )
                fid = int(cur.lastrowid)
                cur.execute(
                    """
                    INSERT INTO sentiment_results (feedback_id, sentiment, confidence, model_version, analyzed_at)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        fid,
                        pred["sentiment"],
                        round(float(pred["sentiment_confidence"]), 4),
                        pred["model_version"],
                        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                inserted_count += 1

            completed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """
                INSERT INTO processing_jobs (job_type, job_status, started_at, completed_at, records_processed, error_message)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                ("csv_upload", "completed", started_at, completed_at, inserted_count, None),
            )
            job_id = int(cur.lastrowid)

    return jsonify(
        {
            "mode": mode,
            "filename": filename,
            "columns": sorted(normalized_headers.keys()),
            "summary": {
                "total_rows": total_rows,
                "valid_rows": len(valid_records),
                "invalid_rows": len(invalid_rows),
                "duplicate_rows": len(duplicate_rows),
                "inserted_rows": inserted_count,
            },
            "preview_rows": preview_rows,
            "errors": invalid_rows[:20],
            "duplicates": duplicate_rows[:20],
            "job_id": job_id,
        }
    ), (201 if mode == "commit" else 200)


@upload_bp.get("/upload/history")
@require_roles("admin", "analyst")
def upload_history():
    db = get_db()
    rows = db.query_all(
        """
        SELECT job_id, job_type, job_status, started_at, completed_at, records_processed, error_message
        FROM processing_jobs
        WHERE job_type = %s
        ORDER BY job_id DESC
        LIMIT 25
        """,
        ("csv_upload",),
    )
    for r in rows:
        for k in ("started_at", "completed_at"):
            if r.get(k) is not None:
                r[k] = str(r[k])
    return jsonify({"history": rows}), 200
