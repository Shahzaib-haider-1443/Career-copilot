"""Career Copilot Control Center.
A small app on your own computer that manages everything without editing code: start and stop the website, add and remove
AI providers (and test them), change every setting and scoring number, edit the AI prompts, set up email, back up the database
and run the tests.

Run:   python3 control.py        (or double-click "Start Career Copilot.command" on a Mac)
Uses only Python's standard library. It listens on this computer only (127.0.0.1)."""
import atexit
import collections
import json
import os
import secrets
import shutil
import signal
import smtplib
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
import config  # noqa: E402
import llm  # noqa: E402
import prompts  # noqa: E402

CONTROL_PORT = int(os.environ.get("CC_CONTROL_PORT", "8700"))
TOKEN = secrets.token_hex(16)                 # the page must send this; other websites cannot guess it
LOGS = collections.deque(maxlen=1500)
PROC = {"p": None, "started": 0.0, "port": config.PORT}


def log(line):
    LOGS.append(time.strftime("%H:%M:%S ") + line.rstrip())


# ---------- the website process ----------
def port_open(port):
    with socket.socket() as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def running():
    p = PROC["p"]
    return p is not None and p.poll() is None


def _pump(p):
    for line in p.stdout:
        log(line.decode(errors="replace"))
    log(f"[server stopped, exit code {p.wait()}]")


def start_server():
    if running():
        return "The website is already running."
    config.STORE = config.read_store()
    port = config.value("CC_PORT")
    if port_open(port):
        return f"Port {port} is already in use by another program. Stop it or change the port in the Server settings."
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")        # Windows: read and write files as UTF-8
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)], cwd=BACKEND, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    PROC.update(p=p, started=time.time(), port=port)
    threading.Thread(target=_pump, args=(p,), daemon=True).start()
    for _ in range(60):                      # wait until it answers
        if p.poll() is not None:
            return "The website stopped right after starting. Read the log below (maybe run 'Install requirements')."
        if port_open(port):
            return f"Running at http://localhost:{port}"
        time.sleep(0.25)
    return "Started, but it is slow to answer. Check the log."


def stop_server():
    p = PROC["p"]
    if not running():
        return "The website is not running."
    p.terminate()
    try:
        p.wait(8)
    except subprocess.TimeoutExpired:
        p.kill()
    return "Stopped."


atexit.register(lambda: running() and stop_server())


# ---------- settings ----------
def refresh():
    config.STORE = config.read_store()


def settings_view():
    refresh()
    vals = config.STORE.get("values", {})
    out = []
    for key, group, label, kind, default, hint in config.SCHEMA:
        cur = config.value(key)
        src = "panel" if vals.get(key) not in (None, "") else "env" if os.environ.get(key) not in (None, "") else "default"
        shown = cur if kind != "secret" else ""
        out.append({"key": key, "group": group, "label": label, "type": kind, "default": default, "hint": hint, "value": shown, "source": src,
                    "has_value": bool(cur) if kind == "secret" else None})
    return out


def validate(values):
    """Returns (clean values, errors, warnings)."""
    clean, errors, warnings = {}, [], []
    for key, raw in values.items():
        if key not in config.SCHEMA_BY_KEY:
            errors.append(f"Unknown setting {key}")
            continue
        _, _, label, kind, default, _ = config.SCHEMA_BY_KEY[key]
        kind = kind.split(":")[0]
        try:
            v = config._cast(kind, raw)
        except (ValueError, TypeError):
            errors.append(f"{label}: '{raw}' is not a valid {kind}")
            continue
        if kind in ("int", "float") and isinstance(v, (int, float)) and v < 0:
            errors.append(f"{label} cannot be negative")
            continue
        if key == "CC_AI" and v not in ("auto", "rules", "model"):
            errors.append("AI mode must be auto, rules or model")
            continue
        if key in ("CC_AI_WEIGHT", "CC_TEST_PASS_RATIO") and not 0 <= v <= 1:
            errors.append(f"{label} must be between 0 and 1")
            continue
        if key == "CC_PASS_MARK" and not 1 <= v <= 100:
            errors.append("Pass mark must be between 1 and 100")
            continue
        if key == "CC_PORT" and not 1024 <= v <= 65535:
            errors.append("Port must be between 1024 and 65535")
            continue
        if key == "CC_FORMATS":
            ok = isinstance(v, dict) and v and all(isinstance(f, dict) and {"name", "count", "secs"} <= set(f) and int(f["count"]) > 0 and int(f["secs"]) > 0 for f in v.values())
            if not ok:
                errors.append("Interview formats must be a JSON object: id -> {name, desc, count, secs}")
                continue
        if key == "CC_CATEGORIES" and not (isinstance(v, dict) and v and all(isinstance(x, str) for x in v.values())):
            errors.append("Job types must be a JSON object: id -> name")
            continue
        clean[key] = v
    merged = {k: clean.get(k, config.value(k)) for k in config.SCHEMA_BY_KEY}
    for names, label in ((("CC_W_RULE_CONTENT", "CC_W_RULE_LENGTH", "CC_W_RULE_CLARITY"), "Rule score weights"),
                         (("CC_W_ANSWERS", "CC_W_DELIVERY", "CC_W_EXPRESSION"), "Overall weights (with camera)"),
                         (("CC_W_ANSWERS_NC", "CC_W_DELIVERY_NC"), "Overall weights (no camera)")):
        if abs(sum(merged[n] for n in names) - 1) > 0.01:
            warnings.append(f"{label} add up to {round(sum(merged[n] for n in names), 2)}, not 1. Scores can go above 100 or never reach it.")
    if merged["CC_PACE_LOW"] >= merged["CC_PACE_HIGH"]:
        warnings.append("Good speaking speed 'from' should be lower than 'to'.")
    return clean, errors, warnings


