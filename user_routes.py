import os
from datetime import datetime

from flask import flash, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import ai_engine
import database
import job_feed
from app import app
from utils import allowed_resume_file, get_current_user, login_required

PROFILE_FIELDS = [
    "phone", "dob", "gender", "city", "state", "country", "college", "degree",
    "graduation_year", "preferred_role", "preferred_location", "experience", "skills",
]


def profile_completion(profile):
    if not profile:
        return 0
    filled = sum(1 for f in PROFILE_FIELDS if profile[f])
    return int(filled / len(PROFILE_FIELDS) * 100)


def get_candidate_profile(user_id):
    return database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))


def get_candidate_skills(user_id, profile=None):
    skills = set()
    profile = profile if profile is not None else get_candidate_profile(user_id)
    if profile and profile["skills"]:
        skills.update(s.strip() for s in profile["skills"].split(",") if s.strip())
    resume = database.query_one(
        "SELECT * FROM resumes WHERE user_id = ? ORDER BY uploaded_at DESC LIMIT 1", (user_id,)
    )
    if resume and resume["extracted_skills"]:
        skills.update(s.strip() for s in resume["extracted_skills"].split(",") if s.strip())
    return list(skills)


def score_job(user_id, candidate_skills, job):
    return ai_engine.calculate_weighted_match_score(candidate_skills, get_candidate_profile(user_id), job)


def latest_resume(user_id):
    return database.query_one(
        "SELECT * FROM resumes WHERE user_id = ? ORDER BY uploaded_at DESC LIMIT 1", (user_id,)
    )


# ================= DASHBOARD =================
@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    profile = database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))

    recommended_count = database.query_one(
        "SELECT COUNT(*) AS c FROM jobs WHERE status = 'Open'"
    )["c"]
    applied_count = database.query_one(
        "SELECT COUNT(*) AS c FROM applications WHERE user_id = ?", (user_id,)
    )["c"]
    saved_count = database.query_one(
        "SELECT COUNT(*) AS c FROM saved_jobs WHERE user_id = ?", (user_id,)
    )["c"]

    candidate_skills = get_candidate_skills(user_id)
    jobs = database.query_all("SELECT * FROM jobs WHERE status = 'Open'")
    scored_jobs = sorted(
        (
            {"job": j, "score": score_job(user_id, candidate_skills, j)}
            for j in jobs
        ),
        key=lambda x: x["score"],
        reverse=True,
    )[:3]

    applied_rows = database.query_all(
        """SELECT jobs.title, jobs.company, applications.applied_at AS event_date
           FROM applications JOIN jobs ON jobs.id = applications.job_id
           WHERE applications.user_id = ? ORDER BY applications.applied_at DESC LIMIT 5""",
        (user_id,),
    )
    saved_rows = database.query_all(
        """SELECT jobs.title, jobs.company, saved_jobs.saved_at AS event_date
           FROM saved_jobs JOIN jobs ON jobs.id = saved_jobs.job_id
           WHERE saved_jobs.user_id = ? ORDER BY saved_jobs.saved_at DESC LIMIT 5""",
        (user_id,),
    )
    activity = (
        [{"type": "applied", **dict(r)} for r in applied_rows]
        + [{"type": "saved", **dict(r)} for r in saved_rows]
    )
    activity.sort(key=lambda x: x["event_date"], reverse=True)
    activity = activity[:4]

    skill_preview = sorted(
        (
            {"name": s, "level": 60 + (sum(map(ord, s)) % 35)}
            for s in candidate_skills
        ),
        key=lambda x: x["level"],
        reverse=True,
    )[:4]

    return render_template(
        "dashboard.html",
        recommended_count=recommended_count,
        applied_count=applied_count,
        saved_count=saved_count,
        profile_completion=profile_completion(profile),
        scored_jobs=scored_jobs,
        activity=activity,
        skill_preview=skill_preview,
    )


