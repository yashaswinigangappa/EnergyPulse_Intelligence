"""Replaceable batch ingestion runner (Sqoop now; Spark JDBC / NiFi replaceable later).

Strict security rules:
- Never accept shell commands, script paths, hostnames, or arguments from HTTP callers.
- Execute a fixed, server-defined command via subprocess.run(..., shell=False).
- Track job lifecycle in energypulse_db.processing_jobs.
"""
from __future__ import annotations

import re
import subprocess
import threading
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from backend.models.db import DatabaseClient

SQOOP_RECORDS_RE = re.compile(r"Retrieved\s+(\d+)\s+records\.", re.IGNORECASE)


def _utc_now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class BaseIngestionRunner(ABC):
    """Abstract ingestion interface so Sqoop can be swapped for Spark JDBC or NiFi."""

    job_type: str = "ingestion_import"

    @abstractmethod
    def execute_import(self) -> tuple[int, str]:
        """Run the fixed ingestion pipeline and return (records_processed, log_summary)."""


class DockerSqoopIngestionRunner(BaseIngestionRunner):
    """Runs the fixed Phase 1 Sqoop import inside the pinned Hadoop/Sqoop container."""

    job_type = "sqoop_import"

    def __init__(self, container_name: str, script_path: str = "/opt/scripts/import_feedback.sh") -> None:
        self.container_name = container_name
        self.script_path = script_path

    def execute_import(self) -> tuple[int, str]:
        cmd = ["docker", "exec", self.container_name, self.script_path]
        proc = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=300,
        )
        combined_output = f"{proc.stdout}\n{proc.stderr}".strip()
        if proc.returncode != 0:
            snippet = combined_output[-1500:] if combined_output else f"Exit code {proc.returncode}"
            raise RuntimeError(f"Sqoop import failed (exit={proc.returncode}): {snippet}")

        match = SQOOP_RECORDS_RE.search(combined_output)
        records = int(match.group(1)) if match else 0
        return records, combined_output[-1000:]


class JobManager:
    """Runs controlled background ingestion jobs and updates processing_jobs."""

    def __init__(self, db: DatabaseClient, runner: BaseIngestionRunner) -> None:
        self.db = db
        self.runner = runner

    def trigger_import(self) -> dict[str, Any]:
        active = self.db.query_one(
            """
            SELECT job_id FROM processing_jobs
            WHERE job_type = %s AND job_status IN ('pending', 'running')
            ORDER BY job_id DESC LIMIT 1
            """,
            (self.runner.job_type,),
        )
        if active:
            raise RuntimeError(f"An ingestion job (#{active['job_id']}) is already in progress.")

        started_at = _utc_now_str()
        job_id = self.db.execute_insert(
            """
            INSERT INTO processing_jobs (job_type, job_status, started_at, completed_at, records_processed, error_message)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (self.runner.job_type, "pending", started_at, None, 0, None),
        )

        thread = threading.Thread(
            target=self._run_job,
            args=(job_id,),
            daemon=True,
            name=f"ingestion-job-{job_id}",
        )
        thread.start()

        return {
            "job_id": job_id,
            "job_type": self.runner.job_type,
            "job_status": "pending",
            "started_at": started_at,
        }

    def _run_job(self, job_id: int) -> None:
        try:
            self.db.execute(
                "UPDATE processing_jobs SET job_status = %s WHERE job_id = %s",
                ("running", job_id),
            )
            records_processed, _ = self.runner.execute_import()
            self.db.execute(
                """
                UPDATE processing_jobs
                SET job_status = %s, completed_at = %s, records_processed = %s, error_message = %s
                WHERE job_id = %s
                """,
                ("completed", _utc_now_str(), records_processed, None, job_id),
            )
        except Exception as exc:
            err_msg = str(exc)[:2000]
            try:
                self.db.execute(
                    """
                    UPDATE processing_jobs
                    SET job_status = %s, completed_at = %s, error_message = %s
                    WHERE job_id = %s
                    """,
                    ("failed", _utc_now_str(), err_msg, job_id),
                )
            except Exception:
                pass
