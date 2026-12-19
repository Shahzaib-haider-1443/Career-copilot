"""Jobs Listing module: live postings (see live_jobs.py) matched against the user's skills."""
from fastapi import APIRouter, Depends

from auth import user
from live_jobs import get_jobs
from user_profile import all_user_skills, load_profile

router = APIRouter(prefix="/api", tags=["jobs"])


def match(job, mine):
    need = set(job["skills"])
    have = need & set(mine)
    pct = round(100 * len(have) / len(need)) if need else 0
    return {"match": pct, "have": sorted(have), "missing": sorted(need - set(mine))}


@router.get("/jobs")
def jobs(u=Depends(user)):
    raw_jobs, meta = get_jobs()
    mine = all_user_skills(load_profile(u["id"]))
    out = [dict(j, **match(j, mine)) for j in raw_jobs]
    out.sort(key=lambda j: -j["match"])
    return {**meta, "items": out}
