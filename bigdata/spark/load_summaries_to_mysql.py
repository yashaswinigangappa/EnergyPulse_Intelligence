"""Controlled loader: loads Spark-generated summary CSVs into MySQL summary tables.

Uses environment variables only (no hardcoded credentials) and parameterized queries,
and records an execution entry in processing_jobs.
"""
import csv
import os
from datetime import datetime
from pathlib import Path

import pymysql


def read_csv_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def get_connection() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=os.environ["MYSQL_HOST"],
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ.get("MYSQL_DATABASE", "energypulse_db"),
        charset="utf8mb4",
        autocommit=False,
    )


def ensure_summary_tables(conn: pymysql.connections.Connection, ddl_path: Path) -> None:
    sql_text = ddl_path.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql_text.split(";") if s.strip() and not s.strip().startswith("--")]
    with conn.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
    conn.commit()


def main() -> None:
    outputs_dir = Path(os.environ.get("OUTPUTS_DIR", "/opt/outputs"))
    ddl_path = Path(os.environ.get("SUMMARY_DDL_PATH", "/opt/hive-scripts/summary_tables.sql"))

    overall_rows = read_csv_rows(outputs_dir / "overall_summary.csv")
    issue_rows = read_csv_rows(outputs_dir / "issue_summary.csv")
    location_rows = read_csv_rows(outputs_dir / "location_summary.csv")
    daily_rows = read_csv_rows(outputs_dir / "daily_summary.csv")

    started_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        ensure_summary_tables(conn, ddl_path)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM batch_overall_summary")
            for row in overall_rows:
                cur.execute(
                    """
                    INSERT INTO batch_overall_summary (
                      summary_id, total_feedback, distinct_states, distinct_districts,
                      earliest_date, latest_date, synthetic_count, non_synthetic_count
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        1,
                        int(row["total_feedback"]),
                        int(row["distinct_states"]),
                        int(row["distinct_districts"]),
                        row["earliest_date"] or None,
                        row["latest_date"] or None,
                        int(row["synthetic_count"]),
                        int(row["non_synthetic_count"]),
                    ),
                )

            cur.execute("DELETE FROM batch_issue_summary")
            for row in issue_rows:
                cur.execute(
                    "INSERT INTO batch_issue_summary (issue_category, feedback_count) VALUES (%s, %s)",
                    (row["issue_category"], int(row["feedback_count"])),
                )

            cur.execute("DELETE FROM batch_location_summary")
            for row in location_rows:
                cur.execute(
                    "INSERT INTO batch_location_summary (state, district, feedback_count) VALUES (%s, %s, %s)",
                    (row["state"], row["district"], int(row["feedback_count"])),
                )

            cur.execute("DELETE FROM batch_daily_summary")
            for row in daily_rows:
                cur.execute(
                    "INSERT INTO batch_daily_summary (submitted_date, feedback_count) VALUES (%s, %s)",
                    (row["submitted_date"], int(row["feedback_count"])),
                )

            total_processed = int(overall_rows[0]["total_feedback"]) if overall_rows else 0
            completed_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """
                INSERT INTO processing_jobs (job_type, job_status, started_at, completed_at, records_processed, error_message)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                ("spark_hive_batch_aggregation", "completed", started_at, completed_at, total_processed, None),
            )
        conn.commit()
        print(f"[summary-loader] Loaded {total_processed} processed records into MySQL summary tables.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
