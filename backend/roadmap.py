"""Roadmap module: market-driven skill gap, built from current job postings."""
import re

from fastapi import APIRouter, Depends

from auth import user
from config import QUESTIONS
from live_jobs import get_jobs
from skills import CATEGORY
from user_profile import all_user_skills, load_profile

router = APIRouter(prefix="/api", tags=["roadmap"])


@router.get("/roadmap")
def roadmap(u=Depends(user)):
    p = load_profile(u["id"])
    mine = set(all_user_skills(p))
    jobs, meta = get_jobs()
    words = [w for w in re.findall(r"[a-z]+", p.target.lower()) if len(w) > 2]
    pool = [j for j in jobs if any(w in j["title"].lower() for w in words)] or jobs
    count = {}
    for j in pool:
        for s in j["skills"]:
            if s not in mine:
                count[s] = count.get(s, 0) + 1
    items = []
    for s, n in sorted(count.items(), key=lambda x: -x[1])[:8]:
        items.append({"skill": s, "category": CATEGORY.get(s, "Other"), "asked_in_jobs": n, "of_jobs": len(pool),
                      "steps": [f"Learn the basics of {s}", f"Build one small project that uses {s}",
                                "Practise the interview questions below"],
                      "questions": [x["q"] for x in QUESTIONS.get(s, [])]})
    return {"based_on_jobs": len(pool), "items": items, "jobs_source": meta["source"]}
