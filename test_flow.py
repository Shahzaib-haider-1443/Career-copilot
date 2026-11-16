"""End-to-end test of the whole API. Run from the project folder:  python3 test_flow.py"""
import glob, json, os, sys, tempfile
TEST_DB = os.path.join(tempfile.gettempdir(), "cc_test.db")
for f in glob.glob(TEST_DB + "*"): os.remove(f)           # every run starts with an empty database
os.environ["CC_DB"] = TEST_DB; os.environ["CC_AI"] = "rules"
sys.path.insert(0, "backend")
from fastapi.testclient import TestClient
import main, mcq, bank, cvgen

c = TestClient(main.app)
def ok(r, code=200):
    assert r.status_code == code, (r.status_code, r.text); return r.json()

# ----- account and profile
t = ok(c.post("/api/register", json={"name": "Mehak Shafiq", "email": "m@x.com", "password": "secret1"}))["token"]
H = {"Authorization": "Bearer " + t}
ok(c.post("/api/register", json={"name": "x", "email": "m@x.com", "password": "secret1"}), 400)
ok(c.post("/api/login", json={"email": "m@x.com", "password": "bad"}), 401)
ok(c.get("/api/jobs"), 401)
p = {"full_name": "Mehak Shafiq", "email": "m@x.com", "phone": "0300", "city": "Lahore", "target": "python backend", "degree": "BS Information Technology", "institute": "PUCIT", "grad_year": "2027",
     "skills": ["Python", "git", "communication"], "projects": ["Career Copilot: built a FastAPI service with PostgreSQL and Docker"], "experience": [], "certifications": []}
r = ok(c.put("/api/profile", headers=H, json=p)); assert "fastapi" in r["skills"] and "docker" in r["skills"]
print("1 profile ok, skills:", r["skills"])

# ----- cv templates
tpls = ok(c.get("/api/cv/templates", headers=H)); assert len(tpls) >= 31 and len({x["id"] for x in tpls}) == len(tpls)
jobs = ok(c.get("/api/jobs", headers=H)); assert len(jobs) == 50 and all(j["applied"] is False for j in jobs)
for x in tpls:
    cv = ok(c.post("/api/cv/render", headers=H, json={"template": x["id"]}))
    assert f"t-{x['id']}" in cv["html"] and "Mehak Shafiq" in cv["html"] and cv["text"]
job = jobs[0]
cvj = ok(c.post("/api/cv/render", headers=H, json={"job_id": job["id"], "template": "coral"}))
assert job["title"] in cvj["html"]
ed = ok(c.post("/api/cv/render", headers=H, json={"template": "executive", "edits": {"summary": "My own summary text.", "skills": ["python", "rust"], "hide": ["projects", "bogus"], "role": "Backend Engineer"}}))
assert "My own summary text." in ed["html"] and "rust" in ed["html"].lower() and "Projects" not in ed["html"] and "Backend Engineer" in ed["html"] and "fastapi" not in ed["text"].lower().split("skills")[1].split("education")[0]
ok(c.post("/api/cv/render", headers=H, json={"template": "nope"}))                       # unknown template falls back
print("2 cv templates ok (15 rendered, tailored, edited)")

# ----- apply: email job, link job, custom cv
em = next(j for j in jobs if j["email"]); lk = next(j for j in jobs if not j["email"])
a1 = ok(c.post("/api/apply", headers=H, json={"job_id": em["id"], "template": "midnight", "edits": {"summary": "Edited before sending."}}))
assert a1["method"] == "email" and a1["email_id"] and os.path.exists(f"data/outbox/application_{a1['application_id']}.txt") and a1["email_status"] == "saved in test mailbox"
a2 = ok(c.post("/api/apply", headers=H, json={"job_id": lk["id"]})); assert a2["method"] == "link" and a2["apply_link"]
ok(c.post("/api/apply", headers=H, json={"job_id": em["id"]}), 400)
mail = ok(c.get("/api/emails", headers=H)); assert len(mail["items"]) == 1 and mail["items"][0]["to_addr"] == em["email"]
full = ok(c.get(f"/api/emails/{a1['email_id']}", headers=H)); assert "Edited before sending." in full["cv_html"] and "t-midnight" in full["cv_html"] and "Dear Hiring Team" in full["body"]
# jobs filter
yes = ok(c.get("/api/jobs?applied=yes", headers=H)); no = ok(c.get("/api/jobs?applied=no", headers=H))
assert {j["id"] for j in yes} == {em["id"], lk["id"]} and len(no) == 48 and all(not j["applied"] for j in no)
print("3 apply, emails, applied filter ok")

