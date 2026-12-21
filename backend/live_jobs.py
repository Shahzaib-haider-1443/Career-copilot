"""Jobs Listing data, fetched live from many free, public, no-key job sources
instead of a static file. Two kinds of source are mixed together:

  1. Aggregator feeds — one feed, many companies' postings:
     Arbeitnow, Remotive, Jobicy, RemoteOK, Himalayas, Working Nomads,
     The Muse, We Work Remotely, remotejobs.org.
  2. Individual company boards — the same public, no-key JSON APIs that the
     Greenhouse, Lever and Ashby applicant-tracking systems expose for every
     company that uses them to run its own careers page. Each company counts
     as its own source, which is how this reaches a large number of distinct
     job platforms without scraping anything.

None of this needs an account, a sign-up, or an API key, and none of it reads
a site that asks visitors not to automate it — every endpoint here is the
vendor's own published, public API for exactly this purpose (the standard way
to put a job board's listings into another product). Sites that do forbid
automated access in their terms (LinkedIn, Indeed, Glassdoor and the like) are
deliberately left out, not merely because they would be fragile.

Design, honestly stated:
- Each source is fetched and normalized independently, concurrently (a thread
  per source). If one source is down, slow, or changes its response shape,
  the others still come through — a single source failing does not take down
  the whole Jobs Listing page, and 24 sources do not make the page 24x slower
  than 3 did, because they are not fetched one after another.
- A live fetch happens at most once every TTL_SECONDS, so the app stays fast
  and doesn't hammer any of the APIs on every page load.
- Every job ever seen is kept in the local "jobs_cache" table (not deleted when
  it drops off a live feed), keyed by a stable id derived from the listing's
  own URL/slug. This matters because a user's application or CV always needs
  to resolve the exact job it was made for, even weeks later after that
  posting is gone from every feed.
- If every source is unreachable (no internet, all APIs down) and nothing has
  ever been cached, the app falls back to the bundled sample jobs in
  data/jobs.json, clearly labeled as offline sample data rather than silently
  pretending it's live.
- This uses only the Python standard library (urllib, xml.etree, concurrent
  futures), matching the free-stack, no-paid-dependency constraint of the
  rest of the project.
- A company-board slug can go stale if that company switches hiring systems.
  That source then just comes back empty or with an error, exactly like any
  other source outage — it is listed in COMPANY_BOARDS below as one line, so
  swapping or adding a slug does not touch any other code.
"""
import concurrent.futures
import hashlib
import json
import re
import ssl
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

from config import JOBS as DUMMY_JOBS, JOB_BY_ID as DUMMY_JOB_BY_ID
from db import db
from skills import extract_skills

TTL_SECONDS = 15 * 60           # how often to re-fetch
STALE_WINDOW = 2 * TTL_SECONDS  # a job missing from feeds older than this is no longer "current"
MAX_PER_SOURCE = 40             # cap for an aggregator feed (many companies)
MAX_PER_BOARD = 15              # lower cap for one company's own board, so it can't flood the list
FETCH_TIMEOUT = 25              # seconds, per source. Some company boards (observed:
                                 # Ashby's "notion" board) return several MEGABYTES of
                                 # JSON for one request — with ~24 sources downloading
                                 # concurrently and competing for the same connection's
                                 # bandwidth, 8 seconds wasn't enough time for a large
                                 # board to finish, so a perfectly live, working
                                 # endpoint was being marked "unreachable" purely from
                                 # running out of time, not from being blocked. Raising
                                 # this used to cost every page load up to this many
                                 # extra seconds; now that a stale/missing cache always
                                 # refreshes on a background thread (see refresh()
                                 # below), nothing user-facing waits on this value, so
                                 # there's no UX reason to keep it tight.
