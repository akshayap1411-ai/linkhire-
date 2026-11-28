"""
Placeholder AI logic for LinkHire.

Every function here uses simple, explainable, deterministic heuristics
(keyword matching, overlap ratios, word counts) instead of a trained
model. They are written so the surrounding routes/templates don't need
to change when a real NLP/ML model is plugged in later - only the
function bodies would be replaced.
"""

import re
from datetime import date

SKILL_VOCABULARY = [
    "Python", "Java", "C++", "C", "JavaScript", "TypeScript", "HTML", "CSS",
    "SQL", "NoSQL", "MongoDB", "MySQL", "PostgreSQL", "Flask", "Django",
    "React", "Angular", "Node.js", "Machine Learning", "Deep Learning",
    "TensorFlow", "PyTorch", "NLP", "Data Analysis", "Pandas", "NumPy",
    "Power BI", "Tableau", "Excel", "REST API", "Git", "Docker", "Kubernetes",
    "AWS", "Azure", "Linux", "Spring Boot", "Communication", "Teamwork",
    "Leadership", "Problem Solving", "Project Management",
]

INTERVIEW_QUESTION_BANK = {
    "Python Developer": [
        "What is the difference between a list and a tuple in Python?",
        "Explain how Flask handles routing and request/response cycles.",
        "How would you connect a Flask app to a SQLite database safely?",
        "What are decorators in Python and where have you used them?",
        "How do you handle exceptions in a production Python application?",
    ],
    "Data Analyst": [
        "How do you handle missing or inconsistent data in a dataset?",
        "Explain the difference between INNER JOIN and LEFT JOIN in SQL.",
        "How would you present your findings to a non-technical stakeholder?",
        "What steps do you take to validate the accuracy of your analysis?",
        "Describe a time you used a dashboard/report to influence a decision.",
    ],
    "AI/ML Engineer": [
        "What is the difference between supervised and unsupervised learning?",
        "How do you handle overfitting in a machine learning model?",
        "Explain precision, recall and F1-score in your own words.",
        "What steps would you take to deploy a trained model into production?",
        "Describe a machine learning project you have worked on end to end.",
    ],
    "Frontend Developer": [
        "What is the difference between flexbox and grid in CSS?",
        "How do you make a web page responsive across screen sizes?",
        "Explain how state management works in a frontend framework you know.",
        "How do you debug a layout issue in the browser?",
        "Describe how you would optimize a slow-loading web page.",
    ],
    "Java Developer": [
        "Explain the difference between an abstract class and an interface.",
        "How does Spring Boot simplify building REST APIs?",
        "What is the purpose of exception handling in Java, with an example?",
        "How do you manage database connections safely in a Java application?",
        "Describe your approach to writing unit tests for your code.",
    ],
}

GENERIC_QUESTIONS = [
    "Tell us about yourself and your career goals.",
    "Describe a challenging project you worked on and how you handled it.",
    "Why should we hire you for this role?",
]


def extract_skills_from_text(text):
    lower = (text or "").lower()
    return [s for s in SKILL_VOCABULARY if re.search(r"\b" + re.escape(s.lower()) + r"\b", lower)]


def analyze_resume(filepath, original_name, fallback_skills_text=""):
    """Resume analysis + skill extraction.

    Plain-text resumes are scanned directly against a skill vocabulary.
    Other formats (pdf/doc/docx) fall back to the skills already saved on
    the user's profile, since parsing those needs an extra library
    (pdfminer/python-docx) that can be added later without changing callers.
    """
    extracted = []
    if original_name.lower().endswith(".txt"):
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                extracted = extract_skills_from_text(f.read())
        except OSError:
            extracted = []

    estimated = False
    if not extracted and fallback_skills_text:
        extracted = [s.strip() for s in fallback_skills_text.split(",") if s.strip()]
        estimated = True

    score = min(97, 40 + len(extracted) * 6)

    suggestions = []
    if len(extracted) < 5:
        suggestions.append("Add more relevant technical skills and keywords so ATS systems pick up your resume.")
    if "Project Management" not in extracted and "Leadership" not in extracted:
        suggestions.append("Highlight leadership or project-ownership experience if you have any.")
    suggestions.append("Quantify achievements with numbers, e.g. 'improved query speed by 30%'.")
    suggestions.append("Keep the resume to 1-2 pages using a clean, ATS-friendly layout.")

    return {
        "skills": extracted,
        "score": score,
        "suggestions": suggestions[:4],
        "estimated": estimated,
    }


def calculate_match_score(candidate_skills, job_skills_text, job_description=""):
    """Overlap-based match score between a candidate's skills and a job."""
    job_text = f"{job_skills_text or ''} {job_description or ''}".lower()
    if not candidate_skills:
        return 40
    matched = sum(1 for s in candidate_skills if s.lower() in job_text)
    ratio = matched / max(len(candidate_skills), 1)
    return max(30, min(99, int(40 + ratio * 60)))


def _education_signal(profile_row):
    if not profile_row:
        return 40
    return 85 if (profile_row["degree"] or profile_row["graduation_year"]) else 45


def _experience_signal(profile_row):
    if not profile_row:
        return 40
    return 80 if profile_row["experience"] else 45


def _certifications_signal(profile_row):
    if not profile_row:
        return 30
    return 85 if profile_row["certifications"] else 40