# ----- change the tailored cv and resend
d = ok(c.get(f"/api/applications/{a1['application_id']}", headers=H)); assert "t-midnight" in d["cv_html"] and d["job"]["title"] == em["title"]
u1 = ok(c.post(f"/api/applications/{a1['application_id']}/cv", headers=H, json={"template": "forest", "edits": {"summary": "Second version."}, "resend": True}))
assert "t-forest" in u1["html"] and u1["email_id"] != a1["email_id"]
assert len(ok(c.get("/api/emails", headers=H))["items"]) == 2
u2 = ok(c.post(f"/api/applications/{a2['application_id']}/cv", headers=H, json={"template": "ribbon", "resend": True})); assert "no email" in u2["note"]
print("4 change cv + resend ok")

# ----- status tabs
lst = ok(c.get("/api/applications", headers=H)); assert lst["counts"]["applied"] == 2 and lst["counts"]["emails"] == 2 and lst["counts"]["all"] == 2
ok(c.patch(f"/api/applications/{a2['application_id']}", headers=H, json={"status": "rejected"}))
assert len(ok(c.get("/api/applications?status=rejected", headers=H))["items"]) == 1
ok(c.patch(f"/api/applications/{a1['application_id']}", headers=H, json={"status": "bogus"}), 400)

# ----- roadmap: dynamic, snapshots, history, skill tests
rm = ok(c.get("/api/roadmap", headers=H)); assert rm["items"] and rm["version"] == 1
top = rm["items"][0]; print("5 roadmap top:", [(i["skill"], i["demand"], i["trend"]) for i in rm["items"][:4]], "v", rm["version"])
assert ok(c.get("/api/roadmap", headers=H))["version"] == 1                            # same data -> no new version
r1 = ok(c.post(f"/api/roadmap/skills/{top['skill']}/steps", headers=H, json={"index": 1, "done": True})); assert r1["steps_done"] == [1]
assert ok(c.get("/api/roadmap", headers=H))["items"][0]["steps_done"] == [1]
assert ok(c.post(f"/api/roadmap/skills/{top['skill']}/steps", headers=H, json={"index": 1, "done": False}))["steps_done"] == []
ok(c.post(f"/api/roadmap/skills/{top['skill']}/start", headers=H)); rm2 = ok(c.get("/api/roadmap", headers=H)); assert rm2["items"][0]["status"] == "learning"
test = ok(c.get(f"/api/skill-tests/{top['skill']}", headers=H)); assert test["questions"] and "correct" not in json.dumps(test)
wrong = {q["id"]: q["options"][0] for q in test["questions"]}
by_q = {mcq.qid(x["q"]): x for x in mcq.BANK[top["skill"]]}
wrong = {k: next(o for o in v["options"] if o != v["correct"]) for k, v in by_q.items() if k in wrong}
r1 = ok(c.post(f"/api/skill-tests/{top['skill']}", headers=H, json={"answers": wrong})); assert not r1["passed"] and r1["score"] == 0
rm3 = ok(c.get("/api/roadmap", headers=H)); assert rm3["completed"] == [] and rm3["items"][0]["status"] == "learning"
right = {k: by_q[k]["correct"] for k in wrong}
r2 = ok(c.post(f"/api/skill-tests/{top['skill']}", headers=H, json={"answers": right})); assert r2["passed"] and r2["score"] == 100
rm4 = ok(c.get("/api/roadmap", headers=H)); assert rm4["version"] == 2 and [x["skill"] for x in rm4["completed"]] == [top["skill"]] and top["skill"] not in [i["skill"] for i in rm4["items"]]
hist = ok(c.get("/api/roadmap/history", headers=H)); assert len(hist) == 2 and hist[0]["removed"] == [top["skill"]] and hist[0]["version"] == 2
old = ok(c.get(f"/api/roadmap/history/{hist[1]['id']}", headers=H)); assert old["items"][0]["skill"] == top["skill"] and old["version"] == 1
assert top["skill"] in ok(c.put("/api/profile", headers=H, json=p))["skills"]            # a proved skill counts as owned
ok(c.get("/api/skill-tests/zzz-unknown-skill", headers=H), 404)
# new jobs arrive -> demand changes -> a new roadmap version is saved
con = main.db(); main.add_jobs(con, [{"id": 900 + i, "title": "Junior Python Backend Developer", "company": "NewCo", "skills": ["terraform", "python", "kubernetes"], "email": None,
    "apply_link": "https://x.example", "posted": "2026-10-13"} for i in range(8)], source="test"); con.close()
rm5 = ok(c.get("/api/roadmap", headers=H)); assert rm5["version"] == 3 and {"terraform", "kubernetes"} <= {i["skill"] for i in rm5["items"]}
print("6 roadmap versions:", [h["version"] for h in ok(c.get('/api/roadmap/history', headers=H))], "ok")

