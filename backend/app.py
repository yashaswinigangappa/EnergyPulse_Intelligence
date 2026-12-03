"""EnergyPulse Intelligence Flask REST API application factory."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.config.settings import load_settings  # noqa: E402
from backend.middleware.auth import error_response, register_error_handlers  # noqa: E402
from backend.models.db import DatabaseClient  # noqa: E402
from backend.routes import (  # noqa: E402
    analytics_bp,
    auth_bp,
    feedback_bp,
    jobs_bp,
    reports_bp,
    upload_bp,
)
from backend.services.ingestion_service import (  # noqa: E402
    BaseIngestionRunner,
    DockerSqoopIngestionRunner,
    JobManager,
)
from backend.services.ml_service import MLService  # noqa: E402
from backend.services.token_service import TokenService  # noqa: E402


def create_app(
    config_overrides: dict[str, Any] | None = None,
    db_client: DatabaseClient | None = None,
    ingestion_runner: BaseIngestionRunner | None = None,
) -> Flask:
    """Create and configure the EnergyPulse Flask application."""
    settings = load_settings(config_overrides)

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = settings.max_upload_bytes + 65536
    CORS(app, resources={r"/api/*": {"origins": list(settings.allowed_cors_origins)}})

    db = db_client or DatabaseClient(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
    )
    runner = ingestion_runner or DockerSqoopIngestionRunner(
        container_name=settings.sqoop_docker_container
    )

    app.extensions["settings"] = settings
    app.extensions["db_client"] = db
    app.extensions["token_service"] = TokenService(
        secret_key=settings.jwt_secret_key,
        exp_minutes=settings.jwt_exp_minutes,
    )
    app.extensions["ml_service"] = MLService(models_dir=settings.ml_models_dir)
    app.extensions["job_manager"] = JobManager(db=db, runner=runner)

    register_error_handlers(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(feedback_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(reports_bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "energypulse-backend"}), 200

    dist_dir = REPO_ROOT / "frontend" / "dist"
    if (dist_dir / "index.html").exists():
        @app.get("/")
        @app.get("/<path:path>")
        def serve_spa(path: str = ""):
            if path.startswith("api/"):
                return error_response(404, "NOT_FOUND", "API endpoint not found.")
            target = (dist_dir / path).resolve()
            if path and target.is_file() and dist_dir.resolve() in target.parents:
                return send_from_directory(dist_dir, path)
            return send_from_directory(dist_dir, "index.html")

    return app


if __name__ == "__main__":
    cfg = load_settings()
    application = create_app()
    application.run(host=cfg.flask_host, port=cfg.flask_port, debug=(cfg.flask_env == "development"))
