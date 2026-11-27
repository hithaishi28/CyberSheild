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


def save_analysis(kind, text, language, score, category):
    with connection() as db:
        cur = db.execute(
            "INSERT INTO analyses(kind,input,language,score,category) VALUES(?,?,?,?,?)",
            (kind, text[:4000], language, score, category),
        )
        return cur.lastrowid


def clear_history():
    """Clear stored local demo records across all tables."""
    with connection() as db:
        db.executescript("""
        DELETE FROM analyses;
        DELETE FROM quiz_results;
        DELETE FROM simulator_progress;
        DELETE FROM permission_reviews;
        DELETE FROM learning_progress;
        """)


def dashboard():
    with connection() as db:
        counts = {r["kind"]: r["n"] for r in db.execute("SELECT kind,COUNT(*) n FROM analyses GROUP BY kind")}
        quizzes = db.execute("SELECT COUNT(*) n, COALESCE(AVG(100.0*score/total),0) avg FROM quiz_results").fetchone()
        sims = db.execute("SELECT COUNT(*) n, COALESCE(AVG(score),0) avg FROM simulator_progress").fetchone()
        perms = db.execute("SELECT COUNT(*) n, COALESCE(AVG(risk),0) avg FROM permission_reviews").fetchone()
        history = [
            dict(r)
            for r in db.execute(
                "SELECT id,kind,input,language,score,category,created_at FROM analyses ORDER BY id DESC LIMIT 12"
            )
        ]
        risk_rows = db.execute("SELECT category, COUNT(*) n FROM analyses GROUP BY category").fetchall()
        risk_breakdown = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
        for row in risk_rows:
            if row["category"] in risk_breakdown:
                risk_breakdown[row["category"]] = row["n"]

        completed_lessons = [
            r["lesson"]
            for r in db.execute("SELECT lesson FROM learning_progress ORDER BY completed_at ASC, rowid ASC")
        ]
        completed_scenarios = {
            r["scenario"]: {"attempts": r["attempts"], "best_score": r["best_score"]}
            for r in db.execute(
                "SELECT scenario, COUNT(*) attempts, MAX(score) best_score FROM simulator_progress GROUP BY scenario"
            )
        }
        activities = [
            dict(r)
            for r in db.execute("""
              SELECT kind, detail, created_at FROM (
                SELECT id AS seq, kind, category || ' indicator (' || score || '/100)' detail, created_at FROM analyses
                UNION ALL SELECT id, 'quiz', 'Score ' || score || '/' || total, created_at FROM quiz_results
                UNION ALL SELECT id, 'simulator', scenario || ' · ' || score || '% safe choices', created_at FROM simulator_progress
                UNION ALL SELECT id, 'permissions', risk || '/100 awareness indicator', created_at FROM permission_reviews
                UNION ALL SELECT rowid, 'lesson', lesson || ' completed', completed_at FROM learning_progress
              ) ORDER BY created_at DESC, seq DESC LIMIT 12
            """)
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
