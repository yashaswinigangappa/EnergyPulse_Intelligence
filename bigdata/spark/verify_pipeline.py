"""Phase 2 Verification Script: Compare MySQL raw counts vs Spark outputs vs Hive queries.

Exits with code 0 only if total count, issue_category counts, state/district counts,
and daily counts match identically across MySQL, Spark, and Hive.
"""
import csv
import os
import subprocess
import sys
from pathlib import Path

import pymysql


def get_mysql_counts() -> tuple[int, dict[str, int], dict[tuple[str, str], int], dict[str, int]]:
    conn = pymysql.connect(
        host=os.environ["MYSQL_HOST"],
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ.get("MYSQL_DATABASE", "energypulse_db"),
        charset="utf8mb4",
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM feedback")
            total = int(cur.fetchone()[0])

            cur.execute(
                "SELECT COALESCE(issue_category, 'unspecified'), COUNT(*) FROM feedback GROUP BY COALESCE(issue_category, 'unspecified')"
            )
            by_issue = {str(r[0]).strip().lower(): int(r[1]) for r in cur.fetchall()}

            cur.execute("SELECT state, district, COUNT(*) FROM feedback GROUP BY state, district")
            by_location = {(str(r[0]).strip(), str(r[1]).strip()): int(r[2]) for r in cur.fetchall()}

            cur.execute("SELECT DATE_FORMAT(submitted_at, '%Y-%m-%d'), COUNT(*) FROM feedback GROUP BY DATE_FORMAT(submitted_at, '%Y-%m-%d')")
            by_day = {str(r[0]): int(r[1]) for r in cur.fetchall()}

        return total, by_issue, by_location, by_day
    finally:
        conn.close()


def get_spark_csv_counts(outputs_dir: Path) -> tuple[int, dict[str, int], dict[tuple[str, str], int], dict[str, int]]:
    with (outputs_dir / "overall_summary.csv").open("r", encoding="utf-8") as f:
        total = int(next(csv.DictReader(f))["total_feedback"])

    with (outputs_dir / "issue_summary.csv").open("r", encoding="utf-8") as f:
        by_issue = {r["issue_category"]: int(r["feedback_count"]) for r in csv.DictReader(f)}

    with (outputs_dir / "location_summary.csv").open("r", encoding="utf-8") as f:
        by_location = {(r["state"], r["district"]): int(r["feedback_count"]) for r in csv.DictReader(f)}

    with (outputs_dir / "daily_summary.csv").open("r", encoding="utf-8") as f:
        by_day = {r["submitted_date"]: int(r["feedback_count"]) for r in csv.DictReader(f)}

    return total, by_issue, by_location, by_day


def run_hive_query(hql: str) -> list[list[str]]:
    proc = subprocess.run(
        ["hive", "-S", "--hiveconf", "hive.cli.print.header=false", "-e", hql],
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return [line.split("\t") for line in lines]


def get_hive_counts() -> tuple[int, dict[str, int], dict[tuple[str, str], int], dict[str, int]]:
    total_rows = run_hive_query("USE energypulse_analytics; SELECT COUNT(*) FROM feedback_cleaned;")
    total = int(total_rows[0][0])

    issue_rows = run_hive_query(
        "USE energypulse_analytics; SELECT issue_category, feedback_count FROM v_feedback_by_issue;"
    )
    by_issue = {r[0]: int(r[1]) for r in issue_rows}

    loc_rows = run_hive_query(
        "USE energypulse_analytics; SELECT state, district, feedback_count FROM v_feedback_by_location;"
    )
    by_location = {(r[0], r[1]): int(r[2]) for r in loc_rows}

    day_rows = run_hive_query(
        "USE energypulse_analytics; SELECT submitted_date, feedback_count FROM v_feedback_daily;"
    )
    by_day = {r[0]: int(r[1]) for r in day_rows}

    return total, by_issue, by_location, by_day


def main() -> int:
    outputs_dir = Path(os.environ.get("OUTPUTS_DIR", "/opt/outputs"))

    mysql_total, mysql_issue, mysql_loc, mysql_day = get_mysql_counts()
    spark_total, spark_issue, spark_loc, spark_day = get_spark_csv_counts(outputs_dir)
    hive_total, hive_issue, hive_loc, hive_day = get_hive_counts()

    checks = [
        ("total_feedback", mysql_total, spark_total, hive_total),
        ("by_issue_category", mysql_issue, spark_issue, hive_issue),
        ("by_state_district", mysql_loc, spark_loc, hive_loc),
        ("by_day", mysql_day, spark_day, hive_day),
    ]

    all_ok = True
    for name, m_val, s_val, h_val in checks:
        matched = (m_val == s_val == h_val)
        status = "PASS" if matched else "FAIL"
        print(f"[{status}] {name}: MySQL={len(m_val) if isinstance(m_val, dict) else m_val}, Spark={len(s_val) if isinstance(s_val, dict) else s_val}, Hive={len(h_val) if isinstance(h_val, dict) else h_val}")
        if not matched:
            all_ok = False
            print(f"  MySQL: {m_val}\n  Spark: {s_val}\n  Hive:  {h_val}")

    if not all_ok:
        return 1

    print("[PASS] All MySQL, Spark, and Hive counts match identically.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