# ================= PROFILE =================
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = session["user_id"]
    user = database.query_one("SELECT * FROM users WHERE id = ?", (user_id,))

    if request.method == "POST":
        fields = {f: request.form.get(f, "").strip() for f in [
            "phone", "dob", "gender", "city", "state", "country", "linkedin", "github", "portfolio",
            "college", "university", "degree", "specialization", "graduation_year", "cgpa", "tenth",
            "twelfth", "preferred_role", "preferred_location", "experience", "salary", "availability",
            "employment_type", "skills", "certifications",
        ]}
        database.execute(
            f"""UPDATE profile SET {', '.join(f'{k} = ?' for k in fields)} WHERE user_id = ?""",
            (*fields.values(), user_id),
        )
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile"))

    profile_row = database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))
    return render_template("profile.html", user=user, profile=profile_row)


# ================= RESUME =================
@app.route("/resume")
@login_required
def resume():
    resume_row = latest_resume(session["user_id"])
    skills = resume_row["extracted_skills"].split(", ") if resume_row and resume_row["extracted_skills"] else []
    suggestions = resume_row["suggestions"].split("\n") if resume_row and resume_row["suggestions"] else []
    return render_template("resume.html", resume=resume_row, skills=skills, suggestions=suggestions)


@app.route("/resume/upload", methods=["POST"])
@login_required
def resume_upload():
    user_id = session["user_id"]
    file = request.files.get("resume_file")

    if not file or file.filename == "":
        flash("Please choose a resume file to upload.", "error")
        return redirect(url_for("resume"))

    if not allowed_resume_file(file.filename):
        flash("Only PDF, DOC, DOCX or TXT files are allowed.", "error")
        return redirect(url_for("resume"))

    original_name = file.filename or ""
    safe_name = secure_filename(original_name)
    stored_name = f"user{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{safe_name}"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], stored_name)
    file.save(filepath)

    profile_row = database.query_one("SELECT skills FROM profile WHERE user_id = ?", (user_id,))
    fallback_skills = profile_row["skills"] if profile_row else ""
    analysis = ai_engine.analyze_resume(filepath, original_name, fallback_skills)

    database.execute(
        """INSERT INTO resumes (user_id, filename, original_name, extracted_skills, score, suggestions, skills_source)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id, stored_name, original_name,
            ", ".join(analysis["skills"]), analysis["score"], "\n".join(analysis["suggestions"]),
            "estimated" if analysis["estimated"] else "extracted",
        ),
    )
    flash("Resume uploaded and analyzed successfully.", "success")
    return redirect(url_for("resume"))


@app.route("/resume/delete", methods=["POST"])
@login_required
def resume_delete():
    user_id = session["user_id"]
    resume_id = request.form.get("resume_id")
    resume_row = database.query_one(
        "SELECT * FROM resumes WHERE id = ? AND user_id = ?", (resume_id, user_id)
    )
    if resume_row:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], resume_row["filename"])
        try:
            os.remove(filepath)
        except OSError:
            pass
        database.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        flash("Resume deleted.", "success")
    return redirect(url_for("resume"))


def _resume_for_viewer(resume_id):
    """Owner can always view their own resume; an admin can view any candidate's."""
    if session.get("role") == "admin":
        return database.query_one("SELECT * FROM resumes WHERE id = ?", (resume_id,))
    return database.query_one(
        "SELECT * FROM resumes WHERE id = ? AND user_id = ?", (resume_id, session["user_id"])
    )


@app.route("/resume/file/<int:resume_id>")
def resume_file(resume_id):
    if not session.get("user_id"):
        return redirect(url_for("login"))
    resume_row = _resume_for_viewer(resume_id)
    if not resume_row:
        return redirect(url_for("resume"))
    return send_from_directory(app.config["UPLOAD_FOLDER"], resume_row["filename"])


@app.route("/resume/download/<int:resume_id>")
def resume_download(resume_id):
    if not session.get("user_id"):
        return redirect(url_for("login"))
    resume_row = _resume_for_viewer(resume_id)
    if not resume_row:
        return redirect(url_for("resume"))
    return send_from_directory(
        app.config["UPLOAD_FOLDER"], resume_row["filename"],
        as_attachment=True, download_name=resume_row["original_name"],
    )


# ================= JOB LISTS =================
def _saved_job_ids(user_id):
    return {r["job_id"] for r in database.query_all("SELECT job_id FROM saved_jobs WHERE user_id = ?", (user_id,))}


def _applied_job_ids(user_id):
    return {r["job_id"] for r in database.query_all("SELECT job_id FROM applications WHERE user_id = ?", (user_id,))}


@app.route("/recommended")
@login_required
def recommended():
    user_id = session["user_id"]
    candidate_skills = get_candidate_skills(user_id)
    jobs = database.query_all("SELECT * FROM jobs WHERE status = 'Open'")
    saved_ids = _saved_job_ids(user_id)
    applied_ids = _applied_job_ids(user_id)

    scored = [
        {
            "job": j,
            "score": score_job(user_id, candidate_skills, j),
            "saved": j["id"] in saved_ids,
            "applied": j["id"] in applied_ids,
        }
        for j in jobs
    ]
    scored.sort(key=lambda x: x["score"], reverse=True)

    profile = get_candidate_profile(user_id)
    live_query = candidate_skills[0] if candidate_skills else (profile["preferred_role"] if profile else "")
    live_location = profile["preferred_location"] if profile else ""
    live_jobs = job_feed.fetch_live_jobs(query=live_query, location=live_location)

    return render_template(
        "recommended.html", scored_jobs=scored, has_skills=bool(candidate_skills),
        live_jobs=live_jobs, live_feed_configured=job_feed.is_configured(),
    )


@app.route("/search_jobs")
@login_required
def search_jobs():
    user_id = session["user_id"]
    keyword = request.args.get("q", "").strip()
    location = request.args.get("location", "").strip()
    job_type = request.args.get("job_type", "").strip()
    work_mode = request.args.get("work_mode", "").strip()

    sql = "SELECT * FROM jobs WHERE status = 'Open'"
    params = []
    if keyword:
        sql += " AND (title LIKE ? OR company LIKE ? OR skills_required LIKE ?)"
        like = f"%{keyword}%"
        params += [like, like, like]
    if location:
        sql += " AND location LIKE ?"
        params.append(f"%{location}%")
    if job_type:
        sql += " AND job_type = ?"
        params.append(job_type)
    if work_mode:
        sql += " AND work_mode = ?"
        params.append(work_mode)
    sql += " ORDER BY posted_at DESC"

    jobs = database.query_all(sql, params)
    candidate_skills = get_candidate_skills(user_id)
    saved_ids = _saved_job_ids(user_id)
    applied_ids = _applied_job_ids(user_id)

    scored = [
        {
            "job": j,
            "score": score_job(user_id, candidate_skills, j),
            "saved": j["id"] in saved_ids,
            "applied": j["id"] in applied_ids,
        }
        for j in jobs
    ]
    live_jobs = job_feed.fetch_live_jobs(query=keyword, location=location) if (keyword or location) else []

    return render_template(
        "search_jobs.html", scored_jobs=scored,
        filters={"q": keyword, "location": location, "job_type": job_type, "work_mode": work_mode},
        live_jobs=live_jobs, live_feed_configured=job_feed.is_configured(),
    )


@app.route("/saved_jobs")
@login_required
def saved_jobs():
    user_id = session["user_id"]
    rows = database.query_all(
        """SELECT jobs.* FROM saved_jobs JOIN jobs ON jobs.id = saved_jobs.job_id
           WHERE saved_jobs.user_id = ? ORDER BY saved_jobs.saved_at DESC""",
        (user_id,),
    )
    candidate_skills = get_candidate_skills(user_id)
    applied_ids = _applied_job_ids(user_id)
    scored = [
        {
            "job": j,
            "score": score_job(user_id, candidate_skills, j),
            "applied": j["id"] in applied_ids,
        }
        for j in rows
    ]
    return render_template("saved_jobs.html", scored_jobs=scored)


@app.route("/save_job/<int:job_id>", methods=["POST"])
@login_required
def save_job(job_id):
    database.execute(
        "INSERT OR IGNORE INTO saved_jobs (user_id, job_id) VALUES (?, ?)",
        (session["user_id"], job_id),
    )
    flash("Job saved.", "success")
    return redirect(request.referrer or url_for("recommended"))


@app.route("/unsave_job/<int:job_id>", methods=["POST"])
@login_required
def unsave_job(job_id):
    database.execute(
        "DELETE FROM saved_jobs WHERE user_id = ? AND job_id = ?",
        (session["user_id"], job_id),
    )
    flash("Removed from saved jobs.", "success")
    return redirect(request.referrer or url_for("saved_jobs"))


@app.route("/applied_jobs")
@login_required
def applied_jobs():
    user_id = session["user_id"]
    rows = database.query_all(
        """SELECT jobs.*, applications.status AS app_status, applications.applied_at,
                  interviews.scheduled_at, interviews.mode AS interview_mode,
                  interviews.location AS interview_location, interviews.notes AS interview_notes,
                  interviews.status AS interview_status
           FROM applications
           JOIN jobs ON jobs.id = applications.job_id
           LEFT JOIN interviews ON interviews.application_id = applications.id
           WHERE applications.user_id = ? ORDER BY applications.applied_at DESC""",
        (user_id,),
    )
    return render_template("applied_jobs.html", applications=rows)


@app.route("/apply_job/<int:job_id>", methods=["POST"])
@login_required
def apply_job(job_id):
    try:
        database.execute(
            "INSERT INTO applications (user_id, job_id) VALUES (?, ?)",
            (session["user_id"], job_id),
        )
        flash("Application submitted successfully.", "success")
    except Exception:
        flash("You have already applied to this job.", "error")
    return redirect(request.referrer or url_for("recommended"))


@app.route("/job/<int:job_id>")
@login_required
def job_detail(job_id):
    user_id = session["user_id"]
    job = database.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if not job:
        return redirect(url_for("search_jobs"))
    candidate_skills = get_candidate_skills(user_id)
    score = score_job(user_id, candidate_skills, job)
    saved = job_id in _saved_job_ids(user_id)
    applied = job_id in _applied_job_ids(user_id)
    return render_template("job_detail.html", job=job, score=score, saved=saved, applied=applied)


# ================= SKILL ANALYSIS =================
@app.route("/skill_analysis")
@login_required
def skill_analysis():
    user_id = session["user_id"]
    profile_row = database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))
    resume_row = latest_resume(user_id)
    skills = get_candidate_skills(user_id)

    skill_scores = [
        {"name": s, "level": 60 + (sum(map(ord, s)) % 35)}
        for s in skills
    ]
    skill_scores.sort(key=lambda x: x["level"], reverse=True)

    strength = profile_completion(profile_row)
    top_skills = [s["name"] for s in skill_scores[:3]]

    return render_template(
        "skill_analysis.html",
        skill_scores=skill_scores,
        strength=strength,
        top_skills=top_skills,
        has_resume=bool(resume_row),
        resume_suggestions=resume_row["suggestions"].split("\n") if resume_row and resume_row["suggestions"] else [],
    )


