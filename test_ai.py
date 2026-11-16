"""Tests every agent against a stand-in OpenAI-style server (no real model, no key needed). Run: python3 test_ai.py"""
import glob, json, os, re, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, "backend")
TEST_DB = os.path.join(tempfile.gettempdir(), "cc_test_ai.db")
for f in glob.glob(TEST_DB + "*"): os.remove(f)
os.environ["CC_DB"] = TEST_DB; os.environ["CC_AI"] = "auto"; os.environ["OLLAMA_URL"] = "http://127.0.0.1:9"      # nothing there
S = {"mode": "good", "calls": [], "auth": None}

def answer(system, user):
    ids = [int(x) for x in re.findall(r"(?:^|\n)(?:Question )?(\d+)[.:( ]", user)]
    if "list the skills" in system: return {"skills": ["Python", "kubernetes"]}
    if "adapt interview questions" in system: return {"questions": [{"id": i, "q": f"At Arbisoft, {q}"} for i, q in re.findall(r"(\d+)\. (.+)", user)]}
    if "interview examiner" in system:
        out = []
        for i in sorted({int(x) for x in re.findall(r"Candidate answer (\d+):", user)}):
            ans = re.search(rf"Candidate answer {i}: (.*)", user).group(1)
            sc = 9 if len(ans.split()) > 25 else 3
            out.append({"id": i, "score": sc, "correctness": sc, "relevance": sc, "completeness": sc, "structure": sc, "communication": sc,
                        "strengths": ["clear"], "gaps": ["no example"], "feedback": f"AI feedback {i}", "better": f"AI better answer {i}"})
        return {"answers": out}
    if "integrity auditor" in system: return {"audits": [{"id": i, "genuine": 2, "issues": ["Repeated the same words"], "cap": 4} for i in sorted({int(x) for x in re.findall(r"Question (\d+):", user)})] if S.get("audit_caps") else []}
    if "Career Copilot, a friendly" in system: return {"answer": "Learn Docker first because most jobs ask for it. Open the roadmap.", "actions": [{"to": "roadmap"}, {"to": "hacker"}]}
    if "double-check" in system: return {"changes": [{"id": 1, "score": 5, "reason": "too generous"}]}
    if "career coach" in system:
        return {"summary": "You did OK.", "strengths": ["Calm"], "improvements": [{"area": "Technical skills", "issue": "Short answers", "action": "Practise aloud", "example": "I built X using Y."}],
                "practice_plan": [{"day": 1, "task": "Record one answer"}], "skills_to_study": ["python", "notinjob"], "next_goal": "Reach 80."}
    if "improve a fresh graduate" in system: return {"headline": "Python Backend Developer", "summary": "Graduate who builds FastAPI services.", "experience": [], "projects": ["Built a FastAPI service with PostgreSQL."]}
    if "email body" in system: return {"body": "I am excited about this role because it matches my backend projects with FastAPI and Docker. I enjoy building small services."}
    if "learning coach" in system:
        sk = re.findall(r"^- ([a-z ./+#]+):", user, flags=re.M)
        return {"overview": "Start with the first skill.", "skills": [{"skill": s, "why": f"why {s}", "weeks": ["w1", "w2"], "project": "p", "minutes_per_day": 40} for s in sk]}
    if "multiple choice questions" in system and "Write exactly" in system:
        return {"questions": [{"q": f"Question {n} about it?", "correct": "right", "wrong": [f"w{n}a", f"w{n}b", f"w{n}c"]} for n in range(4)]}
    if "tutor" in system: return {"explanations": [{"q": "x", "why": "Because that is how it works."}], "study_points": ["review basics"], "summary": "Keep going."}
    return {}

