"""SQLite storage for CyberShield's local, anonymous demo."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import re
import json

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
        analysis_columns={row["name"] for row in db.execute("PRAGMA table_info(analyses)")}
        if "scam_category" not in analysis_columns: db.execute("ALTER TABLE analyses ADD COLUMN scam_category TEXT")
        if "warning_signals" not in analysis_columns: db.execute("ALTER TABLE analyses ADD COLUMN warning_signals TEXT NOT NULL DEFAULT '[]'")
        db.execute("""CREATE TABLE IF NOT EXISTS user_learning_progress (
            user_id INTEGER NOT NULL, lesson TEXT NOT NULL, completed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, lesson)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS scam_reports (
          id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
          anonymous INTEGER NOT NULL DEFAULT 0, category TEXT NOT NULL, channel TEXT NOT NULL,
          description TEXT NOT NULL, incident_date TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS quiz_answer_results (
          id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
          topic TEXT NOT NULL, correct INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS simulator_attempts (
          id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
          scenario TEXT NOT NULL, difficulty TEXT NOT NULL DEFAULT 'Beginner',
          started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT, score INTEGER
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS attack_chain_interactions (
          id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
          category TEXT NOT NULL, current_risk_stage INTEGER, source TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")


def save_analysis(kind, text, language, score, category, user_id=None, scam_category=None, warning_signals=None):
    # Keep dashboard history useful while stripping common secrets and identifiers first.
    text=re.sub(r"(?i)\b(?:otp|pin|password|passcode|cvv|card number|account number)\s*[:= -]*\s*[a-z0-9-]{4,}\b|\b\d{10,18}\b|\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[redacted sensitive detail]", text)
    with connection() as db:
        cur = db.execute(
            "INSERT INTO analyses(kind,input,language,score,category,user_id,scam_category,warning_signals) VALUES(?,?,?,?,?,?,?,?)",
            (kind, text[:4000], language, score, category, user_id, scam_category, json.dumps(warning_signals if isinstance(warning_signals,list) else [])[:4000]),
        )
        return cur.lastrowid


def clear_history(user_id=None):
    """Clear stored local demo records across all tables."""
    with connection() as db:
        for table in ("analyses", "quiz_results", "simulator_progress", "permission_reviews", "learning_progress"):
            if user_id is None: db.execute(f"DELETE FROM {table}")
            else: db.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        if user_id is None:
            db.execute("DELETE FROM simulator_attempts")
            db.execute("DELETE FROM attack_chain_interactions")
            db.execute("DELETE FROM scam_reports WHERE user_id IS NULL")
            db.execute("DELETE FROM quiz_answer_results WHERE user_id IS NULL")
        else:
            db.execute("DELETE FROM simulator_attempts WHERE user_id=?",(user_id,))
            db.execute("DELETE FROM attack_chain_interactions WHERE user_id=?",(user_id,))
            db.execute("DELETE FROM scam_reports WHERE user_id=?",(user_id,))
            db.execute("DELETE FROM quiz_answer_results WHERE user_id=?",(user_id,))


def dashboard(user_id=None):
    with connection() as db:
        clause, params = ("user_id IS NULL", ()) if user_id is None else ("user_id = ?", (user_id,))
        counts = {r["kind"]: r["n"] for r in db.execute(f"SELECT kind,COUNT(*) n FROM analyses WHERE {clause} GROUP BY kind", params)}
        quizzes = db.execute(f"SELECT COUNT(*) n, COALESCE(AVG(100.0*score/total),0) avg FROM quiz_results WHERE {clause}", params).fetchone()
        sims = db.execute(f"SELECT COUNT(*) n, COALESCE(AVG(score),0) avg FROM simulator_progress WHERE {clause}", params).fetchone()
        sim_attempts = db.execute("SELECT COUNT(*) n, SUM(completed_at IS NOT NULL) completed FROM simulator_attempts WHERE user_id IS ?", (user_id,)).fetchone()
        perms = db.execute(f"SELECT COUNT(*) n, COALESCE(AVG(risk),0) avg FROM permission_reviews WHERE {clause}", params).fetchone()
        history = [dict(r) for r in db.execute(f"SELECT id,kind,input,language,score,category,created_at FROM analyses WHERE {clause} ORDER BY id DESC LIMIT 12", params)]
        risk_rows = db.execute(f"SELECT category, COUNT(*) n FROM analyses WHERE {clause} GROUP BY category", params).fetchall()
        risk_breakdown = {"Low":0,"Medium":0,"High":0,"Critical":0}
        for row in risk_rows:
            if row["category"] in risk_breakdown: risk_breakdown[row["category"]] = row["n"]
        lesson_table = "learning_progress" if user_id is None else "user_learning_progress"
        lesson_clause, lesson_params = ("user_id IS NULL", ()) if user_id is None else ("user_id = ?", (user_id,))
        completed_lessons = [r["lesson"] for r in db.execute(f"SELECT lesson FROM {lesson_table} WHERE {lesson_clause} ORDER BY completed_at ASC", lesson_params)]
        completed_scenarios = {r["scenario"]:{"attempts":r["attempts"],"best_score":r["best_score"]} for r in db.execute(f"SELECT scenario, COUNT(*) attempts, MAX(score) best_score FROM simulator_progress WHERE {clause} GROUP BY scenario", params)}
        activities = [dict(r) for r in db.execute(f"""SELECT kind, detail, created_at FROM (
            SELECT id AS seq, kind, category || ' indicator (' || score || '/100)' detail, created_at FROM analyses WHERE {clause}
            UNION ALL SELECT id, 'quiz', 'Score ' || score || '/' || total, created_at FROM quiz_results WHERE {clause}
            UNION ALL SELECT id, 'simulator', scenario || ' · ' || score || '% safe choices', created_at FROM simulator_progress WHERE {clause}
            UNION ALL SELECT id, 'permissions', risk || '/100 awareness indicator', created_at FROM permission_reviews WHERE {clause}
            UNION ALL SELECT rowid, 'lesson', lesson || ' completed', completed_at FROM learning_progress WHERE {clause}
        ) ORDER BY created_at DESC, seq DESC LIMIT 12""", params * 5)]
        return {"screenshots":counts.get("screenshot",0),"messages":counts.get("message",0),"quizzes":quizzes["n"],"quiz_average":round(quizzes["avg"]),"scenarios":sims["n"],"scenarios_attempted":max(sim_attempts["n"],sims["n"]),"scenarios_completed":sims["n"],"simulator_average":round(sims["avg"]),"permission_reviews":perms["n"],"permission_average":round(perms["avg"]),"lessons_completed":len(completed_lessons),"lessons_total":6,"completed_lessons":completed_lessons,"completed_scenarios":completed_scenarios,"risk_breakdown":risk_breakdown,"activities":activities,"history":history}


def admin_analytics(start=None, end=None, category=None, risk=None, activity=None):
    """Return aggregated counts and anonymized submitted reports only."""
    from datetime import datetime, timedelta
    start = start or (datetime.utcnow()-timedelta(days=30)).strftime("%Y-%m-%d")
    end = end or datetime.utcnow().strftime("%Y-%m-%d")
    with connection() as db:
        filt="date(created_at) BETWEEN ? AND ?"; args=[start,end]
        if category: filt += " AND COALESCE(scam_category,'Unclassified')=?"; args.append(category)
        if risk: filt += " AND category=?"; args.append(risk)
        if activity in ("message","screenshot"): filt += " AND kind=?"; args.append(activity)
        analysis=db.execute(f"SELECT kind,category,COUNT(*) n FROM analyses WHERE {filt} GROUP BY kind,category",args).fetchall()
        base_args=(start,end)
        trend=db.execute(f"SELECT date(created_at) day,COUNT(*) reports FROM analyses WHERE {filt} GROUP BY date(created_at) ORDER BY day",args).fetchall()
        weekly=db.execute(f"SELECT strftime('%Y-W%W',created_at) week,COUNT(*) reports FROM analyses WHERE {filt} GROUP BY strftime('%Y-W%W',created_at) ORDER BY week",args).fetchall()
        monthly=db.execute(f"SELECT strftime('%Y-%m',created_at) month,COUNT(*) reports FROM analyses WHERE {filt} GROUP BY strftime('%Y-%m',created_at) ORDER BY month",args).fetchall()
        risks=db.execute(f"SELECT category,COUNT(*) n FROM analyses WHERE {filt} GROUP BY category",args).fetchall()
        cats=db.execute(f"SELECT COALESCE(scam_category,'Unclassified') category,COUNT(*) n FROM analyses WHERE {filt} GROUP BY COALESCE(scam_category,'Unclassified') ORDER BY n DESC",args).fetchall()
        signal_rows=db.execute(f"SELECT warning_signals FROM analyses WHERE {filt}",args).fetchall()
        signal_counts={}
        for row in signal_rows:
            try:
                for label in json.loads(row["warning_signals"] or "[]"):
                    if isinstance(label,str): signal_counts[label]=signal_counts.get(label,0)+1
            except (TypeError,ValueError): pass
        quiz=db.execute("SELECT COUNT(DISTINCT user_id) n,COALESCE(AVG(100.0*score/NULLIF(total,0)),0) avg FROM quiz_results WHERE date(created_at) BETWEEN ? AND ?",base_args).fetchone()
        sim=db.execute("SELECT COALESCE(AVG(score),0) avg FROM simulator_progress WHERE date(created_at) BETWEEN ? AND ?",base_args).fetchone()
        attempted=db.execute("SELECT COUNT(*) FROM simulator_attempts WHERE date(started_at) BETWEEN ? AND ?",base_args).fetchone()[0]
        completed=db.execute("SELECT COUNT(*) FROM simulator_attempts WHERE completed_at IS NOT NULL AND date(started_at) BETWEEN ? AND ?",base_args).fetchone()[0]
        scenario_performance=db.execute("SELECT scenario,COUNT(*) attempts,ROUND(AVG(score)) avg_safe_score FROM simulator_progress WHERE date(created_at) BETWEEN ? AND ? GROUP BY scenario ORDER BY attempts DESC",base_args).fetchall()
        users=db.execute("SELECT COUNT(*) FROM users WHERE email <> 'demo@cybershield.local'").fetchone()[0]
        active=db.execute("SELECT COUNT(DISTINCT user_id) FROM (SELECT user_id,created_at FROM analyses UNION ALL SELECT user_id,created_at FROM quiz_results UNION ALL SELECT user_id,started_at created_at FROM simulator_attempts UNION ALL SELECT user_id,created_at FROM permission_reviews UNION ALL SELECT user_id,completed_at created_at FROM user_learning_progress UNION ALL SELECT user_id,created_at FROM scam_reports UNION ALL SELECT user_id,created_at FROM chat_messages) WHERE user_id IS NOT NULL AND user_id IN (SELECT id FROM users WHERE email <> 'demo@cybershield.local') AND date(created_at) BETWEEN ? AND ?",base_args).fetchone()[0]
        reports=db.execute("SELECT category,channel,description,incident_date,created_at FROM scam_reports WHERE date(created_at) BETWEEN ? AND ? ORDER BY id DESC LIMIT 50",base_args).fetchall()
        report_categories=db.execute("SELECT category,COUNT(*) n FROM scam_reports WHERE date(created_at) BETWEEN ? AND ? GROUP BY category ORDER BY n DESC",base_args).fetchall()
        report_trend=db.execute("SELECT date(created_at) day,COUNT(*) reports FROM scam_reports WHERE date(created_at) BETWEEN ? AND ? GROUP BY date(created_at) ORDER BY day",base_args).fetchall()
        misunderstood=db.execute("SELECT topic,COUNT(*) misses FROM quiz_answer_results WHERE correct=0 AND date(created_at) BETWEEN ? AND ? GROUP BY topic ORDER BY misses DESC LIMIT 10",base_args).fetchall()
        report_count=db.execute("SELECT COUNT(*) FROM scam_reports WHERE date(created_at) BETWEEN ? AND ?",base_args).fetchone()[0]
        kpis={"registered_users":users,"active_users":active,"scam_reports":report_count,"messages_analyzed":sum(r["n"] for r in analysis if r["kind"]=="message"),"screenshots_analyzed":sum(r["n"] for r in analysis if r["kind"]=="screenshot"),"simulations_attempted":attempted,"simulations_completed":completed,"average_safe_decision":round(sim["avg"]),"quiz_participants":quiz["n"],"average_quiz_score":round(quiz["avg"]),"permission_audits":db.execute("SELECT COUNT(*) FROM permission_reviews WHERE date(created_at) BETWEEN ? AND ?",base_args).fetchone()[0],"learning_modules_accessed":db.execute("SELECT COUNT(*) FROM user_learning_progress WHERE date(completed_at) BETWEEN ? AND ?",base_args).fetchone()[0],"top_detected_category":cats[0]["category"] if cats else None}
        return {"period":{"start":start,"end":end},"kpis":kpis,"categories":[dict(r) for r in cats],"reported_categories":[dict(r) for r in report_categories],"report_trends":[dict(r) for r in report_trend],"scenario_performance":[dict(r) for r in scenario_performance],"misunderstood_concepts":[dict(r) for r in misunderstood],"warning_signs":[{"name":k,"count":v} for k,v in sorted(signal_counts.items(),key=lambda item:item[1],reverse=True)[:10]],"risk_distribution":[dict(r) for r in risks],"trends":[dict(r) for r in trend],"weekly_trends":[dict(r) for r in weekly],"monthly_trends":[dict(r) for r in monthly],"reports":[dict(r) for r in reports],"recent_activity":[dict(r) for r in db.execute("SELECT kind,scam_category,category,score,created_at FROM analyses WHERE date(created_at) BETWEEN ? AND ? ORDER BY id DESC LIMIT 25",base_args)],"empty":not (analysis or attempted or quiz["n"] or report_count)}