# ----- mock interview exam
opts = ok(c.get("/api/interview/options", headers=H)); assert len(opts["formats"]) == 4 and len(opts["categories"]) == 6
ok(c.post("/api/interviews", headers=H, json={}), 400)
ok(c.post("/api/interviews", headers=H, json={"job_id": em["id"], "format": "bogus"}), 400)
kinds = set()
for fmt in ("mixed", "hr", "technical", "rapid"):
    iv = ok(c.post("/api/interviews", headers=H, json={"job_id": em["id"], "format": fmt})); assert len(iv["questions"]) == bank.FORMATS[fmt]["count"]; kinds |= {q["kind"] for q in iv["questions"]}
assert kinds == {"behaviour", "role", "skill"}
iv = ok(c.post("/api/interviews", headers=H, json={"application_id": a1["application_id"], "format": "mixed"}))
qs = json.loads(main.db().execute("SELECT questions FROM interviews WHERE id=?", (iv["interview_id"],)).fetchone()["questions"])
weak = ok(c.post(f"/api/interviews/{iv['interview_id']}/submit", headers=H, json={"answers": [{"text": "um idk", "seconds": 6, "voice": True}] * len(qs)}))
print("7 weak score:", weak["overall"], weak["grade"]); assert not weak["passed"] and weak["plan"] and weak["evaluator"] == "rules"
ok(c.post(f"/api/interviews/{iv['interview_id']}/submit", headers=H, json={"answers": []}), 400)       # no double submit
iv2 = ok(c.post("/api/interviews", headers=H, json={"application_id": a1["application_id"], "format": "mixed"}))
qs2 = json.loads(main.db().execute("SELECT questions FROM interviews WHERE id=?", (iv2["interview_id"],)).fetchone()["questions"])
good = [{"text": "In my view the main ideas are " + ", ".join(q["k"]) + ". I would explain each with an example from my own project work and what I learned from it.", "seconds": 28, "voice": True} for q in qs2]
expr = {"frames": 120, "face": 0.97, "eye": 0.85, "steady": 0.9, "smile": 0.3, "tension": 0.05}
g = ok(c.post(f"/api/interviews/{iv2['interview_id']}/submit", headers=H, json={"answers": good, "expression": expr}))
print("  good score:", g["overall"], g["grade"], "breakdown", g["breakdown"], "improved:", g["improved"]); assert g["overall"] > weak["overall"] and g["improved"] and g["passed"] and g["expression"]["score"] > 80
bad_face = ok(c.post("/api/interviews", headers=H, json={"job_id": lk["id"], "format": "hr"}))
bf = ok(c.post(f"/api/interviews/{bad_face['interview_id']}/submit", headers=H, json={"answers": [{"text": ""}] * 8, "expression": {"frames": 50, "face": 0.4, "eye": 0.2, "steady": 0.3, "smile": 0.0, "tension": 0.6}}))
assert bf["overall"] < 30 and any("face" in n.lower() for n in bf["expression"]["notes"]) and any(x["area"] == "Unanswered" for x in bf["plan"])
hist_iv = ok(c.get("/api/interviews", headers=H)); assert len(hist_iv) == 3
rep = ok(c.get(f"/api/interviews/{iv2['interview_id']}", headers=H)); assert rep["overall"] == g["overall"]
print("8 interview exam ok")

# ----- hire -> fee
assert ok(c.get("/api/fees", headers=H)) == []
ok(c.patch(f"/api/applications/{a1['application_id']}", headers=H, json={"status": "hired"}))
f = ok(c.get("/api/fees", headers=H)); assert len(f) == 1 and f[0]["status"] == "due"
# ----- account page
acc = ok(c.get("/api/account", headers=H)); assert acc["sessions"] >= 1
ok(c.put("/api/account", headers=H, json={"name": "New Name", "email": acc["email"]}))
assert c.post("/api/account/password", headers=H, json={"current": "wrong", "new": "abcdef1"}).status_code == 400
assert c.post("/api/account/password", headers=H, json={"current": "secret1", "new": "abc"}).status_code == 400
ok(c.post("/api/account/password", headers=H, json={"current": "secret1", "new": "newpass99"}))
assert c.post("/api/login", json={"email": acc["email"], "password": "secret1"}).status_code == 401
assert c.post("/api/login", json={"email": acc["email"], "password": "newpass99"}).status_code == 200
assert c.post("/api/account/delete", headers=H, json={"password": "bad"}).status_code == 400
ok(c.post("/api/account/delete", headers=H, json={"password": "newpass99"}))
assert c.get("/api/account", headers=H).status_code == 401
print("9 account page ok")
print("ALL PASSED")
