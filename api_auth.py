from flask import g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

import database
from api_utils import get_token_from_header, issue_token, revoke_token, token_required
from app import app


def _user_public(user):
    return {"id": user["id"], "fullname": user["fullname"], "email": user["email"], "role": user["role"]}


@app.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    fullname = (data.get("fullname") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""

    if not fullname or not email or not password:
        return jsonify({"error": "Please fill in all fields."}), 400
    if password != confirm_password:
        return jsonify({"error": "Passwords do not match."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    if database.query_one("SELECT id FROM users WHERE email = ?", (email,)):
        return jsonify({"error": "An account with this email already exists."}), 409

    user_id = database.execute(
        "INSERT INTO users (fullname, email, password, role) VALUES (?, ?, ?, 'user')",
        (fullname, email, generate_password_hash(password)),
    )
    database.execute("INSERT INTO profile (user_id) VALUES (?)", (user_id,))
    database.execute("INSERT INTO notification_settings (user_id) VALUES (?)", (user_id,))

    return jsonify({"message": "Account created. Please log in."}), 201


@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    intended_role = data.get("intended_role") or ""

    user = database.query_one("SELECT * FROM users WHERE email = ?", (email,))
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    if intended_role and user["role"] != intended_role:
        expected_label = "Recruiter/Admin" if user["role"] == "admin" else "Job Seeker"
        return jsonify({"error": f"This account is registered as a {expected_label} account. "
                                  f"Please use the {expected_label} login."}), 403

    token = issue_token(user["id"])
    return jsonify({"token": token, "user": _user_public(user)})


@app.route("/api/auth/logout", methods=["POST"])
@token_required
def api_logout():
    token = get_token_from_header()
    revoke_token(token)
    return jsonify({"message": "Logged out."})


@app.route("/api/auth/me")
@token_required
def api_me():
    return jsonify({"user": _user_public(g.current_user)})
