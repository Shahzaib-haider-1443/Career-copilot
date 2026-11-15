"""Optional local LLM client (Ollama). Free and offline; the app works without it.

Mode, model, and the Ollama host are read live from settings.py (editable from the
Admin Control Panel), so a change takes effect on the next request, no restart needed.
Mode is one of: "auto" (use Ollama when it's running, fall back to rules otherwise),
"rules" (always use the rule-based path), "ollama" (always try the local model).
"""
import json
import urllib.request

import settings


def available():
    if settings.get("ai_mode") == "rules":
        return False
    try:
        urllib.request.urlopen(settings.get("ollama_host") + "/api/tags", timeout=1)
        return True
    except Exception:
        return False


def ask(prompt, timeout=20):
    """Returns the model's text, or None if Ollama isn't reachable or mode is 'rules'."""
    if settings.get("ai_mode") == "rules":
        return None
    try:
        req = urllib.request.Request(
            settings.get("ollama_host") + "/api/generate",
            data=json.dumps({"model": settings.get("ai_model"), "prompt": prompt, "stream": False}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())["response"]
    except Exception:
        return None
