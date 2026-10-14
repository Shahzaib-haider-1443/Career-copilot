import os, sys
import tempfile, glob
TEST_DB=os.path.join(tempfile.gettempdir(),"cc_test.db")
for f in glob.glob(TEST_DB+"*"): os.remove(f)      # start every test run with an empty database
os.environ["CC_DB"]=TEST_DB
sys.path.insert(0,"backend")
from fastapi.testclient import TestClient
import main
c=TestClient(main.app)
def ok(r,code=200):
    assert r.status_code==code,(r.status_code,r.text); return r.json()
t=ok(c.post("/api/register",json={"name":"Mehak Shafiq","email":"m@x.com","password":"secret1"}))["token"]
H={"Authorization":"Bearer "+t}
ok(c.post("/api/register",json={"name":"x","email":"m@x.com","password":"secret1"}),400)
ok(c.post("/api/login",json={"email":"m@x.com","password":"bad"}),401)
ok(c.get("/api/jobs"),401)
p={"full_name":"Mehak Shafiq","email":"m@x.com","phone":"0300","city":"Lahore","target":"python backend","degree":"BS Information Technology","institute":"PUCIT","grad_year":"2027",
   "skills":["Python","git","communication"],"projects":["Career Copilot: built a FastAPI service with PostgreSQL and Docker"],"experience":[],"certifications":[]}
r=ok(c.put("/api/profile",headers=H,json=p)); print("skills:",r["skills"]); assert "fastapi" in r["skills"] and "docker" in r["skills"]
cv=ok(c.get("/api/cv",headers=H))["html"]; assert "Mehak Shafiq" in cv and "Skills" in cv
jobs=ok(c.get("/api/jobs",headers=H)); print("top job:",jobs[0]["title"],jobs[0]["match"],"%"); assert len(jobs)==50 and jobs[0]["match"]>=jobs[-1]["match"]
cvj=ok(c.get("/api/cv?job_id=%d"%jobs[0]["id"],headers=H))["html"]; assert jobs[0]["title"] in cvj
rm=ok(c.get("/api/roadmap",headers=H)); print("roadmap:",[(i["skill"],i["asked_in_jobs"]) for i in rm["items"][:4]]); assert rm["items"]
em=next(j for j in jobs if j["email"]); lk=next(j for j in jobs if not j["email"])
a1=ok(c.post("/api/apply",headers=H,json={"job_id":em["id"]})); assert a1["method"]=="email" and os.path.exists(f"data/outbox/application_{a1['application_id']}.txt")
a2=ok(c.post("/api/apply",headers=H,json={"job_id":lk["id"]})); assert a2["method"]=="link" and a2["apply_link"]
ok(c.post("/api/apply",headers=H,json={"job_id":em["id"]}),400)
ok(c.post("/api/interviews",headers=H,json={"application_id":a1["application_id"]}),400)   # not in interview status yet
ok(c.patch(f"/api/applications/{a1['application_id']}",headers=H,json={"status":"interview"}))
iv=ok(c.post("/api/interviews",headers=H,json={"application_id":a1["application_id"]})); print("questions:",len(iv["questions"]))
bad=ok(c.post(f"/api/interviews/{iv['interview_id']}/submit",headers=H,json={"answers":["um idk"]*5})); print("weak score:",bad["overall"]); assert not bad["passed"]
kw={x["q"]:x["k"] for v in main.QUESTIONS.values() for x in v}
good_answers=["In my view, the main points are "+", ".join(kw[q])+", and I would explain each one with an example from my own project work." for q in iv["questions"]]
iv2=ok(c.post("/api/interviews",headers=H,json={"application_id":a1["application_id"]}))
assert iv2["questions"]==iv["questions"]
g=ok(c.post(f"/api/interviews/{iv2['interview_id']}/submit",headers=H,json={"answers":good_answers})); print("better score:",g["overall"],"improved:",g["improved"]); assert g["overall"]>bad["overall"] and g["improved"]
ok(c.get("/api/fees",headers=H)) ; assert ok(c.get("/api/fees",headers=H))==[]
ok(c.patch(f"/api/applications/{a1['application_id']}",headers=H,json={"status":"hired"}))
f=ok(c.get("/api/fees",headers=H)); assert len(f)==1 and f[0]["status"]=="due"
ok(c.patch(f"/api/applications/{a1['application_id']}",headers=H,json={"status":"bogus"}),400)
d=ok(c.get("/api/applications",headers=H)); print("counts:",d["counts"]); assert d["counts"]["hired"]==1 and d["counts"]["applied"]==1
print("ALL PASSED")