def save_settings(values, reset):
    store = config.read_store()
    vals = store.setdefault("values", {})
    clean, errors, warnings = validate(values)
    if errors:
        return {"ok": False, "errors": errors}
    for k, v in clean.items():
        if config.SCHEMA_BY_KEY[k][3] == "secret" and v == "":
            continue                                    # an empty secret box means "keep the saved one"
        vals[k] = v
    for k in reset:
        vals.pop(k, None)
    config.write_store(store)
    return {"ok": True, "warnings": warnings}


# ---------- providers ----------
def providers_view():
    refresh()
    out = []
    for p in config.STORE.get("providers", []):
        out.append({"id": p["id"], "name": p.get("name", ""), "url": p.get("url", ""), "model": p.get("model", ""), "enabled": p.get("enabled", True), "style": p.get("style", "openai"),
                    "key_hint": ("…" + p["key"][-4:]) if p.get("key") else ""})
    env_p = [p for p in config.providers() if p["id"] not in {x["id"] for x in config.STORE.get("providers", [])}]
    return out, [{"name": p["name"], "model": p["model"], "url": p["url"]} for p in env_p]


def provider_action(d):
    store = config.read_store()
    lst = store.setdefault("providers", [])
    act = d.get("action")
    find = lambda pid: next((p for p in lst if p["id"] == pid), None)
    if act == "add":
        name, url, model, key = (d.get(k, "").strip() for k in ("name", "url", "model", "key"))
        if not (name and url and model and key):
            return {"ok": False, "error": "Name, address, model and key are all needed."}
        if not url.startswith("http"):
            return {"ok": False, "error": "The address must start with http:// or https://"}
        style = d.get("style") if d.get("style") in ("openai", "anthropic") else "openai"
        lst.append({"id": f"{name.lower().replace(' ', '-')}-{secrets.token_hex(2)}", "name": name, "url": url.rstrip("/"), "model": model, "key": key, "enabled": True, "style": style})
    elif act == "update":
        p = find(d.get("id"))
        if not p:
            return {"ok": False, "error": "Provider not found"}
        for k in ("name", "url", "model"):
            if d.get(k, "").strip():
                p[k] = d[k].strip().rstrip("/") if k == "url" else d[k].strip()
        if d.get("key", "").strip():
            p["key"] = d["key"].strip()
        if d.get("style") in ("openai", "anthropic"):
            p["style"] = d["style"]
    elif act == "delete":
        lst[:] = [p for p in lst if p["id"] != d.get("id")]
        ap = store.get("agent_providers", {})
        for k in [k for k, v in ap.items() if v == d.get("id")]:
            ap.pop(k)
    elif act == "toggle":
        p = find(d.get("id"))
        if p:
            p["enabled"] = not p.get("enabled", True)
    elif act == "move":
        i = next((n for n, p in enumerate(lst) if p["id"] == d.get("id")), None)
        j = i + (-1 if d.get("dir") == "up" else 1) if i is not None else None
        if i is not None and 0 <= j < len(lst):
            lst[i], lst[j] = lst[j], lst[i]
    elif act == "test":
        p = find(d.get("id")) if d.get("id") else {"name": d.get("name", "test"), "url": d.get("url", "").rstrip("/"), "model": d.get("model", ""), "key": d.get("key", ""), "style": d.get("style", "openai")}
        if not p or not (p.get("url") and p.get("model") and p.get("key")):
            return {"ok": False, "error": "Address, model and key are needed to test."}
        return {"ok": True, "result": llm.test_provider(p)}
    else:
        return {"ok": False, "error": "Unknown action"}
    config.write_store(store)
    return {"ok": True}


