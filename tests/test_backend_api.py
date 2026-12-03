"""Backend API tests for validation, authentication, RBAC, ML integration, upload, jobs, and exports."""
from __future__ import annotations

import io
import re
import time
from contextlib import contextmanager
from typing import Any

import pytest
from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.services.ingestion_service import BaseIngestionRunner


class InMemoryDB:
    """Lightweight deterministic DB double mirroring energypulse_db tables for unit tests."""

    def __init__(self) -> None:
        self.users: list[dict[str, Any]] = [
            {
                "user_id": 1,
                "name": "Admin User",
                "email": "admin@energypulse.test",
                "password_hash": generate_password_hash("AdminPass123!", method="scrypt"),
                "role": "admin",
            },
            {
                "user_id": 2,
                "name": "Analyst User",
                "email": "analyst@energypulse.test",
                "password_hash": generate_password_hash("AnalystPass123!", method="scrypt"),
                "role": "analyst",
            },
        ]
        self.feedback: list[dict[str, Any]] = []
        self.sentiment_results: list[dict[str, Any]] = []
        self.processing_jobs: list[dict[str, Any]] = []
        self._next_ids = {"user": 3, "feedback": 1, "result": 1, "job": 1}

    @contextmanager
    def transaction(self):
        yield _FakeCursor(self)

    def query_one(self, sql: str, params: tuple | list = ()):
        rows = self.query_all(sql, params)
        return rows[0] if rows else None

    def query_all(self, sql: str, params: tuple | list = ()):
        s = " ".join(sql.split()).lower()

        if "from users where email = %s" in s:
            email = params[0]
            return [dict(u) for u in self.users if u["email"] == email]

        if "select feedback_text, state, district from feedback" in s:
            return [
                {"feedback_text": f["feedback_text"], "state": f["state"], "district": f["district"]}
                for f in self.feedback
            ]

        if "from feedback where feedback_id = %s" in s:
            fid = int(params[0])
            return [dict(f) for f in self.feedback if f["feedback_id"] == fid]

        if "from sentiment_results where feedback_id = %s" in s:
            fid = int(params[0])
            rows = [dict(r) for r in self.sentiment_results if r["feedback_id"] == fid]
            return sorted(rows, key=lambda r: r["result_id"], reverse=True)

        if "from processing_jobs where job_id = %s" in s:
            jid = int(params[0])
            return [dict(j) for j in self.processing_jobs if j["job_id"] == jid]

        if "from processing_jobs where job_type = %s and job_status in" in s:
            jtype = params[0]
            rows = [
                dict(j)
                for j in self.processing_jobs
                if j["job_type"] == jtype and j["job_status"] in ("pending", "running")
            ]
            return sorted(rows, key=lambda j: j["job_id"], reverse=True)

        if "from processing_jobs where job_type = %s" in s:
            jtype = params[0]
            rows = [dict(j) for j in self.processing_jobs if j["job_type"] == jtype]
            return sorted(rows, key=lambda j: j["job_id"], reverse=True)

        if "from processing_jobs order by job_id desc" in s:
            return sorted([dict(j) for j in self.processing_jobs], key=lambda j: j["job_id"], reverse=True)

        # Joined feedback + latest sentiment queries
        joined = []
        for f in self.feedback:
            preds = [r for r in self.sentiment_results if r["feedback_id"] == f["feedback_id"]]
            latest = max(preds, key=lambda r: r["result_id"]) if preds else {}
            joined.append(
                {
                    **f,
                    "sentiment": latest.get("sentiment"),
                    "confidence": latest.get("confidence"),
                    "model_version": latest.get("model_version"),
                    "analyzed_at": latest.get("analyzed_at"),
                }
            )

        filtered = self._apply_filters(joined, s, params)

        if "select count(*) as total from feedback" in s:
            return [{"total": len(filtered)}]

        if "as total_feedback" in s:
            confs = [r["confidence"] for r in filtered if r.get("confidence") is not None]
            return [
                {
                    "total_feedback": len(filtered),
                    "synthetic_count": sum(1 for r in filtered if r["source"] == "synthetic"),
                    "real_count": sum(1 for r in filtered if r["source"] != "synthetic"),
                    "positive_count": sum(1 for r in filtered if r.get("sentiment") == "positive"),
                    "negative_count": sum(1 for r in filtered if r.get("sentiment") == "negative"),
                    "neutral_count": sum(1 for r in filtered if r.get("sentiment") == "neutral"),
                    "unanalyzed_count": sum(1 for r in filtered if r.get("sentiment") is None),
                    "avg_confidence": (sum(confs) / len(confs)) if confs else None,
                }
            ]

        if "as positive" in s and "as negative" in s and "date_format" not in s and "issue_category" not in s:
            return [
                {
                    "total": len(filtered),
                    "positive": sum(1 for r in filtered if r.get("sentiment") == "positive"),
                    "negative": sum(1 for r in filtered if r.get("sentiment") == "negative"),
                    "neutral": sum(1 for r in filtered if r.get("sentiment") == "neutral"),
                }
            ]

        if "group by coalesce(sr.sentiment" in s:
            counts: dict[str, int] = {}
            for r in filtered:
                k = r.get("sentiment") or "unanalyzed"
                counts[k] = counts.get(k, 0) + 1
            return [{"sentiment": k, "count": v} for k, v in counts.items()]

        if "group by coalesce(issue_category" in s:
            counts = {}
            for r in filtered:
                k = r.get("issue_category") or "unspecified"
                counts[k] = counts.get(k, 0) + 1
            return [{"issue_category": k, "count": v} for k, v in counts.items()]

        if "group by coalesce(f.issue_category" in s:
            groups: dict[str, list[dict]] = {}
            for r in filtered:
                k = r.get("issue_category") or "unspecified"
                groups.setdefault(k, []).append(r)
            out = []
            for k, items in groups.items():
                confs = [x["confidence"] for x in items if x.get("confidence") is not None]
                out.append(
                    {
                        "issue_category": k,
                        "total": len(items),
                        "positive": sum(1 for x in items if x.get("sentiment") == "positive"),
                        "negative": sum(1 for x in items if x.get("sentiment") == "negative"),
                        "neutral": sum(1 for x in items if x.get("sentiment") == "neutral"),
                        "avg_confidence": (sum(confs) / len(confs)) if confs else None,
                    }
                )
            return out

        if "date_format(f.submitted_at" in s:
            by_date: dict[str, list[dict]] = {}
            for r in filtered:
                d = str(r["submitted_at"])[:10]
                by_date.setdefault(d, []).append(r)
            return [
                {
                    "date": d,
                    "positive": sum(1 for x in items if x.get("sentiment") == "positive"),
                    "negative": sum(1 for x in items if x.get("sentiment") == "negative"),
                    "neutral": sum(1 for x in items if x.get("sentiment") == "neutral"),
                    "total": len(items),
                }
                for d, items in sorted(by_date.items())
            ]

        if "group by f.state, f.district" in s:
            locs: dict[tuple[str, str], list[dict]] = {}
            for r in filtered:
                locs.setdefault((r["state"], r["district"]), []).append(r)
            return [
                {
                    "state": st,
                    "district": dt,
                    "total": len(items),
                    "negative_count": sum(1 for x in items if x.get("sentiment") == "negative"),
                }
                for (st, dt), items in locs.items()
            ]

        # Row listing (feedback / reports)
        ordered = sorted(filtered, key=lambda r: (str(r["submitted_at"]), r["feedback_id"]), reverse=True)
        if "limit %s offset %s" in s and len(params) >= 2:
            limit = int(params[-2])
            offset = int(params[-1])
            return ordered[offset : offset + limit]
        return ordered

    def _apply_filters(self, rows: list[dict], sql_lower: str, params: tuple | list) -> list[dict]:
        where_match = re.search(r"where (.+?)(?: group by | order by | limit |$)", sql_lower)
        if not where_match:
            return rows
        where_part = where_match.group(1)
        conds = [c.strip() for c in where_part.split(" and ")]
        out = list(rows)
        for idx, cond in enumerate(conds):
            if idx >= len(params):
                break
            val = params[idx]
            if "date(f.submitted_at) >=" in cond:
                out = [r for r in out if str(r["submitted_at"])[:10] >= val]
            elif "date(f.submitted_at) <=" in cond:
                out = [r for r in out if str(r["submitted_at"])[:10] <= val]
            elif "f.state =" in cond:
                out = [r for r in out if r["state"] == val]
            elif "f.district =" in cond:
                out = [r for r in out if r["district"] == val]
            elif "sr.sentiment =" in cond:
                out = [r for r in out if r.get("sentiment") == val]
            elif "f.issue_category =" in cond:
                out = [r for r in out if r.get("issue_category") == val]
            elif "f.source =" in cond:
                out = [r for r in out if r["source"] == val]
            elif "f.feedback_text like" in cond:
                needle = str(val).strip("%").lower()
                out = [r for r in out if needle in r["feedback_text"].lower()]
        return out

    def execute_insert(self, sql: str, params: tuple | list = ()) -> int:
        cur = _FakeCursor(self)
        cur.execute(sql, params)
        return cur.lastrowid

    def execute(self, sql: str, params: tuple | list = ()) -> int:
        cur = _FakeCursor(self)
        return cur.execute(sql, params)


