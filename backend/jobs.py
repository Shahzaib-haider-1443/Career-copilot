"""Jobs Listing module: match scoring against the user's skills."""
from fastapi import APIRouter, Depends

from auth import user
from config import JOBS
from user_profile import all_user_skills, load_profile

router = APIRouter(prefix="/api", tags=["jobs"])


def match(job, mine):
    need = set(job["skills"])
    have = need & set(mine)
    return {"match": round(100 * len(have) / len(need)), "have": sorted(have), "missing": sorted(need - set(mine))}


@router.get("/jobs")
def jobs(u=Depends(user)):
    mine = all_user_skills(load_profile(u["id"]))
    out = [dict(j, **match(j, mine)) for j in JOBS]
    return sorted(out, key=lambda j: -j["match"])
