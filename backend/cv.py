"""CV Studio module: template-and-rules curriculum vitae, personalised per job."""
import html
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from auth import user
from live_jobs import get_job_by_id
from skills import group_skills
from user_profile import Profile, all_user_skills, load_profile

router = APIRouter(prefix="/api", tags=["cv"])


def build_cv(p: Profile, job=None):
    esc = html.escape
    skills = all_user_skills(p)
    wanted = set(job["skills"]) if job else set()
    groups = group_skills(sorted(skills, key=lambda s: (s not in wanted, s)))
    if job:
        order = sorted(groups, key=lambda c: -sum(1 for s in groups[c] if s in wanted))
        groups = {c: sorted(groups[c], key=lambda s: (s not in wanted, s)) for c in order}
    typed = [s.strip().lower() for s in p.skills if s.strip()]
    lead = [s for s in typed if s in skills] + [s for s in skills if s not in typed]
    top = ", ".join(lead[:4]) if lead else "the skills listed below"
    summary = f"{p.degree or 'Graduate'} {('from ' + p.institute) if p.institute else ''} with skills in {top}."
    if job:
        summary += f" Applying for the {job['title']} role at {job['company']}."
    elif p.target:
        summary += f" Looking for {p.target} roles."
    h = [f"<div class='cv'><h1>{esc(p.full_name)}</h1>",
         f"<p class='contact'>{esc(' | '.join(x for x in [p.email, p.phone, p.city] if x))}</p>",
         f"<h2>Summary</h2><p>{esc(' '.join(summary.split()))}</p>"]
    if p.degree or p.institute:
        h.append(f"<h2>Education</h2><p><b>{esc(p.degree)}</b>, {esc(p.institute)} {esc(p.grad_year)}</p>")
    if groups:
        h.append("<h2>Skills</h2>" + "".join(f"<p><b>{esc(c)}:</b> {esc(', '.join(v))}</p>" for c, v in groups.items()))
    for title, items in (("Projects", p.projects), ("Experience", p.experience), ("Certifications", p.certifications)):
        items = [i for i in items if i.strip()]
        if items:
            h.append(f"<h2>{title}</h2><ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>")
    h.append("</div>")
    return "".join(h)


def cv_text(html_str):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_str)).strip()


@router.get("/cv")
def cv(job_id: Optional[int] = None, u=Depends(user)):
    p = load_profile(u["id"])
    if not p.full_name:
        raise HTTPException(400, "Fill in your details first")
    job = get_job_by_id(job_id) if job_id else None
    return {"html": build_cv(p, job)}


@router.get("/cv/check")
def cv_check(u=Depends(user)):
    """CV Checker: quick rule-based completeness score, used by the CV Checker screen."""
    p = load_profile(u["id"])
    checks = [
        ("Full name", bool(p.full_name.strip())),
        ("Contact details", bool(p.email and p.phone)),
        ("Education", bool(p.degree and p.institute)),
        ("At least 4 skills", len(all_user_skills(p)) >= 4),
        ("At least 1 project", len([x for x in p.projects if x.strip()]) >= 1),
        ("Target role set", bool(p.target.strip())),
    ]
    passed = sum(1 for _, ok in checks if ok)
    return {"score": round(100 * passed / len(checks)), "checks": [{"label": l, "ok": ok} for l, ok in checks]}
