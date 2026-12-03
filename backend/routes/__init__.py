from backend.routes.analytics_routes import analytics_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.feedback_routes import feedback_bp
from backend.routes.jobs_routes import jobs_bp
from backend.routes.reports_routes import reports_bp
from backend.routes.upload_routes import upload_bp

__all__ = [
    "analytics_bp",
    "auth_bp",
    "feedback_bp",
    "jobs_bp",
    "reports_bp",
    "upload_bp",
]
