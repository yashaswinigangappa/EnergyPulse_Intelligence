"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """Immutable backend configuration."""

    flask_env: str
    flask_host: str
    flask_port: int
    mysql_host: str
    mysql_port: int
    mysql_database: str
    mysql_user: str
    mysql_password: str
    jwt_secret_key: str
    jwt_exp_minutes: int
    max_upload_bytes: int
    max_upload_rows: int
    allowed_cors_origins: tuple[str, ...]
    sqoop_docker_container: str
    ml_models_dir: Path


def load_settings(overrides: dict | None = None) -> Settings:
    """Load configuration from .env and process environment."""
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=False)

    flask_env = os.environ.get("FLASK_ENV", "development").strip().lower()
    jwt_secret = os.environ.get("JWT_SECRET_KEY", "").strip()
    if not jwt_secret:
        if flask_env == "production":
            raise RuntimeError("JWT_SECRET_KEY must be configured in production.")
        jwt_secret = secrets.token_urlsafe(32)

    raw_origins = os.environ.get(
        "ALLOWED_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())

    # On host, MYSQL_HOST in .env is often 'mysql' (Docker service name); default to 127.0.0.1
    # unless running inside a container or explicitly overridden.
    mysql_host = os.environ.get("MYSQL_HOST", "127.0.0.1").strip()
    if mysql_host == "mysql" and not Path("/.dockerenv").exists():
        mysql_host = "127.0.0.1"

    cfg = {
        "flask_env": flask_env,
        "flask_host": os.environ.get("FLASK_HOST", "127.0.0.1"),
        "flask_port": int(os.environ.get("FLASK_PORT", "5000")),
        "mysql_host": mysql_host,
        "mysql_port": int(os.environ.get("MYSQL_PORT", "3306")),
        "mysql_database": os.environ.get("MYSQL_DATABASE", "energypulse_db"),
        "mysql_user": os.environ.get("MYSQL_USER", ""),
        "mysql_password": os.environ.get("MYSQL_PASSWORD", ""),
        "jwt_secret_key": jwt_secret,
        "jwt_exp_minutes": int(os.environ.get("JWT_EXP_MINUTES", "480")),
        "max_upload_bytes": int(os.environ.get("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024))),
        "max_upload_rows": int(os.environ.get("MAX_UPLOAD_ROWS", "5000")),
        "allowed_cors_origins": origins,
        "sqoop_docker_container": os.environ.get(
            "SQOOP_DOCKER_CONTAINER", "energypulse-hadoop-sqoop"
        ),
        "ml_models_dir": REPO_ROOT / "machine_learning" / "models",
    }
    if overrides:
        cfg.update(overrides)
    return Settings(**cfg)