# ================= GOVERNMENT EXAMS =================
@app.route("/government_exams")
@login_required
def government_exams():
    profile_row = database.query_one("SELECT * FROM profile WHERE user_id = ?", (session["user_id"],))
    exams = database.query_all("SELECT * FROM gov_exams")
    results = [
        {"exam": e, "eligibility": ai_engine.check_exam_eligibility(profile_row, e)}
        for e in exams
    ]
    results.sort(key=lambda x: x["eligibility"]["eligible"], reverse=True)
    return render_template("government_exams.html", results=results)


# ================= MOCK INTERVIEW =================
@app.route("/mock_interview", methods=["GET", "POST"])
@login_required
def mock_interview():
    user_id = session["user_id"]
    if request.method == "POST":
        role = request.form.get("role", "General/HR Round")
        questions = ai_engine.generate_interview_questions(role)
        session_id = database.execute(
            "INSERT INTO mock_interviews (user_id, job_role, questions) VALUES (?, ?, ?)",
            (user_id, role, "||".join(questions)),
        )
        return redirect(url_for("mock_interview_session", session_id=session_id))

    roles = list(ai_engine.INTERVIEW_QUESTION_BANK.keys()) + ["General/HR Round"]
    sessions = database.query_all(
        "SELECT * FROM mock_interviews WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
    )
    return render_template("mock_interview.html", roles=roles, sessions=sessions)


