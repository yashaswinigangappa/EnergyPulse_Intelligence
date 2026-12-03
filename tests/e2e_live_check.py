"""Live End-to-End Integration Check for EnergyPulse Intelligence.

Tests both flows against real MySQL (127.0.0.1:3306), real Flask HTTP server,
real Phase 3 ML predictors, and real Docker Sqoop/Spark/Hive containers:
  Flow 1: Register/Login -> POST /api/feedback -> MySQL + ML -> GET /api/dashboard & /api/feedback
  Flow 2: Admin POST /api/sqoop/import -> GET /api/jobs/{id} -> Spark clean/agg -> Hive -> verify_pipeline.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
from werkzeug.serving import make_server

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app import create_app  # noqa: E402


def main() -> int:
    app = create_app()
    server = make_server("127.0.0.1", 5055, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:5055"

    try:
        with httpx.Client(timeout=30.0) as client:
            # Health check
            r = client.get(f"{base}/api/health")
            assert r.status_code == 200, r.text
            print("[E2E] Health OK")

            # Flow 1: Individual feedback flow
            email = f"e2e_cust_{int(time.time())}@test.local"
            reg = client.post(
                f"{base}/api/auth/register",
                json={"name": "E2E Customer", "email": email, "password": "E2EPassword123!"},
            )
            assert reg.status_code == 201, reg.text
            cust_token = reg.json()["token"]

            sub = client.post(
                f"{base}/api/feedback",
                headers={"Authorization": f"Bearer {cust_token}"},
                json={
                    "feedback_text": "Frequent power cuts in Pune disrupted work all evening.",
                    "state": "Maharashtra",
                    "district": "Pune",
                },
            )
            assert sub.status_code == 201, sub.text
            sub_data = sub.json()
            fb_id = sub_data["feedback"]["feedback_id"]
            assert sub_data["feedback"]["source"] == "web_portal"
            assert sub_data["prediction"]["sentiment"] == "negative"
            assert sub_data["prediction"]["predicted_issue_category"] == "power interruption"
            print(f"[E2E] Flow 1 submitted feedback_id={fb_id}, sentiment={sub_data['prediction']['sentiment']} ({sub_data['prediction']['confidence']})")

            # Admin login & verify dashboard reflects +1 live feedback
            admin_email = os.environ.get("E2E_ADMIN_EMAIL", "admin@energypulse.local")
            admin_pw = os.environ.get("E2E_ADMIN_PASSWORD", "")
            if not admin_pw:
                raise RuntimeError("Set E2E_ADMIN_PASSWORD env var for live E2E verification.")
            adm = client.post(
                f"{base}/api/auth/login",
                json={"email": admin_email, "password": admin_pw},
            )
            assert adm.status_code == 200, adm.text
            adm_token = adm.json()["token"]
            adm_hdr = {"Authorization": f"Bearer {adm_token}"}

            dash = client.get(f"{base}/api/dashboard", headers=adm_hdr)
            assert dash.status_code == 200, dash.text
            kpis = dash.json()["kpis"]
            assert kpis["total_feedback"] >= 241
            assert kpis["real_count"] >= 1
            print(f"[E2E] Dashboard reflects live submission: total={kpis['total_feedback']}, real={kpis['real_count']}, synthetic={kpis['synthetic_count']}")

            # Verify CSV and PDF export endpoints against live DB
            csv_res = client.post(f"{base}/api/reports/export", headers=adm_hdr, json={"format": "csv"})
            assert csv_res.status_code == 200 and "feedback_id" in csv_res.text
            pdf_res = client.post(f"{base}/api/reports/export", headers=adm_hdr, json={"format": "pdf"})
            assert pdf_res.status_code == 200 and pdf_res.content.startswith(b"%PDF")
            print("[E2E] Live CSV & PDF report exports verified.")

            # Clean up temporary E2E customer feedback & user so batch count matches baseline 240
            db = app.extensions["db_client"]
            db.execute("DELETE FROM feedback WHERE feedback_id = %s", (fb_id,))
            db.execute("DELETE FROM users WHERE email = %s", (email,))

            # Flow 2: Controlled Sqoop import via API -> Spark -> Hive -> parity check
            sq = client.post(f"{base}/api/sqoop/import", headers=adm_hdr)
            assert sq.status_code == 202, sq.text
            job_id = sq.json()["job"]["job_id"]
            print(f"[E2E] Triggered real Sqoop import job_id={job_id}, waiting for completion...")

            job_data = None
            for _ in range(90):
                jr = client.get(f"{base}/api/jobs/{job_id}", headers=adm_hdr)
                assert jr.status_code == 200
                job_data = jr.json()["job"]
                if job_data["job_status"] in {"completed", "failed"}:
                    break
                time.sleep(2)

            assert job_data and job_data["job_status"] == "completed", f"Sqoop job failed/timed out: {job_data}"
            assert job_data["records_processed"] == 240, job_data
            print(f"[E2E] Sqoop job #{job_id} completed: records_processed={job_data['records_processed']}")

        # Run Spark cleaning + aggregation + MySQL summary load + verify_pipeline.py in Docker
        for cmd in [
            ["docker", "exec", "energypulse-hadoop-sqoop", "spark-submit", "--master", "local[2]", "/opt/spark-jobs/clean_feedback.py"],
            ["docker", "exec", "energypulse-hadoop-sqoop", "spark-submit", "--master", "local[2]", "/opt/spark-jobs/aggregate_feedback.py"],
            ["docker", "exec", "energypulse-hadoop-sqoop", "python3", "/opt/spark-jobs/load_summaries_to_mysql.py"],
            ["docker", "exec", "energypulse-hadoop-sqoop", "python3", "/opt/spark-jobs/verify_pipeline.py"],
        ]:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
            print("[E2E]", " ".join(cmd[-2:]), "->", proc.stdout.strip().splitlines()[-1])

        print("[E2E] ALL INDIVIDUAL AND BATCH FLOWS VERIFIED SUCCESSFULLY.")
        return 0
    finally:
        server.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
