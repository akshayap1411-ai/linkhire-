import sqlite3

from flask import g
from werkzeug.security import generate_password_hash

DB_NAME = "jobportal.db"


def connect():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _ensure_column(cursor, table, column, definition):
    """Adds a column to an existing table if it isn't there yet - lets us
    extend the schema (e.g. adding job posting fields) without wiping data
    already saved under the old schema."""
    existing = {row[1] for row in cursor.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def get_db():
    """Per-request connection, reused across the request via flask.g."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=()):
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=()):
    db = get_db()
    cur = db.execute(sql, params)
    db.commit()
    return cur.lastrowid


def create_tables():
    conn = connect()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fullname TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS profile (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        phone TEXT,
        dob TEXT,
        gender TEXT,
        city TEXT,
        state TEXT,
        country TEXT,
        linkedin TEXT,
        github TEXT,
        portfolio TEXT,
        college TEXT,
        university TEXT,
        degree TEXT,
        specialization TEXT,
        graduation_year TEXT,
        cgpa TEXT,
        tenth TEXT,
        twelfth TEXT,
        preferred_role TEXT,
        preferred_location TEXT,
        experience TEXT,
        salary TEXT,
        availability TEXT,
        employment_type TEXT,
        skills TEXT,
        certifications TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS resumes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        filename TEXT NOT NULL,
        original_name TEXT NOT NULL,
        uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        extracted_skills TEXT,
        score INTEGER,
        suggestions TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        company TEXT NOT NULL,
        location TEXT,
        job_type TEXT DEFAULT 'Full Time',
        salary TEXT,
        skills_required TEXT,
        description TEXT,
        status TEXT DEFAULT 'Open',
        posted_by INTEGER,
        posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (posted_by) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        job_id INTEGER,
        status TEXT DEFAULT 'Applied',
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (job_id) REFERENCES jobs(id),
        UNIQUE(user_id, job_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS saved_jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        job_id INTEGER,
        saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (job_id) REFERENCES jobs(id),
        UNIQUE(user_id, job_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gov_exams (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        full_name TEXT,
        conducting_body TEXT,
        min_age INTEGER,
        max_age INTEGER,
        qualification TEXT,
        category TEXT,
        description TEXT,
        official_link TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mock_interviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        job_role TEXT,
        questions TEXT,
        answers TEXT,
        feedback TEXT,
        score INTEGER,
        status TEXT DEFAULT 'In Progress',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS api_tokens (
        token TEXT PRIMARY KEY,
        user_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notification_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        email_notifications INTEGER DEFAULT 1,
        job_alerts INTEGER DEFAULT 1,
        weekly_summary INTEGER DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS talent_pool (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        added_by INTEGER,
        notes TEXT,
        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (added_by) REFERENCES users(id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS interviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        application_id INTEGER UNIQUE,
        user_id INTEGER,
        job_id INTEGER,
        scheduled_at TEXT,
        mode TEXT,
        location TEXT,
        notes TEXT,
        status TEXT DEFAULT 'Scheduled',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (application_id) REFERENCES applications(id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (job_id) REFERENCES jobs(id)
    )
    """)

    for column, definition in [
        ("job_category", "TEXT"),
        ("work_mode", "TEXT"),
        ("openings", "INTEGER DEFAULT 1"),
        ("company_description", "TEXT"),
        ("company_website", "TEXT"),
        ("recruiter_name", "TEXT"),
        ("recruiter_email", "TEXT"),
        ("recruiter_phone", "TEXT"),
        ("weight_skills", "INTEGER DEFAULT 55"),
        ("weight_education", "INTEGER DEFAULT 20"),
        ("weight_experience", "INTEGER DEFAULT 15"),
        ("weight_certifications", "INTEGER DEFAULT 10"),
    ]:
        _ensure_column(cursor, "jobs", column, definition)

    _ensure_column(cursor, "resumes", "skills_source", "TEXT DEFAULT 'extracted'")

    conn.commit()
    conn.close()
    print("Database and tables created successfully!")


