"""Career Copilot: first working version. Free stack only: FastAPI + SQLite, no paid model or service."""
import hashlib, html, json, os, re, secrets, sqlite3, time
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from skills import CATEGORY, extract_skills, group_skills

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_PATH = os.environ.get("CC_DB", str(DATA / "app.db"))
OUTBOX = DATA / "outbox"
PASS_MARK = 70          # interview score needed to move on
FEE_AMOUNT = None       # fee amount is decided later; the record is created only after hire
STATUSES = ["applied", "interview", "rejected", "hired"]

JOBS = json.loads((DATA / "jobs.json").read_text())
QUESTIONS = json.loads((DATA / "questions.json").read_text())
JOB_BY_ID = {j["id"]: j for j in JOBS}

app = FastAPI(title="Career Copilot")


# ---------- database ----------
def db():
    # autocommit mode: no transaction stays open, so a failed request can never lock the database
    con = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con


def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, pw TEXT, salt TEXT);
    CREATE TABLE IF NOT EXISTS tokens(token TEXT PRIMARY KEY, user_id INTEGER);
    CREATE TABLE IF NOT EXISTS profiles(user_id INTEGER PRIMARY KEY, data TEXT);
    CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY, user_id INTEGER, job_id INTEGER, method TEXT,
        status TEXT, created REAL, UNIQUE(user_id, job_id));
    CREATE TABLE IF NOT EXISTS status_history(id INTEGER PRIMARY KEY, application_id INTEGER, status TEXT, at REAL);
    CREATE TABLE IF NOT EXISTS interviews(id INTEGER PRIMARY KEY, user_id INTEGER, application_id INTEGER,
        questions TEXT, result TEXT, score REAL, created REAL);
    CREATE TABLE IF NOT EXISTS fees(id INTEGER PRIMARY KEY, application_id INTEGER UNIQUE, amount REAL, status TEXT, created REAL);
    """)
    con.commit()
    con.close()


init_db()


# ---------- auth ----------
def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()


class Auth(BaseModel):
    name: Optional[str] = ""
    email: str
    password: str


@app.post("/api/register")
def register(a: Auth):
    if len(a.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    salt = secrets.token_hex(8)
    con = db()
    try:
        cur = con.execute("INSERT INTO users(name,email,pw,salt) VALUES(?,?,?,?)",
                          (a.name, a.email.lower().strip(), hash_pw(a.password, salt), salt))
    except sqlite3.IntegrityError:
        raise HTTPException(400, "This email is already registered")
    token = secrets.token_hex(16)
    con.execute("INSERT INTO tokens VALUES(?,?)", (token, cur.lastrowid))
    con.commit()
    return {"token": token}


@app.post("/api/login")
def login(a: Auth):
    con = db()
    u = con.execute("SELECT * FROM users WHERE email=?", (a.email.lower().strip(),)).fetchone()
    if not u or u["pw"] != hash_pw(a.password, u["salt"]):
        raise HTTPException(401, "Wrong email or password")
    token = secrets.token_hex(16)
    con.execute("INSERT INTO tokens VALUES(?,?)", (token, u["id"]))
    con.commit()
    return {"token": token}


def user(authorization: str = Header(default="")):
    token = authorization.replace("Bearer ", "")
    con = db()
    row = con.execute("SELECT u.* FROM users u JOIN tokens t ON t.user_id=u.id WHERE t.token=?", (token,)).fetchone()
    if not row:
        raise HTTPException(401, "Please log in")
    return dict(row)


# ---------- profile ----------
class Profile(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    city: str = ""
    target: str = ""                      # job the user wants, e.g. "python backend"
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
    """Skills the user typed, plus skills found in projects and experience text."""
    found = {s.strip().lower() for s in p.skills if s.strip()}
    found |= set(extract_skills(" ".join(p.projects + p.experience + p.certifications)))
    return sorted(found)


@app.get("/api/profile")
def get_profile(u=Depends(user)):
    p = load_profile(u["id"])
    if not p.full_name:
        p.full_name, p.email = u["name"], u["email"]
    return p


@app.put("/api/profile")
def put_profile(p: Profile, u=Depends(user)):
    con = db()
    con.execute("INSERT OR REPLACE INTO profiles VALUES(?,?)", (u["id"], p.model_dump_json()))
    con.commit()
    sk = all_user_skills(p)
    return {"saved": True, "skills": sk, "groups": group_skills(sk)}


# ---------- curriculum vitae (template and rules, no model) ----------
def build_cv(p: Profile, job=None):
    esc = html.escape
    skills = all_user_skills(p)
    if job:  # personalise: skills the job asks for go first
        wanted = set(job["skills"])
        skills = sorted(skills, key=lambda s: (s not in wanted, s))
    groups = group_skills(skills)
    if job:
        groups = {k: sorted(v, key=lambda s: (s not in set(job["skills"]), s)) for k, v in groups.items()}
        order = sorted(groups, key=lambda c: -sum(1 for s in groups[c] if s in job["skills"]))
        groups = {c: groups[c] for c in order}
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


@app.get("/api/cv")
def cv(job_id: Optional[int] = None, u=Depends(user)):
    p = load_profile(u["id"])
    if not p.full_name:
        raise HTTPException(400, "Fill in your details first")
    job = JOB_BY_ID.get(job_id) if job_id else None
    return {"html": build_cv(p, job)}


# ---------- jobs, skill gap, roadmap ----------
def match(job, mine):
    need = set(job["skills"])
    have = need & set(mine)
    return {"match": round(100 * len(have) / len(need)), "have": sorted(have), "missing": sorted(need - set(mine))}


@app.get("/api/jobs")
def jobs(u=Depends(user)):
    mine = all_user_skills(load_profile(u["id"]))
    out = [dict(j, **match(j, mine)) for j in JOBS]
    return sorted(out, key=lambda j: -j["match"])


@app.get("/api/roadmap")
def roadmap(u=Depends(user)):
    p = load_profile(u["id"])
    mine = set(all_user_skills(p))
    words = [w for w in re.findall(r"[a-z]+", p.target.lower()) if len(w) > 2]
    pool = [j for j in JOBS if any(w in j["title"].lower() for w in words)] or JOBS
    count = {}
    for j in pool:
        for s in j["skills"]:
            if s not in mine:
                count[s] = count.get(s, 0) + 1
    items = []
    for s, n in sorted(count.items(), key=lambda x: -x[1])[:8]:
        items.append({"skill": s, "category": CATEGORY.get(s, "Other"), "asked_in_jobs": n, "of_jobs": len(pool),
                      "steps": [f"Learn the basics of {s}", f"Build one small project that uses {s}", f"Practise the interview questions below"],
                      "questions": [x["q"] for x in QUESTIONS.get(s, [])]})
    return {"based_on_jobs": len(pool), "items": items}


# ---------- applications ----------
class Apply(BaseModel):
    job_id: int


def add_history(con, app_id, status):
    con.execute("INSERT INTO status_history(application_id,status,at) VALUES(?,?,?)", (app_id, status, time.time()))


@app.post("/api/apply")
def apply(a: Apply, u=Depends(user)):
    job = JOB_BY_ID.get(a.job_id)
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
    con.commit()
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


@app.get("/api/applications")
def applications(u=Depends(user)):
    con = db()
    rows = con.execute("SELECT * FROM applications WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    out = []
    for r in rows:
        j = JOB_BY_ID[r["job_id"]]
        hist = [dict(h) for h in con.execute("SELECT status,at FROM status_history WHERE application_id=? ORDER BY id", (r["id"],))]
        out.append({"id": r["id"], "job_id": r["job_id"], "title": j["title"], "company": j["company"], "method": r["method"],
                    "apply_link": j["apply_link"], "status": r["status"], "history": hist})
    counts = {s: sum(1 for o in out if o["status"] == s) for s in STATUSES}
    return {"counts": counts, "items": out}


class StatusIn(BaseModel):
    status: str


@app.patch("/api/applications/{app_id}")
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
        con.execute("INSERT OR IGNORE INTO fees(application_id,amount,status,created) VALUES(?,?,?,?)",
                    (app_id, FEE_AMOUNT, "due", time.time()))
        fee = "Fee record created (due now that you are hired)"
    con.commit()
    return {"status": s.status, "fee": fee}


@app.get("/api/fees")
def fees(u=Depends(user)):
    rows = db().execute("""SELECT f.* FROM fees f JOIN applications a ON a.id=f.application_id WHERE a.user_id=?""", (u["id"],)).fetchall()
    return [dict(r) for r in rows]


# ---------- mock interview (rule-based scoring) ----------
FILLERS = re.compile(r"\b(um+|uh+|like|you know|basically|actually)\b")


def score_answer(answer, keywords):
    text = answer.lower()
    words = len(re.findall(r"\w+", text))
    hit = [k for k in keywords if k in text]
    need = max(1, round(len(keywords) * 0.6))          # full marks when 60% of the key ideas are covered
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


@app.post("/api/interviews")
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
    con.commit()
    return {"interview_id": cur.lastrowid, "questions": [q["q"] for q in qs], "job": job["title"], "pass_mark": PASS_MARK}


class Submit(BaseModel):
    answers: List[str]


@app.post("/api/interviews/{iid}/submit")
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
        "SELECT score FROM interviews WHERE application_id=? AND score IS NOT NULL AND id<>?", (r["application_id"], iid))]
    best_before = max(prev) if prev else None
    con.execute("UPDATE interviews SET result=?, score=? WHERE id=?", (json.dumps(per), overall, iid))
    con.commit()
    passed = overall >= PASS_MARK
    msg = ("You reached the pass mark." if passed else
           f"Score is below {PASS_MARK}. Practise the tips and take another mock interview.")
    return {"overall": overall, "passed": passed, "pass_mark": PASS_MARK, "best_before": best_before,
            "improved": best_before is not None and overall > best_before, "message": msg, "per_question": per}


@app.get("/api/interviews")
def interviews(u=Depends(user)):
    rows = db().execute("SELECT id,application_id,score,created FROM interviews WHERE user_id=? AND score IS NOT NULL ORDER BY id", (u["id"],)).fetchall()
    return [dict(r) for r in rows]


# ---------- frontend ----------
app.mount("/static", StaticFiles(directory=str(ROOT / "frontend")), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "frontend" / "index.html")