class _FakeCursor:
    def __init__(self, db: InMemoryDB) -> None:
        self.db = db
        self.lastrowid = 0

    def execute(self, sql: str, params: tuple | list = ()) -> int:
        s = " ".join(sql.split()).lower()
        if s.startswith("insert into users"):
            uid = self.db._next_ids["user"]
            self.db._next_ids["user"] += 1
            self.db.users.append(
                {
                    "user_id": uid,
                    "name": params[0],
                    "email": params[1],
                    "password_hash": params[2],
                    "role": params[3],
                }
            )
            self.lastrowid = uid
            return 1
        if s.startswith("insert into feedback"):
            fid = self.db._next_ids["feedback"]
            self.db._next_ids["feedback"] += 1
            self.db.feedback.append(
                {
                    "feedback_id": fid,
                    "feedback_text": params[0],
                    "source": params[1],
                    "state": params[2],
                    "district": params[3],
                    "issue_category": params[4],
                    "submitted_at": params[5],
                }
            )
            self.lastrowid = fid
            return 1
        if s.startswith("insert into sentiment_results"):
            rid = self.db._next_ids["result"]
            self.db._next_ids["result"] += 1
            self.db.sentiment_results.append(
                {
                    "result_id": rid,
                    "feedback_id": params[0],
                    "sentiment": params[1],
                    "confidence": params[2],
                    "model_version": params[3],
                    "analyzed_at": params[4],
                }
            )
            self.lastrowid = rid
            return 1
        if s.startswith("insert into processing_jobs"):
            jid = self.db._next_ids["job"]
            self.db._next_ids["job"] += 1
            self.db.processing_jobs.append(
                {
                    "job_id": jid,
                    "job_type": params[0],
                    "job_status": params[1],
                    "started_at": params[2],
                    "completed_at": params[3],
                    "records_processed": params[4],
                    "error_message": params[5],
                }
            )
            self.lastrowid = jid
            return 1
        if s.startswith("update processing_jobs set job_status = %s where job_id = %s"):
            for job in self.db.processing_jobs:
                if job["job_id"] == params[1]:
                    job["job_status"] = params[0]
                    return 1
        if s.startswith("update processing_jobs set job_status = %s, completed_at = %s, records_processed = %s"):
            for job in self.db.processing_jobs:
                if job["job_id"] == params[4]:
                    job["job_status"] = params[0]
                    job["completed_at"] = params[1]
                    job["records_processed"] = params[2]
                    job["error_message"] = params[3]
                    return 1
        if s.startswith("update processing_jobs set job_status = %s, completed_at = %s, error_message = %s"):
            for job in self.db.processing_jobs:
                if job["job_id"] == params[3]:
                    job["job_status"] = params[0]
                    job["completed_at"] = params[1]
                    job["error_message"] = params[2]
                    return 1
        return 0


