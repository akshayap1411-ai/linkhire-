from flask import redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import database
from app import app


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        fullname = request.form.get("fullname", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not fullname or not email or not password:
            return render_template("register.html", error="Please fill in all fields.")

        if password != confirm_password:
            return render_template("register.html", error="Passwords do not match.")

        existing = database.query_one("SELECT id FROM users WHERE email = ?", (email,))
        if existing:
            return render_template("register.html", error="An account with this email already exists.")

        user_id = database.execute(
            "INSERT INTO users (fullname, email, password, role) VALUES (?, ?, ?, 'user')",
            (fullname, email, generate_password_hash(password)),
        )
        database.execute("INSERT INTO profile (user_id) VALUES (?)", (user_id,))
        database.execute("INSERT INTO notification_settings (user_id) VALUES (?)", (user_id,))

        return redirect(url_for("login", role="user"))

    return render_template("register.html")


@app.route("/choose_role")
def choose_role():
    return render_template("choose_role.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        intended_role = request.form.get("intended_role", "")

        user = database.query_one("SELECT * FROM users WHERE email = ?", (email,))

        if not user or not check_password_hash(user["password"], password):
            return render_template("login.html", error="Invalid email or password.", role=intended_role)

        if intended_role and user["role"] != intended_role:
            expected_label = "Recruiter/Admin" if user["role"] == "admin" else "Job Seeker"
            return render_template(
                "login.html",
                error=f"This account is registered as a {expected_label} account. Please use the {expected_label} login.",
                role=intended_role,
            )

        session["user_id"] = user["id"]
        session["user"] = user["fullname"]
        session["role"] = user["role"]

        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("dashboard"))

    role = request.args.get("role", "")
    return render_template("login.html", role=role)


@app.route("/logout")
def logout():
    role = session.get("role", "")
    session.clear()
    return redirect(url_for("login", role=role) if role else url_for("login"))
