"""Authentication endpoints: register, login, logout, and current-user profile."""
from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from backend.middleware.auth import error_response, require_auth
from backend.models.db import get_db
from backend.services.validation import validate_email

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response(400, "INVALID_JSON", "Request body must be valid JSON.")

    name = str(payload.get("name", "")).strip()
    email = validate_email(payload.get("email"))
    password = payload.get("password")

    errors: list[str] = []
    if len(name) < 2 or len(name) > 120:
        errors.append("name must be between 2 and 120 characters.")
    if not email:
        errors.append("A valid email address is required.")
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        errors.append("password must be between 8 and 128 characters.")
    if errors:
        return error_response(422, "VALIDATION_ERROR", "Registration validation failed.", errors)

    db = get_db()
    existing = db.query_one("SELECT user_id FROM users WHERE email = %s", (email,))
    if existing:
        return error_response(409, "EMAIL_EXISTS", "An account with this email already exists.")

    # Public registration always assigns 'customer' role to prevent self-escalation.
    password_hash = generate_password_hash(password, method="scrypt")
    user_id = db.execute_insert(
        "INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, %s)",
        (name, email, password_hash, "customer"),
    )
    user = {"user_id": user_id, "name": name, "email": email, "role": "customer"}
    token = current_app.extensions["token_service"].issue_token(user)
    return jsonify({"user": user, "token": token}), 201


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response(400, "INVALID_JSON", "Request body must be valid JSON.")

    email = validate_email(payload.get("email"))
    password = payload.get("password")
    if not email or not isinstance(password, str) or not password:
        return error_response(422, "VALIDATION_ERROR", "Email and password are required.")

    db = get_db()
    row = db.query_one(
        "SELECT user_id, name, email, password_hash, role FROM users WHERE email = %s",
        (email,),
    )
    if not row or not check_password_hash(row["password_hash"], password):
        return error_response(401, "INVALID_CREDENTIALS", "Invalid email or password.")

    user = {
        "user_id": row["user_id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
    }
    token = current_app.extensions["token_service"].issue_token(user)
    return jsonify({"user": user, "token": token}), 200


@auth_bp.post("/logout")
@require_auth
def logout():
    current_app.extensions["token_service"].revoke_token(g.current_token)
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.get("/me")
@require_auth
def me():
    return jsonify(
        {
            "user": {
                "user_id": int(g.current_user["sub"]),
                "name": g.current_user["name"],
                "email": g.current_user["email"],
                "role": g.current_user["role"],
            }
        }
    ), 200
