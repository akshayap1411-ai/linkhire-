"""
Bearer-token auth for the /api/* REST layer used by the React frontend.

Kept entirely separate from the session-cookie auth used by the existing
Jinja/HTML app (utils.py, login_required/admin_required) - the two frontends
share the same database and business logic but authenticate independently.
Tokens avoid cross-origin cookie/SameSite pitfalls between the Vite dev
server and the Flask API running on different localhost ports.
"""

import secrets
from functools import wraps

from flask import g, jsonify, request

import database


def issue_token(user_id):
    token = secrets.token_hex(32)
    database.execute("INSERT INTO api_tokens (token, user_id) VALUES (?, ?)", (token, user_id))
    return token


def revoke_token(token):
    database.execute("DELETE FROM api_tokens WHERE token = ?", (token,))


def get_token_from_header():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[len("Bearer "):].strip()
    return None


def get_user_from_token():
    token = get_token_from_header()
    if not token:
        return None
    row = database.query_one(
        """SELECT users.* FROM api_tokens JOIN users ON users.id = api_tokens.user_id
           WHERE api_tokens.token = ?""",
        (token,),
    )
    return row


def token_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_user_from_token()
        if not user:
            return jsonify({"error": "Not authenticated"}), 401
        g.current_user = user
        return view(*args, **kwargs)
    return wrapped


def admin_token_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_user_from_token()
        if not user:
            return jsonify({"error": "Not authenticated"}), 401
        if user["role"] != "admin":
            return jsonify({"error": "Admin access required"}), 403
        g.current_user = user
        return view(*args, **kwargs)
    return wrapped


def user_token_required(view):
    """Like token_required, but rejects admin accounts - mirrors the
    job-seeker-only pages on the HTML side."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_user_from_token()
        if not user:
            return jsonify({"error": "Not authenticated"}), 401
        if user["role"] != "user":
            return jsonify({"error": "This endpoint is for job seeker accounts"}), 403
        g.current_user = user
        return view(*args, **kwargs)
    return wrapped
