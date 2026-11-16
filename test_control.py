"""Tests the Control Center app: providers, settings, prompts, start/stop/restart of the website, backup. Run: python3 test_control.py"""
import json, os, re, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
tmp = tempfile.mkdtemp()
ENV = dict(os.environ, CC_SETTINGS=f"{tmp}/settings.json", CC_DB=f"{tmp}/app.db", CC_CONTROL_PORT="8731")
for k in [k for k in ENV if k.startswith("CC_LLM")]: ENV.pop(k)

class H(BaseHTTPRequestHandler):                      # stand-in AI provider
    def log_message(self, *a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        ok = self.headers.get("Authorization") == "Bearer goodkey"
        b = json.dumps({"choices": [{"message": {"content": '{"ok": true}'}}]} if ok else {"error": "bad"}).encode()
        self.send_response(200 if ok else 401); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
srv = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); FAKE = f"http://127.0.0.1:{srv.server_address[1]}"

p = subprocess.Popen([sys.executable, "control.py", "--no-browser"], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
BASE = "http://localhost:8731"
for _ in range(40):
    try: page = urllib.request.urlopen(BASE, timeout=1).read().decode(); break
    except Exception: time.sleep(0.25)
TOKEN = re.search(r'TOKEN="([0-9a-f]+)"', page).group(1)
def call(path, body=None, token=TOKEN, host=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers={"X-Token": token, "Content-Type": "application/json", **({"Host": host} if host else {})})
    try: return json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
    except urllib.error.HTTPError as e: return {"_status": e.code, **json.loads(e.read().decode() or "{}")}
try:
    # security
    assert call("/api/state", token="wrong")["_status"] == 403 and call("/api/state", host="evil.com")["_status"] == 403; print("1 token + host check ok")
    st = call("/api/state"); assert not st["server"]["running"] and st["uses_rules"] and len(st["settings"]) > 40 and len(st["prompts"]) >= 9
    # providers
    assert call("/api/providers", {"action": "add", "name": "X"})["ok"] is False
    assert call("/api/providers", {"action": "add", "name": "Bad", "url": FAKE, "model": "m", "key": "wrongkey"})["ok"]
    assert call("/api/providers", {"action": "add", "name": "Good", "url": FAKE, "model": "m", "key": "goodkey"})["ok"]
    ps = call("/api/state")["providers"]; assert [x["name"] for x in ps] == ["Bad", "Good"] and ps[1]["key_hint"] == "…" + "dkey" and "key" not in ps[0]
    assert call("/api/providers", {"action": "test", "id": ps[0]["id"]})["result"]["ok"] is False
    t = call("/api/providers", {"action": "test", "id": ps[1]["id"]})["result"]; assert t["ok"] and t["ms"] >= 0
    call("/api/providers", {"action": "move", "id": ps[1]["id"], "dir": "up"}); assert [x["name"] for x in call("/api/state")["providers"]] == ["Good", "Bad"]
    call("/api/providers", {"action": "toggle", "id": ps[0]["id"]}); call("/api/providers", {"action": "delete", "id": ps[0]["id"]}); assert len(call("/api/state")["providers"]) == 1
    assert json.load(open(ENV["CC_SETTINGS"], encoding="utf-8"))["providers"][0]["key"] == "goodkey"; print("2 providers add/test/move/toggle/delete ok")
    # any AI (style), per-agent provider, fonts
    gid = call("/api/state")["providers"][0]["id"]
    assert call("/api/providers", {"action": "add", "name": "Claude", "url": FAKE, "model": "c", "key": "k", "style": "anthropic"})["ok"]
    assert [x for x in call("/api/state")["providers"] if x["name"] == "Claude"][0]["style"] == "anthropic"
    assert call("/api/agent-provider", {"agent": "answer_judge", "provider": gid})["ok"] and call("/api/state")["agent_providers"]["answer_judge"] == gid
    assert not call("/api/agent-provider", {"agent": "nope", "provider": gid})["ok"] and not call("/api/agent-provider", {"agent": "answer_judge", "provider": "zzz"})["ok"]
    assert call("/api/agent-provider", {"agent": "answer_judge", "provider": ""})["ok"] and "answer_judge" not in call("/api/state")["agent_providers"]
    cid = [x for x in call("/api/state")["providers"] if x["name"] == "Claude"][0]["id"]; call("/api/providers", {"action": "delete", "id": cid})
    assert urllib.request.urlopen(BASE + "/fonts/dm-sans-latin-opsz-normal.woff2").status == 200
    try: urllib.request.urlopen(BASE + "/fonts/../../control.py"); assert False
    except urllib.error.HTTPError as e: assert e.code == 404
    assert "answer_judge" in call("/api/state")["tools"]; print("2b style, agent provider, fonts ok")
    # settings
    r = call("/api/settings", {"values": {"CC_PASS_MARK": "60", "CC_AI_WEIGHT": "0.5", "CC_AGENT_ANSWER_JUDGE": False, "CC_PORT": 8741}}); assert r["ok"] and not r["warnings"]
    r = call("/api/settings", {"values": {"CC_AI_WEIGHT": "7"}}); assert not r["ok"] and "between 0 and 1" in r["errors"][0]
    r = call("/api/settings", {"values": {"CC_PASS_MARK": "abc"}}); assert not r["ok"]
    r = call("/api/settings", {"values": {"CC_W_ANSWERS": 0.9}}); assert r["ok"] and r["warnings"] and "add up" in r["warnings"][0]
    r = call("/api/settings", {"values": {"CC_FORMATS": "{not json"}}); assert not r["ok"]
    r = call("/api/settings", {"values": {"CC_FORMATS": json.dumps({"quick": {"name": "Quick", "desc": "", "count": 3, "secs": 30}})}}); assert r["ok"]
    sv = {s["key"]: s for s in call("/api/state")["settings"]}; assert sv["CC_PASS_MARK"]["value"] == 60 and sv["CC_PASS_MARK"]["source"] == "panel" and sv["CC_AGENT_ANSWER_JUDGE"]["value"] is False
    call("/api/settings", {"values": {}, "reset": ["CC_W_ANSWERS", "CC_FORMATS"]}); sv = {s["key"]: s for s in call("/api/state")["settings"]}; assert sv["CC_W_ANSWERS"]["source"] == "default" and "mixed" in sv["CC_FORMATS"]["value"]
    call("/api/settings", {"values": {"CC_SMTP_PASS": "secret123"}}); sv = {s["key"]: s for s in call("/api/state")["settings"]}; assert sv["CC_SMTP_PASS"]["value"] == "" and sv["CC_SMTP_PASS"]["has_value"]
    call("/api/settings", {"values": {"CC_SMTP_PASS": ""}}); assert json.load(open(ENV["CC_SETTINGS"], encoding="utf-8"))["values"]["CC_SMTP_PASS"] == "secret123"; print("3 settings save/validate/reset/secret ok")
    # prompts
    pn = call("/api/state")["prompts"][0]["name"]
    assert not call("/api/prompts", {"name": pn, "text": "broken {oops}"})["ok"]
    assert call("/api/prompts", {"name": "COACH_X", "text": "x"})["ok"] is False
    assert call("/api/prompts", {"name": pn, "text": "Custom instruction. Answer JSON only: {{\"skills\": []}} {catalog}"})["ok"]
    assert [x for x in call("/api/state")["prompts"] if x["name"] == pn][0]["overridden"]
    # the website picks up everything after a restart
    msg = call("/api/server", {"action": "start"}); assert msg["running"], msg
    base = "http://127.0.0.1:8741"; ai = json.loads(urllib.request.urlopen(base + "/api/ai/status").read()); assert ai["agents"]["answer_judge"] is False and ai["providers"][0]["name"] == "Good" and ai["provider"] == "Good"
    assert call("/api/server", {"action": "start"})["message"].startswith("The website is already running")
    assert urllib.request.urlopen(base + "/").status == 200 and any("Uvicorn running" in l for l in call("/api/logs")["lines"]); print("4 start ok, settings + provider applied, logs ok")
    call("/api/settings", {"values": {"CC_AGENT_ANSWER_JUDGE": True}}); call("/api/server", {"action": "restart"})
    assert json.loads(urllib.request.urlopen(base + "/api/ai/status").read())["agents"]["answer_judge"] is True; print("5 restart applies new settings ok")
    # database
    urllib.request.urlopen(urllib.request.Request(base + "/api/register", data=json.dumps({"name": "A", "email": "a@a.com", "password": "secret1"}).encode(), headers={"Content-Type": "application/json"}))
    assert call("/api/db", {"action": "backup"})["ok"] and call("/api/state")["db"]["backups"]
    assert not call("/api/db", {"action": "reset", "confirm": "DELETE"})["ok"]            # refused while running
    assert call("/api/email-test", {"to": "a@a.com"})["ok"] is False
    call("/api/settings", {"values": {"CC_SMTP_HOST": "127.0.0.1", "CC_SMTP_PORT": 9}}); assert "error" in call("/api/email-test", {"to": "a@a.com"})
    call("/api/server", {"action": "stop"}); time.sleep(0.5); assert not call("/api/state")["server"]["running"]
    assert not call("/api/db", {"action": "reset", "confirm": "no"})["ok"] and call("/api/db", {"action": "reset", "confirm": "DELETE"})["ok"] and not call("/api/state")["db"]["exists"]; print("6 database + email + stop ok")
    print("CONTROL TESTS PASSED")
finally:
    try: call("/api/server", {"action": "stop"})
    except Exception: pass
    p.terminate()
