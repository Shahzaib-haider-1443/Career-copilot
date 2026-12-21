"""Applications Tracker module: apply flow, status dashboard, fee record."""
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import settings
from auth import user
from config import OUTBOX, STATUSES
from cv import build_cv, cv_text
from db import db
from live_jobs import get_job_by_id
from user_profile import load_profile

router = APIRouter(prefix="/api", tags=["applications"])


class Apply(BaseModel):
    job_id: int


def add_history(con, app_id, status):
    con.execute("INSERT INTO status_history(application_id,status,at) VALUES(?,?,?)", (app_id, status, time.time()))


@router.post("/apply")
def apply(a: Apply, u=Depends(user)):
    job = get_job_by_id(a.job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    p = load_profile(u["id"])
    if not p.full_name:
        raise HTTPException(400, "Fill in your details first")
    con = db()
    if con.execute("SELECT 1 FROM applications WHERE user_id=? AND job_id=?", (u["id"], a.job_id)).fetchone():
        raise HTTPException(400, "You already applied to this job")
    method = "email" if job["email"] else "link"
    cur = con.execute("INSERT INTO applications(user_id,job_id,method,status,created) VALUES(?,?,?,?,?)",
                      (u["id"], a.job_id, method, "applied", time.time()))
    add_history(con, cur.lastrowid, "applied")
    result = {"application_id": cur.lastrowid, "method": method}
    if method == "email":  # test mailbox: the email is written to a file instead of being sent
        OUTBOX.mkdir(exist_ok=True)
        body = (f"To: {job['email']}\nSubject: Application for {job['title']}\n\n"
                f"Dear Hiring Team at {job['company']},\n\nPlease find my application for the {job['title']} role below.\n\n"
                f"{cv_text(build_cv(p, job))}\n\nRegards,\n{p.full_name}\n")
        (OUTBOX / f"application_{cur.lastrowid}.txt").write_text(body)
        result["note"] = f"Email saved in the test mailbox for {job['email']}"
    else:
        result["apply_link"] = job["apply_link"]
        result["note"] = "No email address in this job. Use the apply link."
    return result


@router.get("/applications")
def applications(u=Depends(user)):
    con = db()
    rows = con.execute("SELECT * FROM applications WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    out = []
    for r in rows:
        j = get_job_by_id(r["job_id"]) or {"title": "(listing no longer available)", "company": "", "apply_link": ""}
        hist = [dict(h) for h in con.execute(
            "SELECT status,at FROM status_history WHERE application_id=? ORDER BY id", (r["id"],))]
        out.append({"id": r["id"], "job_id": r["job_id"], "title": j["title"], "company": j["company"],
                    "method": r["method"], "apply_link": j["apply_link"], "status": r["status"], "history": hist})
    counts = {s: sum(1 for o in out if o["status"] == s) for s in STATUSES}
    return {"counts": counts, "items": out}


class StatusIn(BaseModel):
    status: str


@router.patch("/applications/{app_id}")
def set_status(app_id: int, s: StatusIn, u=Depends(user)):
    if s.status not in STATUSES:
        raise HTTPException(400, f"Status must be one of {STATUSES}")
    con = db()
    r = con.execute("SELECT * FROM applications WHERE id=? AND user_id=?", (app_id, u["id"])).fetchone()
    if not r:
        raise HTTPException(404, "Application not found")
    con.execute("UPDATE applications SET status=? WHERE id=?", (s.status, app_id))
    add_history(con, app_id, s.status)
    fee = None
    if s.status == "hired":  # the fee record exists only after the user is hired
        fee_amount = settings.get("fee_amount")
        fee_amount = float(fee_amount) if fee_amount else None
        con.execute("INSERT OR IGNORE INTO fees(application_id,amount,status,created) VALUES(?,?,?,?)",
                    (app_id, fee_amount, "due", time.time()))
        fee = "Fee record created (due now that you are hired)"
    return {"status": s.status, "fee": fee}


@router.get("/fees")
def fees(u=Depends(user)):
    rows = db().execute(
        "SELECT f.* FROM fees f JOIN applications a ON a.id=f.application_id WHERE a.user_id=?",
        (u["id"],)).fetchall()
    return [dict(r) for r in rows]
