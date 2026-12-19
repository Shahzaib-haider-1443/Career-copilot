"""Jobs Listing data, fetched live from several free, public, no-key job-board
APIs instead of a static file:
  - Arbeitnow   https://www.arbeitnow.com/api/job-board-api
  - Remotive    https://remotive.com/api/remote-jobs
  - Jobicy      https://jobicy.com/api/v2/remote-jobs

Design, honestly stated:
- Each source is fetched and normalized independently. If one source is down,
  slow, or changes its response shape, the others still come through — a
  single source failing does not take down the whole Jobs Listing page.
- A live fetch happens at most once every TTL_SECONDS, so the app stays fast
  and doesn't hammer the APIs on every page load.
- Every job ever seen is kept in the local "jobs_cache" table (not deleted when
  it drops off a live feed), keyed by a stable id derived from the listing's
  own URL/slug. This matters because a user's application or CV always needs
  to resolve the exact job it was made for, even weeks later after that
  posting is gone from every feed.
- If every source is unreachable (no internet, all APIs down) and nothing has
  ever been cached, the app falls back to the bundled sample jobs in
  data/jobs.json, clearly labeled as offline sample data rather than silently
  pretending it's live.
- This uses only the Python standard library (urllib), matching the free-stack,
  no-paid-dependency constraint of the rest of the project.
"""
import hashlib
import json
import re
import time
import urllib.request

from config import JOBS as DUMMY_JOBS, JOB_BY_ID as DUMMY_JOB_BY_ID
from db import db
from skills import extract_skills

TTL_SECONDS = 15 * 60           # how often to re-fetch
STALE_WINDOW = 2 * TTL_SECONDS  # a job missing from feeds older than this is no longer "current"
MAX_PER_SOURCE = 40
ID_OFFSET = 1_000_000           # keeps live-job ids out of the 1..50 dummy-job id range
USER_AGENT = {"User-Agent": "career-copilot-fyp/1.0"}


def _stable_id(source_id):
    return ID_OFFSET + (int(hashlib.sha256(source_id.encode()).hexdigest(), 16) % 9_000_000)