def set_agent_provider(d):
    store = config.read_store()
    ap = store.setdefault("agent_providers", {})
    if d.get("agent") not in [k for k, _, _ in config.AGENT_LIST]:
        return {"ok": False, "error": "Unknown agent"}
    if d.get("provider"):
        if d["provider"] not in [p["id"] for p in store.get("providers", [])]:
            return {"ok": False, "error": "Unknown provider"}
        ap[d["agent"]] = d["provider"]
    else:
        ap.pop(d["agent"], None)
    config.write_store(store)
    return {"ok": True}


# ---------- prompts ----------
def prompts_view():
    refresh()
    over = config.STORE.get("prompts", {})
    return [{"name": k, "default": v, "text": over.get(k) or v, "overridden": bool(over.get(k))} for k, v in prompts.DEFAULTS.items()]


def save_prompt(d):
    name, text = d.get("name"), d.get("text", "")
    if name not in prompts.DEFAULTS:
        return {"ok": False, "error": "Unknown prompt"}
    store = config.read_store()
    over = store.setdefault("prompts", {})
    if d.get("reset") or text.strip() == prompts.DEFAULTS[name].strip():
        over.pop(name, None)
    else:
        try:
            text.format(catalog="x", n=4)
        except (KeyError, IndexError, ValueError) as e:
            return {"ok": False, "error": f"The text has a curly bracket problem near {e}. Use {{{{ and }}}} for a literal bracket, and only {{catalog}} or {{n}} as variables."}
        over[name] = text
    config.write_store(store)
    return {"ok": True}


# ---------- email, database, tests ----------
def email_test(to):
    refresh()
    host, port = config.value("CC_SMTP_HOST"), config.value("CC_SMTP_PORT")
    user, pw = config.value("CC_SMTP_USER"), config.value("CC_SMTP_PASS")
    sender = config.value("CC_SMTP_FROM") or user
    if not host:
        return {"ok": False, "error": "No mail server is set. Fill in the mail server first and save."}
    try:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = sender, to, "Career Copilot test email"
        m.set_content("This is a test email from the Career Copilot Control Center. Your mail settings work.")
        cls = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP
        with cls(host, port, timeout=20) as s:
            if cls is smtplib.SMTP and config.value("CC_SMTP_TLS"):
                s.starttls()
            if user:
                s.login(user, pw)
            s.send_message(m)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


def db_info():
    f = Path(config.DB_PATH)
    backups = sorted((ROOT / "data" / "backups").glob("*.db"), reverse=True) if (ROOT / "data" / "backups").exists() else []
    return {"exists": f.exists(), "size": f.stat().st_size if f.exists() else 0, "path": str(f), "backups": [b.name for b in backups[:10]]}


def db_action(d):
    f = Path(config.DB_PATH)
    if d.get("action") == "backup":
        if not f.exists():
            return {"ok": False, "error": "There is no database yet."}
        (ROOT / "data" / "backups").mkdir(exist_ok=True)
        import sqlite3
        dest = ROOT / "data" / "backups" / time.strftime("app-%Y%m%d-%H%M%S.db")
        src = sqlite3.connect(str(f))
        dst = sqlite3.connect(str(dest))
        with dst:
            src.backup(dst)                      # safe even while the website is running
        src.close()
        dst.close()
        return {"ok": True, "file": dest.name}
    if d.get("action") == "reset":
        if running():
            return {"ok": False, "error": "Stop the website first."}
        if d.get("confirm") != "DELETE":
            return {"ok": False, "error": "Type DELETE to confirm."}
        for g in (f, Path(str(f) + "-wal"), Path(str(f) + "-shm")):
            g.unlink(missing_ok=True)
        return {"ok": True}
    return {"ok": False, "error": "Unknown action"}


def run_job(name):
    cmds = {"flow": [sys.executable, "test_flow.py"], "ai": [sys.executable, "test_ai.py"],
            "install": [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]}
    if name not in cmds:
        return {"ok": False, "output": "Unknown job"}
    try:
        r = subprocess.run(cmds[name], cwd=ROOT, capture_output=True, text=True, timeout=240, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONUTF8="1"))
        return {"ok": r.returncode == 0, "output": (r.stdout + r.stderr)[-6000:]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "output": "Timed out after 240 seconds."}


def ai_recent():
    if not running():
        return None
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PROC['port']}/api/ai/status", timeout=2) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


AGENT_TOOLS_MAP = {        # the tools each agent may call (the real definitions are in backend/agents/)
    "question_writer": ["get_job", "skill_notes"], "answer_judge": ["keyword_check", "previous_attempts"], "interview_reviewer": ["rule_score"],
    "interview_coach": ["question_detail", "attempt_history", "skill_status", "expression_detail"], "cv_writer": ["get_job", "ats_check", "fact_check"],
    "cover_letter": ["get_job", "get_profile"], "roadmap_coach": ["job_demand", "user_skills", "test_status"],
    "answer_auditor": ["repetition_report", "keyword_check"], "career_assistant": ["my_profile", "top_jobs", "my_roadmap", "my_applications", "interview_history"],
}