def calculate_weighted_match_score(candidate_skills, profile_row, job_row):
    """Job Match Score used for recommendations/ranking, weighted per-job by
    the recruiter's Matching Criteria sliders (skills/education/experience/
    certifications). Falls back to sensible defaults for jobs posted before
    those weights existed."""
    def weight(key, default):
        try:
            value = job_row[key]
        except (IndexError, KeyError):
            value = None
        return value if value is not None else default

    weights = {
        "skills": weight("weight_skills", 55),
        "education": weight("weight_education", 20),
        "experience": weight("weight_experience", 15),
        "certifications": weight("weight_certifications", 10),
    }
    total_weight = sum(weights.values()) or 1

    scores = {
        "skills": calculate_match_score(candidate_skills, job_row["skills_required"], job_row["description"]),
        "education": _education_signal(profile_row),
        "experience": _experience_signal(profile_row),
        "certifications": _certifications_signal(profile_row),
    }

    weighted = sum(scores[k] * weights[k] for k in weights) / total_weight
    return max(30, min(99, round(weighted)))


def calculate_age(dob_str):
    if not dob_str:
        return None
    try:
        year, month, day = map(int, dob_str.split("-"))
        born = date(year, month, day)
    except (ValueError, AttributeError, TypeError):
        return None
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def check_exam_eligibility(profile_row, exam_row):
    age = calculate_age(profile_row["dob"] if profile_row else None)
    has_qualification = bool(
        profile_row and (profile_row["degree"] or profile_row["twelfth"] or profile_row["tenth"])
    )

    reasons = []
    age_ok = True
    if age is not None:
        if exam_row["min_age"] and age < exam_row["min_age"]:
            age_ok = False
            reasons.append(f"Minimum age required is {exam_row['min_age']}")
        if exam_row["max_age"] and age > exam_row["max_age"]:
            age_ok = False
            reasons.append(f"Maximum age allowed is {exam_row['max_age']}")
    else:
        reasons.append("Add your date of birth in Profile for an accurate age check")

    if not has_qualification:
        reasons.append("Complete your education details in Profile")

    return {
        "eligible": age_ok and has_qualification,
        "age": age,
        "reasons": reasons,
    }


def generate_job_description(title, skills_required="", company="", location="", brief=""):
    """Templated job-description generator - fills a standard job-post
    structure from the title/skills/company/location the recruiter already
    typed (the AI Hiring Copilot brief is an alternate, free-text way to
    supply the same information), instead of leaving the description box blank.
    """
    brief_skills = extract_skills_from_text(brief) if brief else []

    title = title or (brief.strip().split(" with ")[0].split(" in ")[0][:60] if brief else "") or "this role"
    company_part = f" at {company}" if company else ""
    location_part = f" This is a {location} position." if location else ""

    skills_list = [s.strip() for s in (skills_required or "").split(",") if s.strip()]
    for s in brief_skills:
        if s not in skills_list:
            skills_list.append(s)

    if skills_list:
        skills_sentence = "The ideal candidate is skilled in " + ", ".join(skills_list) + "."
        requirements = "\n".join(f"- Hands-on experience with {s}" for s in skills_list)
    else:
        skills_sentence = "The ideal candidate is a quick learner with strong problem-solving skills."
        requirements = "- Relevant technical skills for the role\n- Good communication and teamwork"

    description = (
        f"We are looking for a {title}{company_part} to join our growing team.{location_part}\n\n"
        f"{skills_sentence}\n\n"
        f"Responsibilities:\n"
        f"- Collaborate with the team to design, build and maintain quality solutions\n"
        f"- Take ownership of assigned tasks from planning through delivery\n"
        f"- Continuously learn and apply best practices\n\n"
        f"Requirements:\n"
        f"{requirements}\n"
        f"- Good communication and collaboration skills"
    )

    return {"description": description, "title": title, "skills": skills_list}


def generate_interview_questions(role):
    bank = INTERVIEW_QUESTION_BANK.get(role, [])
    return (bank + GENERIC_QUESTIONS)[:8]


def question_hint(question):
    """A short coaching hint shown right after the candidate answers a
    question, before they see the next one - keyword-derived when the
    question names a specific technology, otherwise generic interview advice."""
    keywords = extract_skills_from_text(question)
    if keywords:
        return f"A strong answer usually mentions: {', '.join(keywords)}. Back it up with a real example if you can."
    return "Use the STAR method - Situation, Task, Action, Result - to structure your answer."


def evaluate_interview(questions, answers):
    details = []
    total = 0
    for question, answer in zip(questions, answers):
        answer = (answer or "").strip()
        words = len(answer.split())
        keywords = extract_skills_from_text(question)
        matched_keywords = [k for k in keywords if k.lower() in answer.lower()]
        keyword_bonus = min(20, len(matched_keywords) * 10)

        if words == 0:
            band, tip, points = "Not answered", "Try to answer every question, even briefly.", 0
        elif words < 15:
            band, tip, points = "Needs more detail", "Expand your answer with a specific example.", 45
        elif words < 40:
            band, tip, points = "Good", "Solid answer - add a measurable result if you can.", 65
        else:
            band, tip, points = "Excellent", "Well explained with good detail.", 80

        points = min(100, points + keyword_bonus)
        if matched_keywords and band != "Not answered":
            tip += f" Nice use of relevant terms: {', '.join(matched_keywords)}."

        details.append({"question": question, "answer": answer, "band": band, "tip": tip})
        total += points

    score = round(total / len(questions)) if questions else 0
    if score >= 80:
        overall = "Great job! You're well prepared for this role."
    elif score >= 60:
        overall = "Good attempt. Add more specific, detailed examples to strengthen your answers."
    else:
        overall = "Keep practicing - try to elaborate more with real examples and numbers."

    return {"score": score, "overall": overall, "details": details}