def seed_data():
    """Seeds a demo admin account, sample jobs and government exam data.
    Safe to run multiple times - only inserts when tables are empty."""
    conn = connect()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users (fullname, email, password, role) VALUES (?, ?, ?, 'admin')",
            ("LinkHire Admin", "admin@linkhire.com", generate_password_hash("Admin@123")),
        )

    cur.execute("SELECT COUNT(*) FROM jobs")
    if cur.fetchone()[0] == 0:
        sample_jobs = [
            ("Python Developer", "Tech Solutions Pvt. Ltd.", "Hyderabad", "Full Time", "6-10 LPA",
             "Python, Flask, SQL, REST API, Git",
             "Build and maintain backend services using Python and Flask."),
            ("Data Analyst", "Infosys", "Bengaluru", "Full Time", "5-9 LPA",
             "SQL, Excel, Python, Power BI, Data Analysis",
             "Analyze business data and build dashboards for stakeholders."),
            ("AI / ML Engineer", "TCS", "Pune", "Full Time", "8-15 LPA",
             "Python, Machine Learning, TensorFlow, NLP, Deep Learning",
             "Design and train ML models for enterprise products."),
            ("Frontend Developer", "Wipro", "Remote", "Full Time", "4-8 LPA",
             "HTML, CSS, JavaScript, React",
             "Develop responsive user interfaces for web applications."),
            ("Java Developer", "Accenture", "Chennai", "Full Time", "5-9 LPA",
             "Java, Spring Boot, SQL, REST API, Git",
             "Develop and maintain enterprise Java applications."),
            ("Data Science Intern", "Cognizant", "Remote", "Internship", "15k-25k /month",
             "Python, Pandas, NumPy, Machine Learning, Data Analysis",
             "Assist the analytics team with data cleaning and model building."),
        ]
        cur.executemany(
            """INSERT INTO jobs (title, company, location, job_type, salary, skills_required, description)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            sample_jobs,
        )

    gov_exam_data = [
        ("UPSC CSE", "Civil Services Examination", "Union Public Service Commission",
         21, 32, "Bachelor's Degree from a recognized university",
         "General/EWS (upper age relaxed for OBC/SC/ST/PwBD/Ex-Servicemen)",
         "National-level exam for recruitment to IAS, IPS, IFS and other central civil services. "
         "Age is reckoned as on 1 August of the exam year.",
         "https://upsc.gov.in"),
        ("SSC CGL", "Combined Graduate Level Examination", "Staff Selection Commission",
         18, 32, "Bachelor's Degree from a recognized university",
         "General/OBC/SC/ST (age relaxation applies for reserved categories)",
         "Recruitment exam for Group B and C posts in central government ministries and departments. "
         "Exact age limit can vary slightly by post.",
         "https://ssc.gov.in"),
        ("RRB NTPC", "Non-Technical Popular Categories Exam", "Railway Recruitment Board",
         18, 36, "12th Pass (undergraduate posts) or Bachelor's Degree (graduate posts)",
         "General/OBC/SC/ST (age relaxation applies for reserved categories)",
         "Recruitment exam for non-technical posts in Indian Railways. Undergraduate-level posts: 18-33 years; "
         "graduate-level posts: 18-36 years. Apply via the centralized RRB portal.",
         "https://www.rrbapply.gov.in"),
        ("IBPS PO", "Probationary Officer Examination", "Institute of Banking Personnel Selection",
         20, 30, "Bachelor's Degree in any discipline",
         "General/OBC/SC/ST (age relaxation applies for reserved categories)",
         "Recruitment exam for Probationary Officer posts in public sector banks. "
         "Age is reckoned as per the date in that year's official notification.",
         "https://www.ibps.in"),
        ("TNPSC Group 1", "Group 1 Services Examination", "Tamil Nadu Public Service Commission",
         21, 32, "Bachelor's Degree from a recognized university",
         "General/BC/MBC/SC/ST (maximum age varies by category - check notification)",
         "State-level exam for administrative posts (Deputy Collector, DSP and more) in the Tamil Nadu government. "
         "Maximum age limit and relaxation vary by category.",
         "https://www.tnpsc.gov.in"),
    ]

    cur.execute("SELECT COUNT(*) FROM gov_exams")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            """INSERT INTO gov_exams (name, full_name, conducting_body, min_age, max_age, qualification, category, description, official_link)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            gov_exam_data,
        )
    else:
        # Keep exams already in the database in sync with verified official data
        # (names/links change over time - e.g. SSC moved to ssc.gov.in, RRB centralized
        # applications under rrbapply.gov.in) without wiping other saved data.
        cur.executemany(
            """UPDATE gov_exams SET full_name = ?, conducting_body = ?, min_age = ?, max_age = ?,
               qualification = ?, category = ?, description = ?, official_link = ? WHERE name = ?""",
            [(full_name, body, min_age, max_age, qual, cat, desc, link, name)
             for name, full_name, body, min_age, max_age, qual, cat, desc, link in gov_exam_data],
        )

    conn.commit()
    conn.close()
    print("Seed data inserted (admin login: admin@linkhire.com / Admin@123)")


if __name__ == "__main__":
    create_tables()
    seed_data()