@app.route("/mock_interview/session/<int:session_id>", methods=["GET", "POST"])
@login_required
def mock_interview_session(session_id):
    row = database.query_one(
        "SELECT * FROM mock_interviews WHERE id = ? AND user_id = ?", (session_id, session["user_id"])
    )
    if not row:
        return redirect(url_for("mock_interview"))
    if row["status"] == "Completed":
        return redirect(url_for("mock_interview_result", session_id=session_id))

    questions = row["questions"].split("||")

    if request.method == "POST":
        answers = request.form.getlist("answer")
        result = ai_engine.evaluate_interview(questions, answers)
        database.execute(
            "UPDATE mock_interviews SET answers = ?, score = ?, feedback = ?, status = 'Completed' WHERE id = ?",
            ("||".join(answers), result["score"], result["overall"], session_id),
        )
        return redirect(url_for("mock_interview_result", session_id=session_id))

    hints = [ai_engine.question_hint(q) for q in questions]
    keywords = [ai_engine.extract_skills_from_text(q) for q in questions]
    return render_template(
        "mock_interview_session.html", session_row=row,
        questions=questions, hints=hints, keywords=keywords,
    )


@app.route("/mock_interview/result/<int:session_id>")
@login_required
def mock_interview_result(session_id):
    row = database.query_one(
        "SELECT * FROM mock_interviews WHERE id = ? AND user_id = ?", (session_id, session["user_id"])
    )
    if not row or row["status"] != "Completed":
        return redirect(url_for("mock_interview"))

    questions = row["questions"].split("||")
    answers = row["answers"].split("||") if row["answers"] else []
    result = ai_engine.evaluate_interview(questions, answers)
    return render_template("mock_interview_result.html", session_row=row, result=result)


