import os

from flask import flash, jsonify, redirect, render_template, request, session, url_for

import ai_engine
import database
from app import app
from utils import admin_required


def _candidate_profile_for(user_id):
    return database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))


def _candidate_skills_for(user_id, profile=None):
    skills = set()
    profile = profile if profile is not None else _candidate_profile_for(user_id)
    if profile and profile["skills"]:
        skills.update(s.strip() for s in profile["skills"].split(",") if s.strip())
    resume = database.query_one(
        "SELECT * FROM resumes WHERE user_id = ? ORDER BY uploaded_at DESC LIMIT 1", (user_id,)
    )
    if resume and resume["extracted_skills"]:
        skills.update(s.strip() for s in resume["extracted_skills"].split(",") if s.strip())
    return list(skills)


def _weighted_score_for(user_id, job):
    profile = _candidate_profile_for(user_id)
    skills = _candidate_skills_for(user_id, profile)
    return ai_engine.calculate_weighted_match_score(skills, profile, job)


def _is_in_talent_pool(user_id):
    return database.query_one("SELECT 1 FROM talent_pool WHERE user_id = ?", (user_id,)) is not None


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    total_jobs = database.query_one("SELECT COUNT(*) AS c FROM jobs")["c"]
    open_jobs = database.query_one("SELECT COUNT(*) AS c FROM jobs WHERE status = 'Open'")["c"]
    total_applicants = database.query_one("SELECT COUNT(*) AS c FROM applications")["c"]
    total_users = database.query_one("SELECT COUNT(*) AS c FROM users WHERE role = 'user'")["c"]

    recent_jobs = database.query_all("SELECT * FROM jobs ORDER BY posted_at DESC LIMIT 5")
    recent_applicants = database.query_all(
        """SELECT users.fullname, jobs.title, applications.applied_at, applications.status
           FROM applications
           JOIN users ON users.id = applications.user_id
           JOIN jobs ON jobs.id = applications.job_id
           ORDER BY applications.applied_at DESC LIMIT 5"""
    )

    return render_template(
        "admin_dashboard.html",
        total_jobs=total_jobs, open_jobs=open_jobs,
        total_applicants=total_applicants, total_users=total_users,
        recent_jobs=recent_jobs, recent_applicants=recent_applicants,
    )


@app.route("/admin/jobs")
@admin_required
def admin_jobs():
    jobs = database.query_all(
        """SELECT jobs.*, (SELECT COUNT(*) FROM applications WHERE applications.job_id = jobs.id) AS applicant_count
           FROM jobs ORDER BY posted_at DESC"""
    )
    return render_template("admin_jobs.html", jobs=jobs)


def _job_form_fields():
    return {
        "title": request.form.get("title", "").strip(),
        "company": request.form.get("company", "").strip(),
        "location": request.form.get("location", "").strip(),
        "job_type": request.form.get("job_type", "Full Time"),
        "work_mode": request.form.get("work_mode", "On-site"),
        "job_category": request.form.get("job_category", "").strip(),
        "openings": request.form.get("openings", "1") or "1",
        "salary": request.form.get("salary", "").strip(),
        "skills_required": request.form.get("skills_required", "").strip(),
        "description": request.form.get("description", "").strip(),
        "status": request.form.get("status", "Open"),
        "company_description": request.form.get("company_description", "").strip(),
        "company_website": request.form.get("company_website", "").strip(),
        "recruiter_name": request.form.get("recruiter_name", "").strip(),
        "recruiter_email": request.form.get("recruiter_email", "").strip(),
        "recruiter_phone": request.form.get("recruiter_phone", "").strip(),
        "weight_skills": request.form.get("weight_skills", 55),
        "weight_education": request.form.get("weight_education", 20),
        "weight_experience": request.form.get("weight_experience", 15),
        "weight_certifications": request.form.get("weight_certifications", 10),
    }