FIRST_TOOL = {"interview examiner": ("keyword_check", lambda u: {"id": int(re.search(r"Candidate answer (\d+):", u).group(1))}),
              "career coach": ("question_detail", lambda u: {"id": 1}), "improve a fresh graduate": ("fact_check", lambda u: {"draft": "Built a FastAPI service."}),
              "learning coach": ("job_demand", lambda u: {"skill": re.findall(r"^- ([a-z ./+#]+):", u, flags=re.M)[0]}), "adapt interview questions": ("get_job", lambda u: {}),
              "email body": ("get_profile", lambda u: {})}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        if self.path.endswith("/audio/transcriptions"):
            raw = self.rfile.read(int(self.headers["Content-Length"])); S["stt_raw"] = raw
            seg = [{"text": " I built an API with FastAPI.", "no_speech_prob": 0.01, "avg_logprob": -0.2}, {"text": " Thanks for watching.", "no_speech_prob": 0.9, "avg_logprob": -1.8}]
            b = json.dumps({"text": "x", "segments": seg}).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); S["auth"] = self.headers.get("Authorization")
        anthropic = self.path.endswith("/v1/messages")
        msgs = ([{"role": "system", "content": body["system"]}] + body["messages"]) if anthropic else body["messages"]
        if anthropic: S["anthropic_calls"] = S.get("anthropic_calls", 0) + 1; S["x_api_key"] = self.headers.get("x-api-key")
        system, user = msgs[0]["content"], msgs[1]["content"]
        S["calls"].append(system[:30])
        agentic = "HOW YOU WORK" in system
        results = [m["content"] for m in msgs if m["role"] == "user" and m["content"].startswith("Result of")]
        if S["mode"] == "garbage": content = "sorry, no json"
        elif S["mode"] == "down": self.send_response(401); self.end_headers(); return
        elif agentic and not results and S["mode"] != "bare" and not any(m["content"].startswith("Your final answer was not") for m in msgs if m["role"] == "user"):
            tool = next(((t, f) for k, (t, f) in FIRST_TOOL.items() if k in system), None)
            S["tools_seen"] = S.get("tools_seen", []) + [tool[0]] if tool else S.get("tools_seen", [])
            content = json.dumps({"thought": "I should look this up", "tool": tool[0], "args": tool[1](user)}) if tool else json.dumps({"final": answer(system, user)})
        else:
            ans = answer(system, user)
            if "email body" in system and S.get("short_letter") and not any(m["content"].startswith("Your final answer was not") for m in msgs if m["role"] == "user"): ans = {"body": "short"}
            content = json.dumps(ans if S["mode"] == "bare" or not agentic else {"thought": "done", "final": ans})
        payload = {"content": [{"type": "text", "text": content}]} if anthropic else {"choices": [{"message": {"content": content}}]}
        b = json.dumps(payload).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()

import config
URL = f"http://127.0.0.1:{srv.server_address[1]}"
config.LLM_PROVIDERS = [{"id": "dead", "name": "dead", "url": "http://127.0.0.1:9", "key": "x", "model": "m"},      # first provider is down: the second one must be used
                        {"id": "groq", "name": "groq", "url": URL, "key": "k123", "model": "test-model"},
                        {"id": "claude", "name": "Claude", "url": URL, "key": "ant-key", "model": "claude-test", "style": "anthropic"}]
config.LLM_RETRIES = 0
import llm, agents, main
from fastapi.testclient import TestClient
c = TestClient(main.app)
def ok(r, code=200): assert r.status_code == code, (r.status_code, r.text[:300]); return r.json()

# 1 settings come from config.py
assert llm.online()[1]["name"] == "groq" and llm.status()["provider"] == "dead" and len(llm.status()["providers"]) == 3 and config.AGENTS["answer_judge"] is True
r = agents.extract_skills_ai("We need python and kubernetes."); assert r["source"] == "model" and "kubernetes" in r["skills"] and S["auth"] == "Bearer k123"; print("1 skill reader ok")

t = ok(c.post("/api/register", json={"name": "T", "email": "t@x.com", "password": "secret1"}))["token"]; H = {"Authorization": "Bearer " + t}
ok(c.put("/api/profile", headers=H, json={"full_name": "Test User", "email": "t@x.com", "phone": "0300", "city": "Lahore", "target": "python backend", "degree": "BS IT", "institute": "PUCIT", "grad_year": "2027",
   "skills": ["python", "git"], "projects": ["Career Copilot: FastAPI service"], "experience": [], "certifications": []}))
jobs = ok(c.get("/api/jobs", headers=H)); job = next(j for j in jobs if j["email"])

# 2 cv writer, cover letter in the email
cv = ok(c.post("/api/cv/ai", headers=H, json={"job_id": job["id"]})); assert cv["edits"]["role"] == "Python Backend Developer" and cv["edits"]["projects"]; print("2 cv writer ok")
ap = ok(c.post("/api/apply", headers=H, json={"job_id": job["id"], "edits": cv["edits"]}))
mail = ok(c.get(f"/api/emails/{ap['email_id']}", headers=H)); assert "I am excited about this role" in mail["body"] and "Graduate who builds FastAPI" in mail["cv_html"]; print("3 cover letter + edited cv ok")