def _strip_html(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _get_json(url, timeout=8):
    req = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _found_skills(title, description, extra_terms=()):
    return sorted(
        set(extract_skills(title + " " + description))
        | {t.lower().strip() for t in extra_terms if t and len(t.strip()) <= 20}
    )


# ---------------------------------------------------------------- Arbeitnow

def _fetch_arbeitnow():
    payload = _get_json("https://www.arbeitnow.com/api/job-board-api")
    listings = payload.get("data", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        description = _strip_html(raw.get("description", ""))[:600]
        title = raw.get("title", "Untitled role")
        tags = raw.get("tags", []) or []
        posted = raw.get("created_at")
        out.append({
            "source_id": "arbeitnow:" + str(raw.get("slug") or raw.get("url") or title),
            "source_name": "Arbeitnow",
            "title": title,
            "company": raw.get("company_name", "Unknown company"),
            "location": "Remote" if raw.get("remote") else (raw.get("location") or "Not specified"),
            "description": description,
            "skills": _found_skills(title, description, tags) or ["communication"],
            "apply_link": raw.get("url", ""),
            "posted": time.strftime("%Y-%m-%d", time.gmtime(posted)) if isinstance(posted, (int, float)) else "",
        })
    return out


# ---------------------------------------------------------------- Remotive

def _fetch_remotive():
    payload = _get_json("https://remotive.com/api/remote-jobs")
    listings = payload.get("jobs", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        description = _strip_html(raw.get("description", ""))[:600]
        title = raw.get("title", "Untitled role")
        tags = raw.get("tags", []) or []
        posted = (raw.get("publication_date") or "")[:10]
        out.append({
            "source_id": "remotive:" + str(raw.get("id") or raw.get("url") or title),
            "source_name": "Remotive",
            "title": title,
            "company": raw.get("company_name", "Unknown company"),
            "location": raw.get("candidate_required_location") or "Remote",
            "description": description,
            "skills": _found_skills(title, description, tags) or ["communication"],
            "apply_link": raw.get("url", ""),
            "posted": posted,
        })
    return out


# ---------------------------------------------------------------- Jobicy

def _fetch_jobicy():
    payload = _get_json("https://jobicy.com/api/v2/remote-jobs?count=" + str(MAX_PER_SOURCE))
    listings = payload.get("jobs", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        description = _strip_html(raw.get("jobExcerpt") or raw.get("jobDescription", ""))[:600]
        title = raw.get("jobTitle", "Untitled role")
        tags = (raw.get("jobIndustry") or []) + (raw.get("jobType") or [])
        posted = (raw.get("pubDate") or "")[:10]
        out.append({
            "source_id": "jobicy:" + str(raw.get("id") or raw.get("url") or title),
            "source_name": "Jobicy",
            "title": title,
            "company": raw.get("companyName", "Unknown company"),
            "location": raw.get("jobGeo") or "Remote",
            "description": description,
            "skills": _found_skills(title, description, tags) or ["communication"],
            "apply_link": raw.get("url", ""),
            "posted": posted,
        })
    return out


SOURCES = [
    ("arbeitnow", _fetch_arbeitnow),
    ("remotive", _fetch_remotive),
    ("jobicy", _fetch_jobicy),
]


def _fetch_all_sources():
    """Fetch every source independently. Returns (jobs, detail) where detail
    records per-source success/failure so a problem with one API is visible
    without hiding the others' results."""
    jobs = []
    detail = {}
    for name, fetch_fn in SOURCES:
        try:
            got = fetch_fn()
            jobs.extend(got)
            detail[name] = {"ok": True, "count": len(got)}
        except Exception as e:
            detail[name] = {"ok": False, "error": str(e)[:300]}
    return jobs, detail


def _cache_jobs(jobs):
    con = db()
    now = time.time()
    for j in jobs:
        jid = _stable_id(j["source_id"])
        con.execute("""
            INSERT INTO jobs_cache(id, source_id, title, company, location, description, skills, apply_link, posted, last_seen, source_name)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
              title=excluded.title, company=excluded.company, location=excluded.location,
              description=excluded.description, skills=excluded.skills, apply_link=excluded.apply_link,
              posted=excluded.posted, last_seen=excluded.last_seen, source_name=excluded.source_name
        """, (jid, j["source_id"], j["title"], j["company"], j["location"], j["description"],
              json.dumps(j["skills"]), j["apply_link"], j["posted"], now, j["source_name"]))


def _record_fetch(ok, error, detail):
    con = db()
    now = time.time()
    con.execute("""
        INSERT INTO jobs_fetch_meta(id, last_fetch_at, last_fetch_ok, last_error, source, sources_detail)
        VALUES(1,?,?,?,'live',?)
        ON CONFLICT(id) DO UPDATE SET
          last_fetch_at=excluded.last_fetch_at, last_fetch_ok=excluded.last_fetch_ok,
          last_error=excluded.last_error, source='live', sources_detail=excluded.sources_detail
    """, (now, 1 if ok else 0, error, json.dumps(detail)))


def _meta():
    row = db().execute("SELECT * FROM jobs_fetch_meta WHERE id=1").fetchone()
    return dict(row) if row else None


def _row_to_job(row):
    d = dict(row)
    d["skills"] = json.loads(d["skills"])
    d["email"] = None  # live postings are applied to via their own link, not email
    return d


def refresh(force=False):
    """Fetch live jobs from every source now if the cache is stale (or force=True).
    Returns status info. Each source is independent: a partial failure still
    counts as a successful refresh as long as at least one source responded."""
    meta = _meta()
    age = time.time() - meta["last_fetch_at"] if meta and meta["last_fetch_at"] else None
    if not force and age is not None and age < TTL_SECONDS:
        return {"refreshed": False, "reason": "cache still fresh"}
    jobs, detail = _fetch_all_sources()
    ok_sources = [n for n, d in detail.items() if d.get("ok")]
    failed_sources = {n: d["error"] for n, d in detail.items() if not d.get("ok")}
    if jobs:
        _cache_jobs(jobs)
    error_summary = "; ".join(f"{n}: {e}" for n, e in failed_sources.items()) or None
    _record_fetch(bool(ok_sources), error_summary, detail)
    return {
        "refreshed": bool(ok_sources),
        "count": len(jobs),
        "sources_ok": ok_sources,
        "sources_failed": list(failed_sources.keys()),
        "reason": None if ok_sources else error_summary,
    }


def get_jobs():
    """Returns (jobs, meta) where meta describes whether this is live, cached, or dummy data."""
    refresh()
    meta = _meta() or {}
    cutoff = time.time() - STALE_WINDOW
    rows = db().execute(
        "SELECT * FROM jobs_cache WHERE last_seen >= ? ORDER BY posted DESC, id DESC LIMIT 120",
        (cutoff,)).fetchall()
    sources_detail = json.loads(meta["sources_detail"]) if meta.get("sources_detail") else {}
    if rows:
        age = time.time() - meta["last_fetch_at"] if meta.get("last_fetch_at") else None
        source = "live" if meta.get("last_fetch_ok") and age is not None and age < TTL_SECONDS else "cached"
        return [_row_to_job(r) for r in rows], {
            "source": source, "count": len(rows),
            "last_fetch_at": meta.get("last_fetch_at"), "last_error": meta.get("last_error"),
            "sources_detail": sources_detail,
        }
    # nothing ever cached successfully from any source (e.g. no internet): fall back to bundled sample jobs
    return DUMMY_JOBS, {"source": "dummy", "count": len(DUMMY_JOBS),
                        "last_fetch_at": meta.get("last_fetch_at"), "last_error": meta.get("last_error"),
                        "sources_detail": sources_detail}


def get_job_by_id(job_id):
    row = db().execute("SELECT * FROM jobs_cache WHERE id=?", (job_id,)).fetchone()
    if row:
        return _row_to_job(row)
    return DUMMY_JOB_BY_ID.get(job_id)
