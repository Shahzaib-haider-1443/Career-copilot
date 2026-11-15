"""Interview Practice module: mock interview with rule-based scoring."""
import json
import re
import time
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import user
from config import JOB_BY_ID, PASS_MARK, QUESTIONS
from db import db

router = APIRouter(prefix="/api", tags=["interview"])

FILLERS = re.compile(r"\b(um+|uh+|like|you know|basically|actually)\b")


def score_answer(answer, keywords):
    text = answer.lower()
    words = len(re.findall(r"\w+", text))
    hit = [k for k in keywords if k in text]
    need = max(1, round(len(keywords) * 0.6))          # full marks once 60% of the key ideas are covered
    coverage = 60 * min(1, len(hit) / need)
    length = 25 * min(1, words / 20) if words <= 150 else 15
    fillers = len(FILLERS.findall(text))
    clarity = max(0, 15 - 3 * fillers)
    missed = [k for k in keywords if k not in text][:3]
    tip = "Good answer." if coverage >= 40 and words >= 20 else (
        ("Write a longer answer (about 20 to 120 words). " if words < 20 else "") +
        (f"Try to mention: {', '.join(missed)}." if missed else ""))
    return {"score": round(coverage + length + clarity), "words": words, "fillers": fillers, "tip": tip.strip()}


class NewInterview(BaseModel):
    application_id: int


@router.post("/interviews")
def new_interview(n: NewInterview, u=Depends(user)):
    con = db()
    r = con.execute("SELECT * FROM applications WHERE id=? AND user_id=?", (n.application_id, u["id"])).fetchone()
    if not r:
        raise HTTPException(404, "Application not found")
    if r["status"] != "interview":
        raise HTTPException(400, "A mock interview starts when the status is 'interview'")
    job = JOB_BY_ID[r["job_id"]]
    qs = QUESTIONS["general"][:2]
    for s in job["skills"]:
        qs += QUESTIONS.get(s, [])[:1]
    qs = qs[:5]
    cur = con.execute("INSERT INTO interviews(user_id,application_id,questions,created) VALUES(?,?,?,?)",
                      (u["id"], n.application_id, json.dumps(qs), time.time()))
    return {"interview_id": cur.lastrowid, "questions": [q["q"] for q in qs], "job": job["title"], "pass_mark": PASS_MARK}


class Submit(BaseModel):
    answers: List[str]


@router.post("/interviews/{iid}/submit")
def submit(iid: int, s: Submit, u=Depends(user)):
    con = db()
    r = con.execute("SELECT * FROM interviews WHERE id=? AND user_id=?", (iid, u["id"])).fetchone()
    if not r:
        raise HTTPException(404, "Interview not found")
    qs = json.loads(r["questions"])
    per = []
    for q, ans in zip(qs, s.answers + [""] * len(qs)):
        d = score_answer(ans, q["k"])
        d["question"] = q["q"]
        per.append(d)
    overall = round(sum(p["score"] for p in per) / len(per))
    prev = [x["score"] for x in con.execute(
        "SELECT score FROM interviews WHERE application_id=? AND score IS NOT NULL AND id<>?",
        (r["application_id"], iid))]
    best_before = max(prev) if prev else None
    con.execute("UPDATE interviews SET result=?, score=? WHERE id=?", (json.dumps(per), overall, iid))
    passed = overall >= PASS_MARK
    msg = ("You reached the pass mark." if passed else
           f"Score is below {PASS_MARK}. Practise the tips and take another mock interview.")
    return {"overall": overall, "passed": passed, "pass_mark": PASS_MARK, "best_before": best_before,
            "improved": best_before is not None and overall > best_before, "message": msg, "per_question": per}


@router.get("/interviews")
def interviews(u=Depends(user)):
    rows = db().execute(
        "SELECT id,application_id,score,created FROM interviews WHERE user_id=? AND score IS NOT NULL ORDER BY id",
        (u["id"],)).fetchall()
    return [dict(r) for r in rows]
