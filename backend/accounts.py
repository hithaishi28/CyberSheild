"""Account storage helpers; separate from the existing anonymous activity data."""
import re
import sqlite3
import os

from werkzeug.security import check_password_hash, generate_password_hash

from .database import connection

def _admin_email(email):
    return email.strip().lower() in {e.strip().lower() for e in os.environ.get("CYBERSHIELD_ADMIN_EMAILS","").split(",") if e.strip()}


def init_accounts():
    with connection() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER NOT NULL,
            language TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "google_sub" not in columns: db.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
        if "role" not in columns: db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub ON users(google_sub) WHERE google_sub IS NOT NULL")
        db.execute("""CREATE TABLE IF NOT EXISTS user_activity (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL, payload TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS user_activity_owner ON user_activity(user_id, id)")
        db.execute("""CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('user','assistant')), content TEXT NOT NULL,
            language TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        existing = db.execute("SELECT id FROM users WHERE email = ?", ("demo@cybershield.local",)).fetchone()
        if not existing:
            db.execute("INSERT INTO users(name,age,language,email,password_hash) VALUES(?,?,?,?,?)", ("CyberShield Demo", 21, "en", "demo@cybershield.local", generate_password_hash("CyberShieldDemo2026!")))
        admin_emails = [e.strip().lower() for e in os.environ.get("CYBERSHIELD_ADMIN_EMAILS", "").split(",") if e.strip()]
        db.execute("UPDATE users SET role='user'")
        for email in admin_emails:
            db.execute("UPDATE users SET role='admin' WHERE email=?", (email,))


def save_activity(user_id, kind, payload):
    """Store one JSON-serializable event under its authenticated owner."""
    import json
    encoded = json.dumps(payload, ensure_ascii=False)
    if not isinstance(kind, str) or not kind or len(kind) > 64 or len(encoded) > 100_000:
        raise ValueError("Invalid activity.")
    with connection() as db:
        return db.execute(
            "INSERT INTO user_activity(user_id, kind, payload) VALUES (?, ?, ?)",
            (user_id, kind, encoded),
        ).lastrowid


def list_activity(user_id):
    import json
    with connection() as db:
        rows = db.execute(
            "SELECT id, kind, payload, created_at FROM user_activity WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [dict(row, payload=json.loads(row["payload"])) for row in rows]


def clear_activity(user_id):
    with connection() as db:
        db.execute("DELETE FROM user_activity WHERE user_id = ?", (user_id,))

def chat_history(user_id):
    with connection() as db:
        rows = db.execute("SELECT role,content,language FROM chat_messages WHERE user_id=? ORDER BY id DESC LIMIT 12", (user_id,)).fetchall()
    return [dict(row) for row in reversed(rows)]

def save_chat_message(user_id, role, content, language=None):
    with connection() as db:
        db.execute("INSERT INTO chat_messages(user_id,role,content,language) VALUES(?,?,?,?)", (user_id, role, content[:10000], language))

def clear_chat_history(user_id):
    with connection() as db:
        db.execute("DELETE FROM chat_messages WHERE user_id=?", (user_id,))


def register(name, age, language, email, password):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValueError("Enter a name between 1 and 100 characters.")
    if type(age) is not int or not 13 <= age <= 120:
        raise ValueError("Enter an age between 13 and 120.")
    if not isinstance(language, str) or language not in ("en", "hi", "kn"):
        raise ValueError("Choose a supported language.")
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip()):
        raise ValueError("Enter a valid email address.")
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise ValueError("Choose a password between 12 and 256 characters.")
    try:
        with connection() as db:
            cursor = db.execute(
                "INSERT INTO users(name, age, language, email, password_hash, role) VALUES (?, ?, ?, ?, ?, ?)",
                (name.strip(), age, language, email.strip().lower(), generate_password_hash(password), "admin" if _admin_email(email) else "user"),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with that email already exists.") from exc


def authenticate(email, password):
    if not isinstance(email, str) or not isinstance(password, str) or len(password) > 256:
        return None
    with connection() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    if user and check_password_hash(user["password_hash"], password):
        return {key: user[key] for key in ("id", "name", "age", "language", "email", "role")}
    return None

def google_account(subject, email, name):
    with connection() as db:
        row = db.execute("SELECT id,name,age,language,email,role FROM users WHERE google_sub=? OR email=?", (subject, email.lower())).fetchone()
        if row:
            db.execute("UPDATE users SET google_sub=?,role=? WHERE id=?", (subject,"admin" if _admin_email(email) else "user",row["id"]))
            return dict(row)
        role="admin" if _admin_email(email) else "user"
        cursor = db.execute("INSERT INTO users(name,age,language,email,password_hash,google_sub,role) VALUES(?,?,?,?,?,?,?)", (name[:100] or "Google user", 18, "en", email.lower(), generate_password_hash(os.urandom(32).hex()), subject, role))
        return {"id":cursor.lastrowid,"name":name[:100] or "Google user","age":18,"language":"en","email":email.lower(),"role":role}