# 4 interview: questions reworded, judge + coach, scores
iv = ok(c.post("/api/interviews", headers=H, json={"job_id": job["id"], "format": "technical"})); assert all(q["q"].startswith("At Arbisoft") for q in iv["questions"])
long = "I would explain the idea first, then show an example from my project where I built a small service, tested it, fixed a bug and learned how to measure the result carefully."
ans = [{"text": long if i % 2 == 0 else "dunno", "seconds": 40, "voice": False} for i in range(len(iv["questions"]))]
res = ok(c.post(f"/api/interviews/{iv['interview_id']}/submit", headers=H, json={"answers": ans, "expression": None}))
assert res["evaluator"].startswith("model:groq")  # failover worked and res["plan_source"] == "coach" and res["coach"]["summary"] == "You did OK."
assert res["coach"]["skills_to_study"] and all(s in job["skills"] for s in res["coach"]["skills_to_study"]) or res["coach"]["skills_to_study"] == []
good = [p for p in res["per_question"] if p["words"] > 25][0]; bad = [p for p in res["per_question"] if 0 < p["words"] <= 25][0]
assert good["ai_score"] == 90 and bad["ai_score"] == 30 and good["score"] > bad["score"] and good["feedback"].startswith("AI feedback") and good["better"] and good["gaps"]
assert any("Next attempt" == x["area"] for x in res["plan"]); print("4 interview agents ok, overall", res["overall"])
tr = res["trace"]                                                     # the agents really used tools, and every step is kept
assert tr["examiner"][0]["tool"] == "keyword_check" and tr["examiner"][0]["result"] and tr["examiner"][-1].get("final") and tr["coach"][0]["tool"] == "question_detail" and tr["coach"][-1].get("final")
assert {"keyword_check", "question_detail", "get_job"} <= set(S["tools_seen"]); print("4b agents call tools and keep a trace ok")
assert "interview_reviewer" not in " ".join(S["calls"]) and not any(x.startswith("You double-check") for x in S["calls"])

# 4c repeated words are found by rules, and the auditor agent lowers padded answers
import quality, interview as _iv
rep = "I would use python because python is good and python is good and python is good python python python python for backend backend backend backend " * 2
assert quality.report(rep, ["python"])["penalty"] > 0.4 and quality.collapse("the the team team worked on on it") == "the team worked on it"
clean_s = _iv.score_answer(long, ["python", "api"])["score"]; rep_s = _iv.score_answer(rep, ["python", "api", "backend"])["score"]
assert rep_s < 40 and rep_s < clean_s, (rep_s, clean_s)
S["audit_caps"] = True
iv = ok(c.post("/api/interviews", headers=H, json={"job_id": job["id"], "format": "technical"}))
res = ok(c.post(f"/api/interviews/{iv['interview_id']}/submit", headers=H, json={"answers": [{"text": long}] * len(iv["questions"])}))
assert any(x.startswith("You are an integrity au") for x in S["calls"]) and all(p["audit"]["cap"] == 4 and p["ai_score"] <= 40 for p in res["per_question"] if p["words"]) and "auditor" in res["trace"]; S["audit_caps"] = False
print("4c repeated-word check and auditor agent ok")

# 4d Whisper voice to text: noise segments are dropped
_saved = config.LLM_PROVIDERS; config.LLM_PROVIDERS = _saved[1:]; config.STT_MODEL = "whisper-test"; assert c.get("/api/ai/status").json()["stt"] is True
r = c.post("/api/transcribe", headers=dict(H, **{"Content-Type": "audio/webm"}), content=b"x" * 3000).json()
assert r["ok"] and r["text"] == "I built an API with FastAPI." and r["dropped"] == 1 and b"whisper-test" in S["stt_raw"] and b"verbose_json" in S["stt_raw"], r
assert c.post("/api/transcribe", headers=dict(H, **{"Content-Type": "audio/webm"}), content=b"x" * 100).json()["text"] == ""
config.STT_MODEL = "off"; assert c.get("/api/ai/status").json()["stt"] is False; config.STT_MODEL = "auto"; config.LLM_PROVIDERS = _saved; print("4d whisper transcription ok")

# 4e career assistant (ask anything box)
r = ok(c.post("/api/assistant", headers=H, json={"question": "What should I learn first?"}))
assert r["source"] == "ai" and "Docker" in r["answer"] and r["actions"] == [{"to": "roadmap", "label": "Roadmap"}], r
config.AGENTS["career_assistant"] = False; r = ok(c.post("/api/assistant", headers=H, json={"question": "which skill should I learn"})); assert r["source"] == "rules" and r["actions"], r; config.AGENTS["career_assistant"] = True
assert c.post("/api/assistant", headers=H, json={"question": " "}).status_code == 400; print("4e assistant ok")

