"""SQLite connection and schema, shared by every module. Free stack: no paid database."""
import sqlite3

from config import DB_PATH


def db():
    con = sqlite3.connect(DB_PATH, isolation_level=None)   # autocommit
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, pw_hash TEXT, pw_salt TEXT,
        is_admin INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS tokens(
        token TEXT PRIMARY KEY, user_id INTEGER
    );
    CREATE TABLE IF NOT EXISTS profiles(
        user_id INTEGER PRIMARY KEY, data TEXT
    );
    CREATE TABLE IF NOT EXISTS applications(
        id INTEGER PRIMARY KEY, user_id INTEGER, job_id INTEGER,
        method TEXT, status TEXT, created REAL
    );
    CREATE TABLE IF NOT EXISTS status_history(
        id INTEGER PRIMARY KEY, application_id INTEGER, status TEXT, at REAL
    );
    CREATE TABLE IF NOT EXISTS interviews(
        id INTEGER PRIMARY KEY, user_id INTEGER, application_id INTEGER,
        questions TEXT, result TEXT, score INTEGER, created REAL
    );
    CREATE TABLE IF NOT EXISTS skill_cache(
        hash TEXT PRIMARY KEY, skills TEXT
    );
    CREATE TABLE IF NOT EXISTS fees(
        application_id INTEGER PRIMARY KEY, amount REAL, status TEXT, created REAL
    );
    CREATE TABLE IF NOT EXISTS jobs_cache(
        id INTEGER PRIMARY KEY, source_id TEXT UNIQUE, title TEXT, company TEXT, location TEXT,
        description TEXT, skills TEXT, apply_link TEXT, posted TEXT, last_seen REAL, source_name TEXT
    );
    CREATE TABLE IF NOT EXISTS jobs_fetch_meta(
        id INTEGER PRIMARY KEY CHECK(id=1), last_fetch_at REAL, last_fetch_ok INTEGER,
        last_error TEXT, source TEXT, sources_detail TEXT
    );
    """)
    con.close()
