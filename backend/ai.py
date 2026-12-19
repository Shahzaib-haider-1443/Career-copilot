"""Shared AI endpoints: which skills exist, whether the local model is on, and skill extraction."""
import hashlib

from fastapi import APIRouter, Depends
from pydantic import BaseModel

import llm
import settings
from agents import extract_skills_ai
from auth import user
from db import db
from skills import SKILL_CATALOG

router = APIRouter(prefix="/api", tags=["ai"])


@router.get("/skills")
def skills():
    """The skill catalog grouped by category, for suggestion UIs (e.g. the Profile page)."""
    return SKILL_CATALOG


@router.get("/ai/status")
def ai_status():
    return {"ollama": llm.available(), **settings.get_all()}


class TextIn(BaseModel):
    text: str


@router.post("/ai/extract-skills")
def extract(t: TextIn, u=Depends(user)):
    h = hashlib.sha256(t.text.encode()).hexdigest()
    con = db()
    cached = con.execute("SELECT skills FROM skill_cache WHERE hash=?", (h,)).fetchone()
    if cached:
        return {"skills": cached["skills"].split(","), "cached": True}
    found, source = extract_skills_ai(t.text)
    con.execute("INSERT OR REPLACE INTO skill_cache(hash,skills) VALUES(?,?)", (h, ",".join(found)))
    return {"skills": found, "source": source, "cached": False}
