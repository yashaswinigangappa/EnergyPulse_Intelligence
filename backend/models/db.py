"""Parameterized MySQL data-access layer for EnergyPulse Intelligence."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import pymysql
from flask import current_app
from pymysql.cursors import DictCursor


class DatabaseClient:
    """Thin parameterized PyMySQL wrapper using TLS for MySQL 8.0 auth."""

    def __init__(self, host: str, port: int, user: str, password: str, database: str) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database

    def connect(self) -> pymysql.connections.Connection:
        if not self.user or not self.password:
            raise RuntimeError("Database credentials (MYSQL_USER / MYSQL_PASSWORD) are not configured.")
        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.database,
            charset="utf8mb4",
            cursorclass=DictCursor,
            ssl={"check_hostname": False},
            autocommit=False,
        )

    @contextmanager
    def transaction(self) -> Iterator[pymysql.cursors.Cursor]:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def query_all(self, sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return list(cur.fetchall())
        finally:
            conn.close()

    def query_one(self, sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchone()
        finally:
            conn.close()

    def execute_insert(self, sql: str, params: tuple | list = ()) -> int:
        with self.transaction() as cur:
            cur.execute(sql, params)
            return int(cur.lastrowid)

    def execute(self, sql: str, params: tuple | list = ()) -> int:
        with self.transaction() as cur:
            return int(cur.execute(sql, params))


def get_db() -> DatabaseClient:
    """Return the active DatabaseClient configured on the Flask app."""
    return current_app.extensions["db_client"]