# ================= SETTINGS =================
@app.route("/settings")
@login_required
def settings():
    user_id = session["user_id"]
    user = database.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    profile_row = database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))
    notif = database.query_one("SELECT * FROM notification_settings WHERE user_id = ?", (user_id,))
    return render_template("settings.html", user=user, profile=profile_row, notif=notif)


@app.route("/settings/password", methods=["POST"])
@login_required
def settings_password():
    user_id = session["user_id"]
    user = database.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_new_password", "")

    if not check_password_hash(user["password"], current_password):
        flash("Current password is incorrect.", "error")
    elif new_password != confirm_password:
        flash("New passwords do not match.", "error")
    elif len(new_password) < 6:
        flash("New password must be at least 6 characters.", "error")
    else:
        database.execute(
            "UPDATE users SET password = ? WHERE id = ?", (generate_password_hash(new_password), user_id)
        )
        flash("Password changed successfully.", "success")
    return redirect(url_for("settings"))


@app.route("/settings/notifications", methods=["POST"])
@login_required
def settings_notifications():
    user_id = session["user_id"]
    database.execute(
        """UPDATE notification_settings SET email_notifications = ?, job_alerts = ?, weekly_summary = ?
           WHERE user_id = ?""",
        (
            1 if request.form.get("email_notifications") else 0,
            1 if request.form.get("job_alerts") else 0,
            1 if request.form.get("weekly_summary") else 0,
            user_id,
        ),
    )
    flash("Notification preferences updated.", "success")
    return redirect(url_for("settings"))


@app.route("/settings/preferences", methods=["POST"])
@login_required
def settings_preferences():
    user_id = session["user_id"]
    database.execute(
        "UPDATE profile SET preferred_role = ?, preferred_location = ?, salary = ? WHERE user_id = ?",
        (
            request.form.get("preferred_role", "").strip(),
            request.form.get("preferred_location", "").strip(),
            request.form.get("salary", "").strip(),
            user_id,
        ),
    )
    flash("Preferences saved.", "success")
    return redirect(url_for("settings"))


@app.route("/settings/delete", methods=["POST"])
@login_required
def settings_delete_account():
    user_id = session["user_id"]
    user = database.query_one("SELECT * FROM users WHERE id = ?", (user_id,))

    if not check_password_hash(user["password"], request.form.get("confirm_password", "")):
        flash("Incorrect password. Account was not deleted.", "error")
        return redirect(url_for("settings"))

    for r in database.query_all("SELECT * FROM resumes WHERE user_id = ?", (user_id,)):
        try:
            os.remove(os.path.join(app.config["UPLOAD_FOLDER"], r["filename"]))
        except OSError:
            pass

    for table in ["resumes", "applications", "saved_jobs", "mock_interviews", "notification_settings", "profile", "interviews"]:
        database.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
    database.execute("DELETE FROM users WHERE id = ?", (user_id,))

    session.clear()
    flash("Your account has been deleted.", "success")
    return redirect(url_for("login"))