class StubRunner(BaseIngestionRunner):
    job_type = "sqoop_import"

    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    def execute_import(self) -> tuple[int, str]:
        if self.should_fail:
            raise RuntimeError("Simulated HDFS namenode unreachable")
        return 240, "Retrieved 240 records."


@pytest.fixture()
def app_ctx():
    db = InMemoryDB()
    runner = StubRunner()
    app = create_app(
        config_overrides={"jwt_secret_key": "test_secret_key_for_pytest_123456"},
        db_client=db,
        ingestion_runner=runner,
    )
    app.config["TESTING"] = True
    return app, db, runner


def _login(client, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.get_json()["token"]


def test_auth_register_login_logout_and_role_protection(app_ctx) -> None:
    app, _, _ = app_ctx
    client = app.test_client()

    # Register assigns customer role even if caller attempts role='admin'
    reg = client.post(
        "/api/auth/register",
        json={"name": "Priya", "email": "priya@test.com", "password": "Password123!", "role": "admin"},
    )
    assert reg.status_code == 201
    assert reg.get_json()["user"]["role"] == "customer"
    cust_token = reg.get_json()["token"]

    # Duplicate email blocked
    dup = client.post(
        "/api/auth/register",
        json={"name": "Priya", "email": "priya@test.com", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Bad password rejected
    bad_login = client.post("/api/auth/login", json={"email": "priya@test.com", "password": "wrong"})
    assert bad_login.status_code == 401

    # Customer cannot spoof source='synthetic' and cannot access admin dashboard or Sqoop trigger
    cust_fb = client.post(
        "/api/feedback",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={
            "feedback_text": "Power went out for two hours in Pune.",
            "state": "Maharashtra",
            "district": "Pune",
            "source": "synthetic",
        },
    )
    assert cust_fb.status_code == 201
    assert cust_fb.get_json()["feedback"]["source"] == "web_portal"

    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/dashboard", headers={"Authorization": f"Bearer {cust_token}"}).status_code == 403
    assert client.post("/api/sqoop/import", headers={"Authorization": f"Bearer {cust_token}"}).status_code == 403

    # Logout revokes token immediately
    assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {cust_token}"}).status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {cust_token}"}).status_code == 401


def test_feedback_submission_ml_prediction_and_analytics(app_ctx) -> None:
    app, db, _ = app_ctx
    client = app.test_client()
    analyst_token = _login(client, "analyst@energypulse.test", "AnalystPass123!")

    # Validation error on short text
    bad = client.post(
        "/api/feedback",
        headers={"Authorization": f"Bearer {analyst_token}"},
        json={"feedback_text": "bad", "state": "Maharashtra", "district": "Pune"},
    )
    assert bad.status_code == 422

    # Valid submission invokes Phase 3 ML and stores sentiment separately
    ok = client.post(
        "/api/feedback",
        headers={"Authorization": f"Bearer {analyst_token}"},
        json={
            "feedback_text": "There have been frequent power cuts in our area for three days.",
            "state": "Maharashtra",
            "district": "Pune",
        },
    )
    assert ok.status_code == 201
    body = ok.get_json()
    assert body["prediction"]["sentiment"] == "negative"
    assert body["prediction"]["predicted_issue_category"] == "power interruption"
    assert 0.0 < body["prediction"]["confidence"] <= 1.0
    assert len(db.feedback) == 1
    assert len(db.sentiment_results) == 1
    assert db.feedback[0]["issue_category"] is None  # raw feedback kept separate from prediction

    # Dashboard & detail endpoints reflect stored record
    dash = client.get("/api/dashboard", headers={"Authorization": f"Bearer {analyst_token}"})
    assert dash.status_code == 200
    assert dash.get_json()["kpis"]["total_feedback"] == 1
    assert dash.get_json()["kpis"]["negative_count"] == 1

    detail = client.get("/api/feedback/1", headers={"Authorization": f"Bearer {analyst_token}"})
    assert detail.status_code == 200
    assert len(detail.get_json()["predictions"]) == 1

    missing = client.get("/api/feedback/999", headers={"Authorization": f"Bearer {analyst_token}"})
    assert missing.status_code == 404


def test_csv_upload_validation_preview_and_duplicate_detection(app_ctx) -> None:
    app, db, _ = app_ctx
    client = app.test_client()
    analyst_token = _login(client, "analyst@energypulse.test", "AnalystPass123!")
    headers = {"Authorization": f"Bearer {analyst_token}"}

    # Reject non-CSV extension
    bad_ext = client.post(
        "/api/upload",
        headers=headers,
        data={"file": (io.BytesIO(b"hello"), "data.txt")},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 415

    # Reject missing required columns
    bad_cols = client.post(
        "/api/upload",
        headers=headers,
        data={"file": (io.BytesIO(b"text,city\nhello,pune\n"), "bad.csv")},
        content_type="multipart/form-data",
    )
    assert bad_cols.status_code == 422

    # Preview mode with duplicate detection & invalid row handling
    csv_payload = (
        "feedback_text,state,district,issue_category\n"
        "Voltage spikes damaged our inverter.,Maharashtra,Pune,voltage fluctuation\n"
        "Voltage spikes damaged our inverter.,Maharashtra,Pune,voltage fluctuation\n"
        "ok,Maharashtra,Pune,other\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/upload?mode=preview",
        headers=headers,
        data={"file": (io.BytesIO(csv_payload), "sample.csv")},
        content_type="multipart/form-data",
    )
    assert prev.status_code == 200
    assert prev.get_json()["summary"]["valid_rows"] == 1
    assert prev.get_json()["summary"]["duplicate_rows"] == 1
    assert prev.get_json()["summary"]["invalid_rows"] == 1
    assert len(db.feedback) == 0

    # Commit mode inserts unique valid row and records upload history
    comm = client.post(
        "/api/upload?mode=commit",
        headers=headers,
        data={"file": (io.BytesIO(csv_payload), "sample.csv")},
        content_type="multipart/form-data",
    )
    assert comm.status_code == 201
    assert comm.get_json()["summary"]["inserted_rows"] == 1
    assert len(db.feedback) == 1

    hist = client.get("/api/upload/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.get_json()["history"]) == 1


def test_sqoop_job_rbac_success_failure_and_report_exports(app_ctx) -> None:
    app, _, runner = app_ctx
    client = app.test_client()
    analyst_token = _login(client, "analyst@energypulse.test", "AnalystPass123!")
    admin_token = _login(client, "admin@energypulse.test", "AdminPass123!")

    # Analyst cannot trigger Sqoop import
    assert (
        client.post("/api/sqoop/import", headers={"Authorization": f"Bearer {analyst_token}"}).status_code
        == 403
    )

    # Admin triggers controlled Sqoop import
    trig = client.post("/api/sqoop/import", headers={"Authorization": f"Bearer {admin_token}"})
    assert trig.status_code == 202
    job_id = trig.get_json()["job"]["job_id"]

    # Wait briefly for daemon thread to update job status
    for _ in range(20):
        res = client.get(f"/api/jobs/{job_id}", headers={"Authorization": f"Bearer {analyst_token}"})
        if res.get_json()["job"]["job_status"] in {"completed", "failed"}:
            break
        time.sleep(0.05)
    assert res.get_json()["job"]["job_status"] == "completed"
    assert res.get_json()["job"]["records_processed"] == 240

    # Failure handling captures error cleanly
    runner.should_fail = True
    trig_fail = client.post("/api/sqoop/import", headers={"Authorization": f"Bearer {admin_token}"})
    fail_id = trig_fail.get_json()["job"]["job_id"]
    for _ in range(20):
        res_fail = client.get(f"/api/jobs/{fail_id}", headers={"Authorization": f"Bearer {admin_token}"})
        if res_fail.get_json()["job"]["job_status"] == "failed":
            break
        time.sleep(0.05)
    assert res_fail.get_json()["job"]["job_status"] == "failed"
    assert "HDFS namenode unreachable" in res_fail.get_json()["job"]["error_message"]

    # Submit formula-like feedback and test CSV formula neutralization + PDF export + filter validation
    client.post(
        "/api/feedback",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"feedback_text": "=SUM(1,2) power cut in Pune", "state": "Maharashtra", "district": "Pune"},
    )
    bad_filter = client.get(
        "/api/reports?date_from=2026-12-10&date_to=2026-12-01",
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert bad_filter.status_code == 422

    csv_exp = client.post(
        "/api/reports/export",
        headers={"Authorization": f"Bearer {analyst_token}"},
        json={"format": "csv"},
    )
    assert csv_exp.status_code == 200
    assert "'=SUM(1,2) power cut in Pune" in csv_exp.data.decode("utf-8")

    pdf_exp = client.post(
        "/api/reports/export",
        headers={"Authorization": f"Bearer {analyst_token}"},
        json={"format": "pdf"},
    )
    assert pdf_exp.status_code == 200
    assert pdf_exp.data.startswith(b"%PDF")
