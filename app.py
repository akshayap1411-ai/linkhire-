import os

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from flask_cors import CORS
import database

app = Flask(__name__)
app.secret_key = "jobportal123"

app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads", "resumes")
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB, generous for a resume file

# The React dev server runs on a different origin (port) than Flask, so it
# needs explicit CORS clearance to call the /api/* endpoints below.
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5173", "http://127.0.0.1:5173"]}})

app.teardown_appcontext(database.close_db)


@app.errorhandler(413)
def file_too_large(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "That file is too large - please upload a resume under 5 MB."}), 413
    flash("That file is too large - please upload a resume under 5 MB.", "error")
    return redirect(url_for("resume"))


@app.errorhandler(404)
def page_not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return render_template("home.html"), 404


@app.route("/")
def home():
    if session.get("user_id"):
        if session.get("role") == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("dashboard"))
    return render_template("home.html")


import auth_routes   # noqa: E402,F401
import user_routes    # noqa: E402,F401
import admin_routes   # noqa: E402,F401
import api_auth       # noqa: E402,F401