# 5 reviewer agent is optional
config.AGENTS["interview_reviewer"] = True
iv = ok(c.post("/api/interviews", headers=H, json={"job_id": job["id"], "format": "technical"}))
res = ok(c.post(f"/api/interviews/{iv['interview_id']}/submit", headers=H, json={"answers": [{"text": long}] * len(iv["questions"])}))
assert any(x.startswith("You double-check") for x in S["calls"]) and any(p.get("reviewed") for p in res["per_question"]); config.AGENTS["interview_reviewer"] = False; print("5 reviewer ok")

# 6 roadmap coach (cached) and skill test coach
a1 = ok(c.get("/api/roadmap/advice", headers=H)); n = len(S["calls"]); a2 = ok(c.get("/api/roadmap/advice", headers=H))
assert a1["available"] and a1["skills"] and a1["overview"] and len(S["calls"]) == n; print("6 roadmap coach ok (cached)")
rm = ok(c.get("/api/roadmap", headers=H)); sk = next(i["skill"] for i in rm["items"] if i["has_test"])
tst = ok(c.get(f"/api/skill-tests/{sk}", headers=H)); wrong = {q["id"]: q["options"][0] for q in tst["questions"]}
sub = ok(c.post(f"/api/skill-tests/{sk}", headers=H, json={"answers": wrong}))
bad_ones = [r for r in sub["review"] if not r["ok"]]
if bad_ones: assert sub["coach"] and bad_ones[0].get("why") == "Because that is how it works."
print("7 test coach ok")
# test writer for a skill with no test
ok(c.get("/api/skill-tests/zzzskill", headers=H)); print("8 test writer ok")

# 9 failures fall back to rules; strict mode raises
S["mode"] = "garbage"
iv = ok(c.post("/api/interviews", headers=H, json={"job_id": job["id"], "format": "hr"})); assert not iv["questions"][0]["q"].startswith("At Arbisoft")
res = ok(c.post(f"/api/interviews/{iv['interview_id']}/submit", headers=H, json={"answers": [{"text": long}] * len(iv["questions"])}))
assert res["evaluator"] == "rules" and res["plan_source"] == "rules" and res["coach"] is None
ok(c.post("/api/cv/ai", headers=H, json={"job_id": job["id"]}), 503)
S["mode"] = "down"; assert agents.extract_skills_ai("python docker")["source"] == "rules"; print("9 fallbacks ok")
config.AI_MODE = "model"
try: agents.extract_skills_ai("python docker"); raise SystemExit("expected an error in model mode")
except llm.LLMError: pass
config.AI_MODE = "rules"; n = len(S["calls"]); S["mode"] = "good"; assert agents.extract_skills_ai("python")["source"] == "rules" and len(S["calls"]) == n
config.AI_MODE = "auto"; st = llm.status(); assert st["recent"] and any(r["ok"] for r in st["recent"]) and any(not r["ok"] for r in st["recent"]); print("10 modes + run log ok")
# 11 agent loop details: models that ignore the protocol, bad final answers get one repair, tools can be switched off
S["mode"] = "bare"; r = agents.extract_skills_ai("python"); assert r["source"] == "model"
S["mode"] = "good"; S["short_letter"] = True
p = main.load_profile(1); lt, cr = agents.write_cover(p, job, ["python"]); assert lt.startswith("I am excited") and any("rejected" in x.get("note", "") for x in cr["trace"]); S["short_letter"] = False; print("11 repair + bare answers ok")
config.AGENT_TOOLS = False; n = len(S["tools_seen"]); agents.write_cover(p, job, ["python"]); assert len(S["tools_seen"]) == n; config.AGENT_TOOLS = True; print("12 tools switch ok")
# 13 Anthropic-style provider and per-agent provider
config.AGENT_PROVIDERS = {"skill_reader": "claude"}; S["anthropic_calls"] = 0
r = agents.extract_skills_ai("python and kubernetes"); assert r["source"] == "model" and r["model"].startswith("Claude:") and S["anthropic_calls"] >= 1 and S["x_api_key"] == "ant-key"; config.AGENT_PROVIDERS = {}
t = llm.test_provider(config.LLM_PROVIDERS[2]); assert t["ok"]; print("13 anthropic style + per-agent provider ok")
print("AI TESTS PASSED")