@app.route("/admin/jobs/new", methods=["GET", "POST"])
@admin_required
def admin_job_new():
    if request.method == "POST":
        f = _job_form_fields()
        database.execute(
            """INSERT INTO jobs (title, company, location, job_type, work_mode, job_category, openings,
                                  salary, skills_required, description, status, company_description,
                                  company_website, recruiter_name, recruiter_email, recruiter_phone,
                                  weight_skills, weight_education, weight_experience, weight_certifications, posted_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                f["title"], f["company"], f["location"], f["job_type"], f["work_mode"], f["job_category"],
                f["openings"], f["salary"], f["skills_required"], f["description"], f["status"],
                f["company_description"], f["company_website"], f["recruiter_name"], f["recruiter_email"],
                f["recruiter_phone"], f["weight_skills"], f["weight_education"], f["weight_experience"],
                f["weight_certifications"], session["user_id"],
            ),
        )
        flash("Job posted successfully.", "success")
        return redirect(url_for("admin_jobs"))
    return render_template("admin_job_form.html", job=None)


@app.route("/admin/jobs/generate_description", methods=["POST"])
@admin_required
def admin_generate_description():
    result = ai_engine.generate_job_description(
        title=request.form.get("title", ""),
        skills_required=request.form.get("skills_required", ""),
        company=request.form.get("company", ""),
        location=request.form.get("location", ""),
        brief=request.form.get("brief", ""),
    )
    return jsonify(result)


@app.route("/admin/jobs/extract_skills", methods=["POST"])
@admin_required
def admin_extract_skills():
    text = request.form.get("text", "")
    return jsonify({"skills": ai_engine.extract_skills_from_text(text)})


@app.route("/admin/jobs/preview", methods=["POST"])
@admin_required
def admin_job_preview():
    draft = {
        "title": request.form.get("title", "Untitled Role"),
        "company": request.form.get("company", ""),
        "location": request.form.get("location", ""),
        "job_type": request.form.get("job_type", ""),
        "work_mode": request.form.get("work_mode", ""),
        "openings": request.form.get("openings", ""),
        "salary": request.form.get("salary", ""),
        "skills_required": request.form.get("skills_required", ""),
        "description": request.form.get("description", ""),
    }
    return render_template("admin_job_preview.html", job=draft)


@app.route("/admin/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_job_edit(job_id):
    job = database.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if not job:
        return redirect(url_for("admin_jobs"))

    if request.method == "POST":
        f = _job_form_fields()
        database.execute(
            """UPDATE jobs SET title = ?, company = ?, location = ?, job_type = ?, work_mode = ?,
               job_category = ?, openings = ?, salary = ?, skills_required = ?, description = ?, status = ?,
               company_description = ?, company_website = ?, recruiter_name = ?, recruiter_email = ?,
               recruiter_phone = ?, weight_skills = ?, weight_education = ?, weight_experience = ?,
               weight_certifications = ? WHERE id = ?""",
            (
                f["title"], f["company"], f["location"], f["job_type"], f["work_mode"], f["job_category"],
                f["openings"], f["salary"], f["skills_required"], f["description"], f["status"],
                f["company_description"], f["company_website"], f["recruiter_name"], f["recruiter_email"],
                f["recruiter_phone"], f["weight_skills"], f["weight_education"], f["weight_experience"],
                f["weight_certifications"], job_id,
            ),
        )
        flash("Job updated successfully.", "success")
        return redirect(url_for("admin_jobs"))
    return render_template("admin_job_form.html", job=job)


@app.route("/admin/jobs/<int:job_id>/delete", methods=["POST"])
@admin_required
def admin_job_delete(job_id):
    for table in ["applications", "saved_jobs", "interviews"]:
        database.execute(f"DELETE FROM {table} WHERE job_id = ?", (job_id,))
    database.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    flash("Job deleted.", "success")
    return redirect(url_for("admin_jobs"))


@app.route("/admin/applicants")
@admin_required
def admin_all_applicants():
    rows = database.query_all(
        """SELECT applications.id AS application_id, applications.status, applications.applied_at,
                  applications.job_id, jobs.title AS job_title,
                  users.id AS user_id, users.fullname, users.email
           FROM applications
           JOIN users ON users.id = applications.user_id
           JOIN jobs ON jobs.id = applications.job_id
           ORDER BY applications.applied_at DESC"""
    )
    applicants = []
    for r in rows:
        job = database.query_one("SELECT * FROM jobs WHERE id = ?", (r["job_id"],))
        applicants.append({**dict(r), "score": _weighted_score_for(r["user_id"], job)})
    return render_template("admin_all_applicants.html", applicants=applicants)


@app.route("/admin/jobs/<int:job_id>/applicants")
@admin_required
def admin_applicants(job_id):
    job = database.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if not job:
        return redirect(url_for("admin_jobs"))

    rows = database.query_all(
        """SELECT applications.id AS application_id, applications.status, applications.applied_at,
                  users.id AS user_id, users.fullname, users.email,
                  interviews.id AS interview_id, interviews.scheduled_at, interviews.mode,
                  interviews.status AS interview_status
           FROM applications
           JOIN users ON users.id = applications.user_id
           LEFT JOIN interviews ON interviews.application_id = applications.id
           WHERE applications.job_id = ? ORDER BY applications.applied_at DESC""",
        (job_id,),
    )
    applicants = [
        {**dict(r), "score": _weighted_score_for(r["user_id"], job)}
        for r in rows
    ]
    return render_template("admin_applicants.html", job=job, applicants=applicants)


@app.route("/admin/applications/<int:application_id>/status", methods=["POST"])
@admin_required
def admin_update_application_status(application_id):
    new_status = request.form.get("status", "Applied")
    job_id = request.form.get("job_id")
    database.execute("UPDATE applications SET status = ? WHERE id = ?", (new_status, application_id))
    flash("Applicant status updated.", "success")
    return redirect(url_for("admin_applicants", job_id=job_id))


@app.route("/admin/applications/<int:application_id>/schedule", methods=["GET", "POST"])
@admin_required
def admin_schedule_interview(application_id):
    application = database.query_one(
        """SELECT applications.*, users.fullname, users.id AS user_id, jobs.title AS job_title, jobs.id AS job_id
           FROM applications
           JOIN users ON users.id = applications.user_id
           JOIN jobs ON jobs.id = applications.job_id
           WHERE applications.id = ?""",
        (application_id,),
    )
    if not application:
        return redirect(url_for("admin_jobs"))

    existing = database.query_one("SELECT * FROM interviews WHERE application_id = ?", (application_id,))

    if request.method == "POST":
        scheduled_at = request.form.get("scheduled_at", "")
        mode = request.form.get("mode", "Online")
        location = request.form.get("location", "").strip()
        notes = request.form.get("notes", "").strip()

        if existing:
            database.execute(
                """UPDATE interviews SET scheduled_at = ?, mode = ?, location = ?, notes = ?, status = 'Scheduled'
                   WHERE id = ?""",
                (scheduled_at, mode, location, notes, existing["id"]),
            )
        else:
            database.execute(
                """INSERT INTO interviews (application_id, user_id, job_id, scheduled_at, mode, location, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (application_id, application["user_id"], application["job_id"], scheduled_at, mode, location, notes),
            )
        database.execute("UPDATE applications SET status = 'Interview Scheduled' WHERE id = ?", (application_id,))

        flash("Interview scheduled successfully.", "success")
        return redirect(url_for("admin_applicants", job_id=application["job_id"]))

    return render_template("admin_schedule_interview.html", application=application, interview=existing)


@app.route("/admin/interviews")
@admin_required
def admin_interviews():
    interviews = database.query_all(
        """SELECT interviews.*, users.fullname, jobs.title AS job_title
           FROM interviews
           JOIN users ON users.id = interviews.user_id
           JOIN jobs ON jobs.id = interviews.job_id
           ORDER BY interviews.scheduled_at ASC"""
    )
    return render_template("admin_interviews.html", interviews=interviews)


@app.route("/admin/interviews/<int:interview_id>/update", methods=["POST"])
@admin_required
def admin_update_interview(interview_id):
    new_status = request.form.get("status", "Scheduled")
    database.execute("UPDATE interviews SET status = ? WHERE id = ?", (new_status, interview_id))
    flash("Interview updated.", "success")
    return redirect(url_for("admin_interviews"))


@app.route("/admin/jobs/<int:job_id>/ranking")
@admin_required
def admin_ranking(job_id):
    job = database.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if not job:
        return redirect(url_for("admin_jobs"))

    rows = database.query_all(
        """SELECT users.id AS user_id, users.fullname, users.email, applications.status
           FROM applications JOIN users ON users.id = applications.user_id
           WHERE applications.job_id = ?""",
        (job_id,),
    )
    ranked = sorted(
        ({**dict(r), "score": _weighted_score_for(r["user_id"], job)} for r in rows),
        key=lambda x: x["score"],
        reverse=True,
    )
    return render_template("admin_ranking.html", job=job, ranked=ranked)


@app.route("/admin/candidates/<int:user_id>")
@admin_required
def admin_candidate_profile(user_id):
    candidate = database.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    if not candidate:
        return redirect(url_for("admin_jobs"))
    profile_row = database.query_one("SELECT * FROM profile WHERE user_id = ?", (user_id,))
    resume_row = database.query_one(
        "SELECT * FROM resumes WHERE user_id = ? ORDER BY uploaded_at DESC LIMIT 1", (user_id,)
    )
    skills = _candidate_skills_for(user_id, profile_row)
    return render_template(
        "admin_candidate_profile.html", candidate=candidate, profile=profile_row,
        resume=resume_row, skills=skills, in_talent_pool=_is_in_talent_pool(user_id),
    )


@app.route("/admin/users")
@admin_required
def admin_users():
    users = database.query_all(
        """SELECT users.*,
                  (SELECT COUNT(*) FROM applications WHERE applications.user_id = users.id) AS applied_count,
                  (SELECT COUNT(*) FROM saved_jobs WHERE saved_jobs.user_id = users.id) AS saved_count
           FROM users WHERE role = 'user' ORDER BY created_at DESC"""
    )
    return render_template("admin_users.html", users=users)


@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    target = database.query_one("SELECT * FROM users WHERE id = ? AND role = 'user'", (user_id,))
    if not target:
        flash("User not found.", "error")
        return redirect(url_for("admin_users"))

    for r in database.query_all("SELECT * FROM resumes WHERE user_id = ?", (user_id,)):
        try:
            os.remove(os.path.join(app.config["UPLOAD_FOLDER"], r["filename"]))
        except OSError:
            pass

    for table in ["resumes", "applications", "saved_jobs", "mock_interviews", "notification_settings", "profile", "interviews", "talent_pool"]:
        database.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
    database.execute("DELETE FROM users WHERE id = ?", (user_id,))

    flash(f"{target['fullname']}'s account has been removed.", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/talent_pool")
@admin_required
def admin_talent_pool():
    query = request.args.get("q", "").strip().lower()
    rows = database.query_all(
        """SELECT talent_pool.notes, talent_pool.added_at, users.id AS user_id, users.fullname, users.email
           FROM talent_pool JOIN users ON users.id = talent_pool.user_id
           ORDER BY talent_pool.added_at DESC"""
    )
    pool = []
    for r in rows:
        skills = _candidate_skills_for(r["user_id"])
        resume = database.query_one(
            "SELECT score FROM resumes WHERE user_id = ? ORDER BY uploaded_at DESC LIMIT 1", (r["user_id"],)
        )
        if query and query not in r["fullname"].lower() and not any(query in s.lower() for s in skills):
            continue
        pool.append({**dict(r), "skills": skills, "resume_score": resume["score"] if resume else None})
    return render_template("admin_talent_pool.html", pool=pool, query=request.args.get("q", ""))


@app.route("/admin/talent_pool/<int:user_id>/add", methods=["POST"])
@admin_required
def admin_talent_pool_add(user_id):
    database.execute(
        "INSERT OR IGNORE INTO talent_pool (user_id, added_by) VALUES (?, ?)",
        (user_id, session["user_id"]),
    )
    flash("Candidate added to Talent Pool.", "success")
    return redirect(request.referrer or url_for("admin_talent_pool"))


@app.route("/admin/talent_pool/<int:user_id>/remove", methods=["POST"])
@admin_required
def admin_talent_pool_remove(user_id):
    database.execute("DELETE FROM talent_pool WHERE user_id = ?", (user_id,))
    flash("Candidate removed from Talent Pool.", "success")
    return redirect(request.referrer or url_for("admin_talent_pool"))


@app.route("/admin/rediscovery")
@admin_required
def admin_rediscovery():
    jobs = database.query_all("SELECT * FROM jobs ORDER BY posted_at DESC")
    job_id = request.args.get("job_id", type=int)
    selected_job = None
    candidates = []

    if job_id:
        selected_job = database.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if selected_job:
            already_applied = {
                r["user_id"] for r in database.query_all(
                    "SELECT user_id FROM applications WHERE job_id = ?", (job_id,)
                )
            }
            all_users = database.query_all("SELECT * FROM users WHERE role = 'user'")
            scored = []
            for u in all_users:
                if u["id"] in already_applied:
                    continue
                profile = _candidate_profile_for(u["id"])
                skills = _candidate_skills_for(u["id"], profile)
                if not skills:
                    continue
                score = ai_engine.calculate_weighted_match_score(skills, profile, selected_job)
                scored.append({
                    "user_id": u["id"], "fullname": u["fullname"], "email": u["email"],
                    "skills": skills, "score": score, "in_talent_pool": _is_in_talent_pool(u["id"]),
                })
            scored.sort(key=lambda x: x["score"], reverse=True)
            candidates = scored[:10]

    return render_template(
        "admin_rediscovery.html", jobs=jobs, selected_job=selected_job, candidates=candidates,
    )


@app.route("/admin/analytics")
@admin_required
def admin_analytics():
    total_jobs = database.query_one("SELECT COUNT(*) AS c FROM jobs")["c"]
    total_applicants = database.query_one("SELECT COUNT(*) AS c FROM applications")["c"]
    total_interviews = database.query_one("SELECT COUNT(*) AS c FROM interviews")["c"]

    status_rows = database.query_all(
        "SELECT status, COUNT(*) AS c FROM applications GROUP BY status"
    )
    status_counts = {r["status"]: r["c"] for r in status_rows}

    top_jobs = database.query_all(
        """SELECT jobs.title, COUNT(applications.id) AS applicant_count
           FROM jobs LEFT JOIN applications ON applications.job_id = jobs.id
           GROUP BY jobs.id ORDER BY applicant_count DESC LIMIT 5"""
    )

    interview_status_rows = database.query_all(
        "SELECT status, COUNT(*) AS c FROM interviews GROUP BY status"
    )
    interview_counts = {r["status"]: r["c"] for r in interview_status_rows}

    applications = database.query_all(
        "SELECT user_id, job_id FROM applications"
    )
    scores = []
    for a in applications:
        job = database.query_one("SELECT * FROM jobs WHERE id = ?", (a["job_id"],))
        if job:
            scores.append(_weighted_score_for(a["user_id"], job))
    avg_match_score = round(sum(scores) / len(scores)) if scores else 0

    return render_template(
        "admin_analytics.html",
        total_jobs=total_jobs, total_applicants=total_applicants, total_interviews=total_interviews,
        status_counts=status_counts, top_jobs=top_jobs, interview_counts=interview_counts,
        avg_match_score=avg_match_score,
    )