def state():
    refresh()
    prov, env_prov = providers_view()
    return {"server": {"running": running(), "port": PROC["port"] if running() else config.value("CC_PORT"), "uptime": round(time.time() - PROC["started"]) if running() else 0,
                       "external": (not running()) and port_open(config.value("CC_PORT"))},
            "agent_providers": config.STORE.get("agent_providers", {}), "settings": settings_view(), "providers": prov, "env_providers": env_prov, "presets": config.PRESETS, "prompts": prompts_view(),
            "db": db_info(), "ai": ai_recent(), "agents": [{"key": k, "label": l, "hint": h} for k, l, h in config.AGENT_LIST], "tools": AGENT_TOOLS_MAP,
            "uses_rules": not (prov or env_prov)}


# ---------- web ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _ok_host(self):
        return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")      # blocks DNS rebinding

    def do_GET(self):
        if not self._ok_host():
            return self._json({"error": "bad host"}, 403)
        if self.path.split("?")[0] == "/":
            html = (ROOT / "control_ui.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            return self.wfile.write(html)
        if self.path.startswith("/brand/"):                 # the logo files only
            f = ROOT / "frontend" / "brand" / Path(self.path.split("?")[0]).name
            if f.suffix in (".svg", ".png") and f.is_file():
                data = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml" if f.suffix == ".svg" else "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return self.wfile.write(data)
        if self.path.startswith("/fonts/"):                 # only the bundled font files, nothing else on disk
            f = ROOT / "frontend" / "vendor" / "fonts" / Path(self.path.split("?")[0]).name
            if f.suffix == ".woff2" and f.is_file():
                data = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "font/woff2")
                self.send_header("Cache-Control", "max-age=86400")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return self.wfile.write(data)
            return self._json({"error": "not found"}, 404)
        if self.headers.get("X-Token") != TOKEN:
            return self._json({"error": "bad token"}, 403)
        if self.path.startswith("/api/state"):
            return self._json(state())
        if self.path.startswith("/api/logs"):
            return self._json({"lines": list(LOGS)[-300:], "running": running()})
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        if not self._ok_host() or self.headers.get("X-Token") != TOKEN:
            return self._json({"error": "bad token"}, 403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 2))
        except ValueError:
            return self._json({"error": "bad json"}, 400)
        p = self.path
        try:
            if p == "/api/server":
                a = d.get("action")
                msg = start_server() if a == "start" else stop_server() if a == "stop" else (stop_server(), start_server())[1] if a == "restart" else "Unknown action"
                return self._json({"message": msg, "running": running()})
            if p == "/api/settings":
                return self._json(save_settings(d.get("values", {}), d.get("reset", [])))
            if p == "/api/providers":
                return self._json(provider_action(d))
            if p == "/api/agent-provider":
                return self._json(set_agent_provider(d))
            if p == "/api/prompts":
                return self._json(save_prompt(d))
            if p == "/api/email-test":
                return self._json(email_test(d.get("to", "")))
            if p == "/api/db":
                return self._json(db_action(d))
            if p == "/api/job":
                return self._json(run_job(d.get("name")))
        except Exception as e:                      # never crash the panel
            return self._json({"ok": False, "error": f"{type(e).__name__}: {e}"}, 500)
        self._json({"error": "not found"}, 404)


def main():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", CONTROL_PORT), Handler)
    except OSError:
        print(f"Port {CONTROL_PORT} is busy. The Control Center may already be open at http://localhost:{CONTROL_PORT}")
        return
    url = f"http://localhost:{CONTROL_PORT}"
    print(f"Career Copilot Control Center: {url}\nPress Ctrl+C here to close it (this also stops the website it started).")
    seen = ROOT / "data" / ".control_seen"          # the Control Center pops up only the first time, so the person can add an AI key
    first_run = not seen.exists()
    open_browser = "--no-browser" not in sys.argv
    if "--start" in sys.argv:
        def launch():
            log(start_server())
            if open_browser:
                webbrowser.open(f"http://localhost:{config.value('CC_PORT')}")        # people land on the website
                if first_run:
                    time.sleep(1.2)
                    webbrowser.open(url)                                             # first time only: the settings window
            try:
                seen.parent.mkdir(exist_ok=True); seen.write_text("seen", encoding="utf-8")
            except OSError:
                pass
        threading.Thread(target=launch, daemon=True).start()
        print("Next time only the website opens. Open the Control panel from the sidebar of the website, or go to " + url)
    elif open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
