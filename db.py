import os
import re
import sqlite3
from datetime import datetime, timezone

# On Render's free plan this file is erased when the service redeploys
DB_PATH = os.getenv("DATABASE_PATH", "jobshield.db")


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            risk TEXT NOT NULL,
            ml TEXT,
            flags TEXT,
            company TEXT,
            excerpt TEXT)""")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def create_user(username, password_hash):
    # Returns the new user id, or None if the username is taken
    try:
        with connect() as conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, password_hash, now()))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_user(username):
    with connect() as conn:
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def add_scan(user_id, result, company, post):
    flags = ", ".join(f["name"] for f in result["findings"]) or "None"
    excerpt = " ".join(post.split())[:300]
    # Hide email names and phone numbers before saving
    excerpt = re.sub(r"[\w.+-]+@", "[name]@", excerpt)
    excerpt = re.sub(r"(?<!\w)\+?\d(?:[\s-]?\d){9,}", "[number]", excerpt)
    with connect() as conn:
        conn.execute(
            "INSERT INTO scans (user_id, created_at, risk, ml, flags, company, excerpt) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, now(), result["risk"], str(result["ml"]), flags,
             company["status"] if company else "", excerpt))


def list_scans(user_id):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM scans WHERE user_id = ? ORDER BY id DESC LIMIT 100",
            (user_id,)).fetchall()


def delete_scan(user_id, scan_id):
    # The user_id check makes sure nobody can delete another person's scan
    with connect() as conn:
        conn.execute("DELETE FROM scans WHERE id = ? AND user_id = ?", (scan_id, user_id))