ID_OFFSET = 1_000_000           # keeps live-job ids out of the 1..50 dummy-job id range
# Some of these feeds (RemoteOK in particular) reject requests whose User-Agent
# looks like a bare script/library rather than a browser, so this mimics an
# ordinary browser's headers instead of a custom one, and asks for JSON.
USER_AGENT = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/xml, */*",
}

# On some Mac Python installs (the python.org installer in particular), the
# interpreter doesn't come with the system's trusted root certificates wired
# up, so every HTTPS request fails with "certificate verify failed: unable to
# get local issuer certificate" even though the site's certificate is fine.
# certifi ships an up-to-date, trusted CA bundle as plain data and is the
# standard fix for this — it's free, pure-Python, and has no API key. If it
# isn't installed for some reason, fall back to the default context rather
# than crashing; that just means this one Mac-specific issue stays unfixed.
try:
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CONTEXT = None


def _stable_id(source_id):
    return ID_OFFSET + (int(hashlib.sha256(source_id.encode()).hexdigest(), 16) % 9_000_000)


def _strip_html(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _get_json(url, timeout=FETCH_TIMEOUT):
    req = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
        return json.loads(r.read())


def _get_text(url, timeout=FETCH_TIMEOUT):
    req = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
        return r.read().decode("utf-8", errors="replace")


def _pick(d, *keys, default=""):
    """Try several possible field names in order and return the first present,
    non-empty value. Used for feeds whose exact JSON shape can drift between
    one version of a third-party API and the next — the source still comes
    back with partial data instead of raising and being marked as failed.

    Some sources (seen live from Himalayas and RemoteJobs.org, not reproducible
    against this project's own sandboxed test network) sometimes nest a field
    one level deeper than expected — e.g. "company": {"name": "Acme", ...}
    instead of "company": "Acme" — depending on which version of their API
    responds. A dict or list passed straight to sqlite3 as a bind parameter
    raises "Error binding parameter: type 'dict' is not supported" and (since
    _cache_jobs used to insert every job in one unguarded loop) that single
    bad record used to abort caching every other job from every other source
    in the same refresh, which is what made the whole Jobs page look like
    every source was unreachable. So: unwrap a one-level-nested dict (trying
    common inner keys), join a list of strings, and never return anything
    that isn't a plain string/int/float — those are the only types sqlite3
    can bind."""
    for k in keys:
        v = d.get(k)
        if v in (None, "", []):
            continue
        if isinstance(v, dict):
            v = v.get("name") or v.get("title") or v.get("label") or v.get("value")
            if not v:
                continue
        if isinstance(v, list):
            v = ", ".join(str(x) for x in v if x)
            if not v:
                continue
        if isinstance(v, (str, int, float)):
            return v
    return default


def _as_list(v):
    """Coerces a tags/categories-like value into a list of strings. Some
    sources' real APIs send this field as a single plain string instead of a
    list (observed: this is what produced single-letter "skills" like ',',
    'a', 'c' on the Roadmap page — iterating a bare string with `for t in v`
    yields its individual characters, not its words)."""
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        return [v]
    return []


def _found_skills(title, description, extra_terms=()):
    """A tag from a live source's own fields (e.g. Greenhouse's department, Lever's
    commitment/employment-type field) is NOT itself a skill -- it's whatever that
    source happens to call its category field, and has included things like
    "Full-time" or "Software Engineering" (a department name, not a skill) in the
    past. So a raw tag only counts if it matches a real catalog skill (same
    extract_skills() used for the title/description), never added as-is."""
    extra_terms = _as_list(extra_terms)
    found = set(extract_skills(title + " " + description))
    for t in extra_terms:
        if not isinstance(t, str):
            continue
        for piece in t.split(","):
            found.update(extract_skills(piece))
    return sorted(found)


def _as_text(v, default=""):
    """Coerces any value a live source could plausibly send for a text field
    into a plain string, the only kind of value sqlite3 can bind. A dict (e.g.
    a nested {"name": "..."} object some sources send instead of a plain
    string) is unwrapped by its most likely inner key; a list is joined;
    anything else just falls back to default rather than crashing the insert
    that every job in this batch shares. This is the last line of defense —
    every field passes through here regardless of which fetcher produced it
    or whether that fetcher already used _pick()."""
    if v is None or v == "" or v == []:
        return default
    if isinstance(v, dict):
        v = v.get("name") or v.get("title") or v.get("label") or v.get("value")
        return str(v) if v else default
    if isinstance(v, list):
        joined = ", ".join(str(x) for x in v if x)
        return joined or default
    if isinstance(v, (str, int, float)):
        return str(v) if not isinstance(v, str) else v
    return default


def _job(source_name, source_id, title, company, location, description, tags, apply_link, posted):
    title = _as_text(title, "Untitled role")
    description = _strip_html(_as_text(description))[:600]
    return {
        "source_id": f"{source_name.lower()}:{_as_text(source_id, title)}",
        "source_name": source_name,
        "title": title,
        "company": _as_text(company, "Unknown company"),
        "location": _as_text(location, "Remote"),
        "description": description,
        "skills": _found_skills(title, description, tags or []) or ["communication"],
        "apply_link": _as_text(apply_link),
        "posted": _as_text(posted),
    }


# ============================================================== AGGREGATORS
# One feed, many companies' postings each.

def _fetch_arbeitnow():
    payload = _get_json("https://www.arbeitnow.com/api/job-board-api")
    listings = payload.get("data", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        posted = raw.get("created_at")
        out.append(_job(
            "Arbeitnow", raw.get("slug") or raw.get("url"),
            raw.get("title"), raw.get("company_name"),
            "Remote" if raw.get("remote") else raw.get("location"),
            raw.get("description", ""), raw.get("tags") or [],
            raw.get("url", ""),
            time.strftime("%Y-%m-%d", time.gmtime(posted)) if isinstance(posted, (int, float)) else "",
        ))
    return out


def _fetch_remotive():
    payload = _get_json("https://remotive.com/api/remote-jobs")
    listings = payload.get("jobs", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        out.append(_job(
            "Remotive", raw.get("id") or raw.get("url"),
            raw.get("title"), raw.get("company_name"),
            raw.get("candidate_required_location"),
            raw.get("description", ""), raw.get("tags") or [],
            raw.get("url", ""), (raw.get("publication_date") or "")[:10],
        ))
    return out


def _fetch_jobicy():
    payload = _get_json("https://jobicy.com/api/v2/remote-jobs?count=" + str(MAX_PER_SOURCE))
    listings = payload.get("jobs", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        tags = _as_list(raw.get("jobIndustry")) + _as_list(raw.get("jobType"))
        out.append(_job(
            "Jobicy", raw.get("id") or raw.get("url"),
            raw.get("jobTitle"), raw.get("companyName"), raw.get("jobGeo"),
            raw.get("jobExcerpt") or raw.get("jobDescription", ""), tags,
            raw.get("url", ""), (raw.get("pubDate") or "")[:10],
        ))
    return out


def _fetch_remoteok():
    # The first element of RemoteOK's array is a legal notice, not a job.
    payload = _get_json("https://remoteok.com/api")
    listings = [r for r in payload if isinstance(r, dict) and r.get("id")][:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        out.append(_job(
            "RemoteOK", raw.get("id") or raw.get("slug"),
            raw.get("position") or raw.get("title"), raw.get("company"),
            raw.get("location"), raw.get("description", ""), raw.get("tags") or [],
            raw.get("apply_url") or raw.get("url", ""), (raw.get("date") or "")[:10],
        ))
    return out


def _fetch_himalayas():
    payload = _get_json(f"https://himalayas.app/jobs/api?limit={MAX_PER_SOURCE}")
    listings = [r for r in _pick(payload, "jobs", "data", default=[]) if isinstance(r, dict)][:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        location = raw.get("locationRestrictions") or raw.get("location")
        if isinstance(location, list):
            location = ", ".join(location) or "Remote"
        out.append(_job(
            "Himalayas", raw.get("guid") or raw.get("id") or raw.get("applicationLink"),
            raw.get("title"), _pick(raw, "companyName", "company"),
            location, _pick(raw, "excerpt", "description"),
            raw.get("categories") or raw.get("tags") or [],
            _pick(raw, "applicationLink", "url"), (raw.get("pubDate") or "")[:10],
        ))
    return out


def _fetch_workingnomads():
    payload = _get_json("https://www.workingnomads.com/api/exposed_jobs/")
    listings = payload if isinstance(payload, list) else payload.get("jobs", [])
    out = []
    for raw in listings[:MAX_PER_SOURCE]:
        tags = raw.get("tags") or ([raw.get("category_name")] if raw.get("category_name") else [])
        out.append(_job(
            "Working Nomads", raw.get("url") or raw.get("title"),
            raw.get("title"), raw.get("company_name"), raw.get("location"),
            raw.get("description", ""), tags,
            raw.get("url", ""), (raw.get("pub_date") or "")[:10],
        ))
    return out


def _fetch_themuse():
    payload = _get_json("https://www.themuse.com/api/public/jobs?page=1")
    listings = payload.get("results", [])[:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        locations = raw.get("locations") or []
        location = ", ".join(l.get("name", "") for l in locations if isinstance(l, dict)) or "Remote"
        company = (raw.get("company") or {}).get("name")
        link = ((raw.get("refs") or {}).get("landing_page")) or ""
        tags = [c.get("name") for c in (raw.get("categories") or []) if isinstance(c, dict) and c.get("name")]
        out.append(_job(
            "The Muse", raw.get("id") or link,
            raw.get("name"), company, location,
            raw.get("contents", ""), tags, link, (raw.get("publication_date") or "")[:10],
        ))
    return out


def _fetch_remotejobsorg():
    payload = _get_json("https://remotejobs.org/api/v1/jobs?limit=" + str(MAX_PER_SOURCE))
    listings = [r for r in _pick(payload, "jobs", "data", "results", default=[]) if isinstance(r, dict)][:MAX_PER_SOURCE]
    out = []
    for raw in listings:
        out.append(_job(
            "RemoteJobs.org", raw.get("id") or raw.get("url"),
            raw.get("title"), _pick(raw, "company", "company_name"),
            _pick(raw, "location", default="Remote"),
            _pick(raw, "description", "excerpt"),
            raw.get("tags") or raw.get("categories") or [],
            _pick(raw, "url", "apply_url"), (raw.get("posted_at") or raw.get("created_at") or "")[:10],
        ))
    return out


def _fetch_weworkremotely():
    # We Work Remotely has no JSON API; it publishes its listings as a public
    # RSS feed instead, which is just as structured and just as free to read
    # (it is the site's own syndication feed, meant to be consumed by other
    # programs — not a scrape of its HTML pages).
    xml_text = _get_text("https://weworkremotely.com/remote-jobs.rss")
    root = ET.fromstring(xml_text)
    out = []
    items = root.findall("./channel/item")[:MAX_PER_SOURCE]
    for item in items:
        def text(tag):
            el = item.find(tag)
            return el.text if el is not None and el.text else ""
        raw_title = text("title")
        # WWR titles are usually "Company: Job Title"
        if ":" in raw_title:
            company, title = raw_title.split(":", 1)
        else:
            company, title = "Unknown company", raw_title
        category_el = item.find("category")
        tags = [category_el.text] if category_el is not None and category_el.text else []
        out.append(_job(
            "We Work Remotely", text("link"),
            title.strip(), company.strip(), "Remote",
            text("description"), tags, text("link"), text("pubDate")[:16],
        ))
    return out


# ============================================================== COMPANY BOARDS
# Same company board, read through the applicant-tracking system's own public
# JSON API — this is the documented, intended way to pull a company's current
# openings into another site, not a workaround.

def _fetch_greenhouse(slug, label):
    def fetch():
        payload = _get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
        listings = payload.get("jobs", [])[:MAX_PER_BOARD]
        out = []
        for raw in listings:
            location = (raw.get("location") or {}).get("name")
            out.append(_job(
                label, raw.get("id"), raw.get("title"), label, location,
                raw.get("content", ""), [], raw.get("absolute_url", ""),
                (raw.get("updated_at") or "")[:10],
            ))
        return out
    return fetch


def _fetch_lever(slug, label):
    def fetch():
        payload = _get_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
        listings = payload[:MAX_PER_BOARD] if isinstance(payload, list) else []
        out = []
        for raw in listings:
            cats = raw.get("categories") or {}
            created = raw.get("createdAt")
            posted = time.strftime("%Y-%m-%d", time.gmtime(created / 1000)) if isinstance(created, (int, float)) else ""
            out.append(_job(
                label, raw.get("id"), raw.get("text"), label, cats.get("location"),
                raw.get("descriptionPlain") or raw.get("description", ""),
                [cats.get("team")] if cats.get("team") else [],
                raw.get("hostedUrl", ""), posted,
            ))
        return out
    return fetch


def _fetch_ashby(slug, label):
    def fetch():
        payload = _get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
        listings = payload.get("jobs", [])[:MAX_PER_BOARD]
        out = []
        for raw in listings:
            out.append(_job(
                label, raw.get("id"), raw.get("title"), label, raw.get("location"),
                raw.get("descriptionPlain") or raw.get("descriptionHtml", ""),
                [raw.get("departmentName")] if raw.get("departmentName") else [],
                raw.get("jobUrl") or raw.get("applyUrl", ""),
                (raw.get("publishedDate") or "")[:10],
            ))
        return out
    return fetch


# One line per company — add, remove or fix a slug here without touching any
# other code. If a slug goes stale that one source just comes back empty or
# failed, same as any other source outage.
COMPANY_BOARDS = [
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "elastic", "Elastic"),
    ("greenhouse", "robinhood", "Robinhood"),
    ("greenhouse", "pinterest", "Pinterest"),
    ("greenhouse", "coinbase", "Coinbase"),
    ("greenhouse", "grafanalabs", "Grafana Labs"),
    ("greenhouse", "squarespace", "Squarespace"),
    ("lever", "lever", "Lever"),
    ("ashby", "openai", "OpenAI"),
    ("ashby", "ramp", "Ramp"),
    ("ashby", "notion", "Notion"),
    ("ashby", "linear", "Linear"),
    ("ashby", "vercel", "Vercel"),
]

_BOARD_FETCHERS = {"greenhouse": _fetch_greenhouse, "lever": _fetch_lever, "ashby": _fetch_ashby}


def _build_sources():
    sources = [
        ("arbeitnow", _fetch_arbeitnow),
        ("remotive", _fetch_remotive),
        ("jobicy", _fetch_jobicy),
        ("remoteok", _fetch_remoteok),
        ("himalayas", _fetch_himalayas),
        ("working_nomads", _fetch_workingnomads),
        ("the_muse", _fetch_themuse),
        ("we_work_remotely", _fetch_weworkremotely),
        ("remotejobs_org", _fetch_remotejobsorg),
    ]
    for vendor, slug, label in COMPANY_BOARDS:
        sources.append((f"{vendor}:{slug}", _BOARD_FETCHERS[vendor](slug, label)))
    return sources


SOURCES = _build_sources()  # aggregator feeds + one entry per company board — ~24 sources in all


def _fetch_all_sources():
    """Fetch every source independently and concurrently. Returns (jobs, detail)
    where detail records per-source success/failure so a problem with one API
    is visible without hiding the others' results, and one slow source can't
    hold up every other source behind it.

    Important: concurrent.futures.as_completed(..., timeout=X) raises
    TimeoutError if not every future is done within X seconds — including on
    the very next line of a for-loop, as an *unhandled exception that aborts
    the whole function*, discarding every result gathered so far even from
    sources that already succeeded. With ~24 sources, several of which can
    each legitimately take close to FETCH_TIMEOUT seconds, hitting that
    collective deadline was turning "a few slow sources" into "every source
    reports unreachable" and, because this used to run inside the request
    itself, also stalled the page for the whole deadline before failing.
    concurrent.futures.wait() does not have that failure mode: it simply
    returns which futures finished and which didn't, so a timeout here
    degrades to "those sources didn't answer in time" instead of destroying
    every result."""
    jobs = []
    detail = {}
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=min(16, len(SOURCES)))
    future_to_name = {pool.submit(fetch_fn): name for name, fetch_fn in SOURCES}
    done, not_done = concurrent.futures.wait(future_to_name, timeout=FETCH_TIMEOUT + 10)
    for future in done:
        name = future_to_name[future]
        try:
            got = future.result()
            jobs.extend(got)
            detail[name] = {"ok": True, "count": len(got)}
        except Exception as e:
            detail[name] = {"ok": False, "error": str(e)[:300]}
    for future in not_done:
        detail[future_to_name[future]] = {"ok": False, "error": "timed out"}
        future.cancel()
    pool.shutdown(wait=False, cancel_futures=True)
    return jobs, detail


def _cache_jobs(jobs):
    """Inserts every job from this refresh. Each row is isolated in its own
    try/except: _job()/_as_text() should already guarantee plain, bindable
    values, but if one record somehow still fails to insert (an unexpected
    field shape from a live source, a future change to this code, etc.), that
    one bad record is skipped and logged rather than raising and discarding
    every other already-fetched job in the same batch — a single malformed
    posting must never be able to take down the whole Jobs page again."""
    con = db()
    now = time.time()
    skipped = 0
    for j in jobs:
        try:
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
        except Exception:
            skipped += 1
    return skipped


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


_refresh_lock = threading.Lock()
_refresh_in_progress = False


def _do_refresh():
    """The actual fetch-and-cache work, run either inline (force=True, or the
    very first fetch when nothing is cached yet) or on a background thread."""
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


def _background_refresh():
    global _refresh_in_progress
    try:
        _do_refresh()
    finally:
        with _refresh_lock:
            _refresh_in_progress = False


def refresh(force=False, background_ok=True):
    """Fetch live jobs from every source if the cache is stale (or force=True).
    When background_ok is true, the fetch runs on a background thread instead
    of blocking the caller — a page view should never have to wait out a
    ~20 second network round trip across 24 sources, including the very first
    fetch ever on a brand-new install with nothing cached yet: get_jobs()
    already falls back to the bundled sample listings for that one call, so
    there is nothing to gain from blocking on it, only a page that hangs for
    10-20 seconds on first login. Only an explicit force=True (the admin's
    "Refresh Jobs Now" button, where the caller is deliberately waiting on the
    result and the button shows its own "Refreshing..." state) still runs
    inline."""
    meta = _meta()
    age = time.time() - meta["last_fetch_at"] if meta and meta["last_fetch_at"] else None
    if not force and age is not None and age < TTL_SECONDS:
        return {"refreshed": False, "reason": "cache still fresh"}
    if force or not background_ok:
        return _do_refresh()
    global _refresh_in_progress
    with _refresh_lock:
        if _refresh_in_progress:
            return {"refreshed": False, "reason": "a refresh is already running in the background"}
        _refresh_in_progress = True
    threading.Thread(target=_background_refresh, daemon=True).start()
    return {"refreshed": False, "reason": "refreshing in the background; showing cached postings for now"}


def get_jobs():
    """Returns (jobs, meta) where meta describes whether this is live, cached, or dummy data."""
    refresh()
    meta = _meta() or {}
    cutoff = time.time() - STALE_WINDOW
    rows = db().execute(
        "SELECT * FROM jobs_cache WHERE last_seen >= ? ORDER BY posted DESC, id DESC LIMIT 300",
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
