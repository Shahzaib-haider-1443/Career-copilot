"""Profile module: your details, stored skills."""
import json
from typing import List

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from auth import user
from db import db
from skills import extract_skills, group_skills

router = APIRouter(prefix="/api", tags=["profile"])


class Profile(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    city: str = ""
    target: str = ""                      # the role the user wants, e.g. "python backend"
    degree: str = ""
    institute: str = ""
    grad_year: str = ""
    skills: List[str] = []
    projects: List[str] = []              # one project per line: "Name: what it does"
    experience: List[str] = []
    certifications: List[str] = []


def load_profile(uid):
    row = db().execute("SELECT data FROM profiles WHERE user_id=?", (uid,)).fetchone()
    return Profile(**json.loads(row["data"])) if row else Profile()


def all_user_skills(p: Profile):
    """Skills the user typed, plus skills found in projects/experience/certification text."""
    found = {s.strip().lower() for s in p.skills if s.strip()}
    found |= set(extract_skills(" ".join(p.projects + p.experience + p.certifications)))
    return sorted(found)


@router.get("/profile")
def get_profile(u=Depends(user)):
    p = load_profile(u["id"])
    if not p.full_name:
        p.full_name, p.email = u["name"], u["email"]
    return p


@router.put("/profile")
def put_profile(p: Profile, u=Depends(user)):
    con = db()
    con.execute("INSERT OR REPLACE INTO profiles VALUES(?,?)", (u["id"], p.model_dump_json()))
    sk = all_user_skills(p)
    return {"saved": True, "skills": sk, "groups": group_skills(sk)}
