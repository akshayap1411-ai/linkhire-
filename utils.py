from functools import wraps

from flask import flash, redirect, session, url_for

import database

ALLOWED_RESUME_EXTENSIONS = {"pdf", "doc", "docx", "txt"}


def allowed_resume_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_RESUME_EXTENSIONS


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return database.query_one("SELECT * FROM users WHERE id = ?", (user_id,))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        if session.get("role") == "admin":
            flash("You're logged in as an admin. Log out to access the job seeker dashboard.", "error")
            return redirect(url_for("admin_dashboard"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login", role="admin"))
        if session.get("role") != "admin":
            flash("That page is for recruiters/admins only. Log out and sign in with an admin account.", "error")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped
