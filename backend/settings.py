"""Live, user-editable settings (AI mode, model, Ollama host). Stored in SQLite so a
change made from the Admin Control Panel takes effect immediately, with no restart and
no editing of code or environment variables."""
import os

from db import db

DEFAULTS = {
    "ai_mode": os.environ.get("CC_AI", "auto"),          # auto | rules | ollama
    "ai_model": os.environ.get("CC_MODEL", "qwen3.5:4b"),
    "ollama_host": os.environ.get("CC_OLLAMA_HOST", "http://localhost:11434"),
    "pass_mark": os.environ.get("CC_PASS_MARK", "70"),   # interview score needed to pass
    "fee_amount": os.environ.get("CC_FEE_AMOUNT", ""),   # blank = no fixed fee amount yet
}


def init_settings():
    con = db()
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    for k, v in DEFAULTS.items():
        con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))


def get(key):
    row = db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else DEFAULTS.get(key)


def get_all():
    return {k: get(k) for k in DEFAULTS}


def set_many(values):
    con = db()
    for k, v in values.items():
        if k in DEFAULTS and v is not None and str(v).strip():
            con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k, str(v).strip()))
    return get_all()
