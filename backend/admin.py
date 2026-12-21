"""Admin Control Panel module: platform-wide stats, live AI/API settings, program
rules (pass mark, fee amount), fee and user management — for the first registered
account (the only account with is_admin set)."""
import time

import llm
import settings
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional

import live_jobs
from auth import admin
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
    jobs, jobs_meta = live_jobs.get_jobs()
    return {
        "users": users,
        "jobs_in_catalog": len(jobs),
        "jobs_source": jobs_meta["source"],          # "live" | "cached" | "dummy"
        "jobs_last_fetch_at": jobs_meta.get("last_fetch_at"),
        "jobs_last_error": jobs_meta.get("last_error"),
        "jobs_sources_detail": jobs_meta.get("sources_detail") or {},
        "applications": apps,
        "applications_by_status": by_status,
        "mock_interviews_taken": interviews,
        "average_interview_score": round(avg_score) if avg_score else None,
        "fees_due": fees_due,
    }


@router.post("/jobs/refresh")
def refresh_jobs(_=Depends(admin)):
    """Manually force a live job-fetch right now, instead of waiting for the cache to go stale."""
    result = live_jobs.refresh(force=True)
    jobs, jobs_meta = live_jobs.get_jobs()
    return {**result, "jobs_in_catalog": len(jobs), "jobs_source": jobs_meta["source"],
            "jobs_last_error": jobs_meta.get("last_error")}


@router.get("/users")
def users(_=Depends(admin)):
    rows = db().execute("SELECT id,name,email,is_admin FROM users ORDER BY id").fetchall()
    out = []
    for r in rows:
        apps = db().execute("SELECT COUNT(*) c FROM applications WHERE user_id=?", (r["id"],)).fetchone()["c"]
        out.append({"id": r["id"], "name": r["name"], "email": r["email"],
                    "is_admin": bool(r["is_admin"]), "applications": apps})
    return out


class RoleIn(BaseModel):
    is_admin: bool


@router.patch("/users/{uid}")
def set_role(uid: int, r: RoleIn, u=Depends(admin)):
    """Promote a user to admin, or demote an admin back to a student account."""
    if uid == u["id"] and not r.is_admin:
        raise HTTPException(400, "You cannot remove your own admin access")
    con = db()
    if not con.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
        raise HTTPException(404, "User not found")
    con.execute("UPDATE users SET is_admin=? WHERE id=?", (1 if r.is_admin else 0, uid))
    return {"id": uid, "is_admin": r.is_admin}


@router.delete("/users/{uid}")
def delete_user(uid: int, u=Depends(admin)):
    """Remove a user account and everything tied to it."""
    if uid == u["id"]:
        raise HTTPException(400, "You cannot delete your own account")
    con = db()
    if not con.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
        raise HTTPException(404, "User not found")
    app_ids = [r["id"] for r in con.execute("SELECT id FROM applications WHERE user_id=?", (uid,))]
    for app_id in app_ids:
        con.execute("DELETE FROM status_history WHERE application_id=?", (app_id,))
        con.execute("DELETE FROM fees WHERE application_id=?", (app_id,))
    con.execute("DELETE FROM interviews WHERE user_id=?", (uid,))
    con.execute("DELETE FROM applications WHERE user_id=?", (uid,))
    con.execute("DELETE FROM profiles WHERE user_id=?", (uid,))
    con.execute("DELETE FROM tokens WHERE user_id=?", (uid,))
    con.execute("DELETE FROM users WHERE id=?", (uid,))
    return {"deleted": uid}


@router.get("/fees")
def all_fees(_=Depends(admin)):
    """Every fee record platform-wide, with who it belongs to and which job it's for.
    A fee record is keyed by its application_id (one fee per application, created
    once that application is marked hired)."""
    rows = db().execute("""
        SELECT f.application_id, f.amount, f.status, f.created, a.job_id, u.name AS user_name, u.email AS user_email
        FROM fees f
        JOIN applications a ON a.id = f.application_id
        JOIN users u ON u.id = a.user_id
        ORDER BY f.application_id DESC
    """).fetchall()
    out = []
    for r in rows:
        job = live_jobs.get_job_by_id(r["job_id"])
        out.append({"id": r["application_id"], "amount": r["amount"], "status": r["status"], "created": r["created"],
                    "user_name": r["user_name"], "user_email": r["user_email"],
                    "job_title": job["title"] if job else "(listing no longer available)"})
    return out


@router.post("/fees/{application_id}/mark-paid")
def mark_fee_paid(application_id: int, _=Depends(admin)):
    con = db()
    if not con.execute("SELECT 1 FROM fees WHERE application_id=?", (application_id,)).fetchone():
        raise HTTPException(404, "Fee record not found")
    con.execute("UPDATE fees SET status='paid' WHERE application_id=?", (application_id,))
    return {"id": application_id, "status": "paid"}


class SettingsIn(BaseModel):
    ai_mode: Optional[str] = None       # auto | rules | ollama
    ai_model: Optional[str] = None      # e.g. qwen3.5:4b, gemma4:12b
    ollama_host: Optional[str] = None   # e.g. http://localhost:11434
    pass_mark: Optional[str] = None     # interview score (0-100) needed to pass
    fee_amount: Optional[str] = None    # amount charged once a user is marked hired


@router.get("/settings")
def get_settings(_=Depends(admin)):
    return {**settings.get_all(), "ollama_reachable": llm.available()}


@router.put("/settings")
def put_settings(s: SettingsIn, _=Depends(admin)):
    if s.ai_mode and s.ai_mode not in ("auto", "rules", "ollama"):
        raise HTTPException(400, "ai_mode must be auto, rules, or ollama")
    if s.pass_mark:
        try:
            pm = int(s.pass_mark)
        except ValueError:
            raise HTTPException(400, "pass_mark must be a whole number")
        if not 0 <= pm <= 100:
            raise HTTPException(400, "pass_mark must be between 0 and 100")
    if s.fee_amount:
        try:
            float(s.fee_amount)
        except ValueError:
            raise HTTPException(400, "fee_amount must be a number")
    updated = settings.set_many(s.model_dump())
    return {**updated, "ollama_reachable": llm.available()}
