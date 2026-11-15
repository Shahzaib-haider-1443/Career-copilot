"""Admin Control Panel module: platform-wide stats and live AI/API settings, for the
first registered account."""
import llm
import settings
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional

from auth import admin
from config import JOBS
from db import db

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
def stats(_=Depends(admin)):
    con = db()
    users = con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    apps = con.execute("SELECT COUNT(*) c FROM applications").fetchone()["c"]
    by_status = {r["status"]: r["c"] for r in con.execute(
        "SELECT status, COUNT(*) c FROM applications GROUP BY status")}
    interviews = con.execute("SELECT COUNT(*) c FROM interviews WHERE score IS NOT NULL").fetchone()["c"]
    avg_score = con.execute("SELECT AVG(score) a FROM interviews WHERE score IS NOT NULL").fetchone()["a"]
    fees_due = con.execute("SELECT COUNT(*) c FROM fees WHERE status='due'").fetchone()["c"]
    return {
        "users": users,
        "jobs_in_catalog": len(JOBS),
        "applications": apps,
        "applications_by_status": by_status,
        "mock_interviews_taken": interviews,
        "average_interview_score": round(avg_score) if avg_score else None,
        "fees_due": fees_due,
    }


@router.get("/users")
def users(_=Depends(admin)):
    rows = db().execute("SELECT id,name,email,is_admin FROM users ORDER BY id").fetchall()
    out = []
    for r in rows:
        apps = db().execute("SELECT COUNT(*) c FROM applications WHERE user_id=?", (r["id"],)).fetchone()["c"]
        out.append({"id": r["id"], "name": r["name"], "email": r["email"],
                    "is_admin": bool(r["is_admin"]), "applications": apps})
    return out


class SettingsIn(BaseModel):
    ai_mode: Optional[str] = None       # auto | rules | ollama
    ai_model: Optional[str] = None      # e.g. qwen3.5:4b, gemma4:12b
    ollama_host: Optional[str] = None   # e.g. http://localhost:11434


@router.get("/settings")
def get_settings(_=Depends(admin)):
    return {**settings.get_all(), "ollama_reachable": llm.available()}


@router.put("/settings")
def put_settings(s: SettingsIn, _=Depends(admin)):
    if s.ai_mode and s.ai_mode not in ("auto", "rules", "ollama"):
        from fastapi import HTTPException
        raise HTTPException(400, "ai_mode must be auto, rules, or ollama")
    updated = settings.set_many(s.model_dump())
    return {**updated, "ollama_reachable": llm.available()}
