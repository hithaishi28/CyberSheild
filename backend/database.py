"""SQLite storage for CyberShield's local, anonymous demo."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3

DB_PATH = Path(os.environ.get("CYBERSHIELD_DB_PATH", Path(__file__).resolve().parent / "cybershield.sqlite3"))


@contextmanager
def connection():
    db = sqlite3.connect(DB_PATH, timeout=10.0)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    finally:
        db.close()


def init_db():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS analyses (
          id INTEGER PRIMARY KEY, kind TEXT NOT NULL, input TEXT NOT NULL,
          language TEXT, score INTEGER, category TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS quiz_results (
          id INTEGER PRIMARY KEY, score INTEGER NOT NULL, total INTEGER NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS simulator_progress (
          id INTEGER PRIMARY KEY, scenario TEXT NOT NULL, score INTEGER NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS permission_reviews (
          id INTEGER PRIMARY KEY, permissions TEXT NOT NULL, risk INTEGER NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS learning_progress (
          lesson TEXT PRIMARY KEY, completed_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        # Additive migration: existing anonymous demo records remain intact.
        for table in ("analyses", "quiz_results", "simulator_progress", "permission_reviews", "learning_progress"):
            columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
            if "user_id" not in columns:
                db.execute(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER")
        db.execute("""CREATE TABLE IF NOT EXISTS user_learning_progress (
            user_id INTEGER NOT NULL, lesson TEXT NOT NULL, completed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, lesson)
        )""")


def save_analysis(kind, text, language, score, category, user_id=None):
    with connection() as db:
        cur = db.execute(
            "INSERT INTO analyses(kind,input,language,score,category,user_id) VALUES(?,?,?,?,?,?)",
            (kind, text[:4000], language, score, category, user_id),
        )
        return cur.lastrowid


def clear_history(user_id=None):
    """Clear stored local demo records across all tables."""
    with connection() as db:
        for table in ("analyses", "quiz_results", "simulator_progress", "permission_reviews", "learning_progress"):
            if user_id is None: db.execute(f"DELETE FROM {table}")
            else: db.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))


def dashboard(user_id=None):
    with connection() as db:
        clause, params = ("user_id IS NULL", ()) if user_id is None else ("user_id = ?", (user_id,))
        counts = {r["kind"]: r["n"] for r in db.execute(f"SELECT kind,COUNT(*) n FROM analyses WHERE {clause} GROUP BY kind", params)}
        quizzes = db.execute(f"SELECT COUNT(*) n, COALESCE(AVG(100.0*score/total),0) avg FROM quiz_results WHERE {clause}", params).fetchone()
        sims = db.execute(f"SELECT COUNT(*) n, COALESCE(AVG(score),0) avg FROM simulator_progress WHERE {clause}", params).fetchone()
        perms = db.execute(f"SELECT COUNT(*) n, COALESCE(AVG(risk),0) avg FROM permission_reviews WHERE {clause}", params).fetchone()
        history = [
            dict(r)
            for r in db.execute(
                f"SELECT id,kind,input,language,score,category,created_at FROM analyses WHERE {clause} ORDER BY id DESC LIMIT 12", params
            )
        ]
        risk_rows = db.execute(f"SELECT category, COUNT(*) n FROM analyses WHERE {clause} GROUP BY category", params).fetchall()
        risk_breakdown = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
        for row in risk_rows:
            if row["category"] in risk_breakdown:
                risk_breakdown[row["category"]] = row["n"]

        lesson_table = "learning_progress" if user_id is None else "user_learning_progress"
        lesson_clause, lesson_params = ("user_id IS NULL", ()) if user_id is None else ("user_id = ?", (user_id,))
        completed_lessons = [r["lesson"] for r in db.execute(f"SELECT lesson FROM {lesson_table} WHERE {lesson_clause} ORDER BY completed_at ASC", lesson_params)]
        completed_scenarios = {
            r["scenario"]: {"attempts": r["attempts"], "best_score": r["best_score"]}
            for r in db.execute(
                f"SELECT scenario, COUNT(*) attempts, MAX(score) best_score FROM simulator_progress WHERE {clause} GROUP BY scenario", params
            )
        }
        activities = [
            dict(r)
            for r in db.execute(f"""
              SELECT kind, detail, created_at FROM (
                SELECT id AS seq, kind, category || ' indicator (' || score || '/100)' detail, created_at FROM analyses WHERE {clause}
                UNION ALL SELECT id, 'quiz', 'Score ' || score || '/' || total, created_at FROM quiz_results WHERE {clause}
                UNION ALL SELECT id, 'simulator', scenario || ' · ' || score || '% safe choices', created_at FROM simulator_progress WHERE {clause}
                UNION ALL SELECT id, 'permissions', risk || '/100 awareness indicator', created_at FROM permission_reviews WHERE {clause}
                UNION ALL SELECT rowid, 'lesson', lesson || ' completed', completed_at FROM learning_progress WHERE {clause}
              ) ORDER BY created_at DESC, seq DESC LIMIT 12
            """, params * 5)
        ]
        return {
            "screenshots": counts.get("screenshot", 0),
            "messages": counts.get("message", 0),
            "quizzes": quizzes["n"],
            "quiz_average": round(quizzes["avg"]),
            "scenarios": sims["n"],
            "simulator_average": round(sims["avg"]),
            "permission_reviews": perms["n"],
            "permission_average": round(perms["avg"]),
            "lessons_completed": len(completed_lessons),
            "lessons_total": 6,
            "completed_lessons": completed_lessons,
            "completed_scenarios": completed_scenarios,
            "risk_breakdown": risk_breakdown,
            "activities": activities,
            "history": history,
        }
