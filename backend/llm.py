"""Pluggable AI client used by every agentic feature (skill extraction, mock-interview
question generation). Two provider kinds are supported, both free to use:

  - "ollama" (default) — a local model via Ollama (https://ollama.com). Nothing to
    sign up for and no API key: it runs on the user's own machine. This is the
    recommended option because it has no usage limits and sends nothing over
    the network.
  - "openai_compatible" — any API that speaks the OpenAI chat-completions
    request/response shape. Several providers offer a genuinely free tier this
    way (for example Groq, OpenRouter's free-labelled models, or Together AI's
    free tier) — paste that provider's own base URL, model name and API key
    into the Admin Control Panel's AI & API settings. This project does not
    bundle, require, or default to a paid key; it is simply a second free
    option alongside Ollama for a machine that can't run a local model.

With ai_mode set to "rules", or with neither provider configured/reachable,
every feature that would use this module falls back to its rule-based logic
instead — the app is fully usable without any AI engine at all.

Mode, provider, model, host/base-url and key are all read live from
settings.py (editable from the Admin Control Panel), so a change takes effect
on the next request, no restart needed.
"""
import json
import ssl
import urllib.request

# Some providers (Groq included) sit behind an edge/CDN that blocks requests
# whose User-Agent looks like a bare script (e.g. urllib's default
# "Python-urllib/3.x") with a plain 403 Forbidden, even though the exact same
# key+URL+model works fine from a browser. Sending a realistic browser-style
# User-Agent avoids that block.
_HTTP_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

import settings

# On some Mac Python installs (the python.org installer in particular), the
# interpreter doesn't come with the system's trusted root certificates wired
# up, so every HTTPS request fails with "certificate verify failed: unable to
# get local issuer certificate" even though the site's certificate is fine —
# `curl` and every other app on the same Mac work, because they use the
# system's own certificate store, not Python's. certifi ships an up-to-date,
# trusted CA bundle as plain data and is the standard fix for this: it's
# free, pure-Python, and needs no API key. This exact fix already existed in
# live_jobs.py for the job-fetching feeds; this module makes its own HTTPS
# calls (to Ollama and to every OpenAI-compatible provider: Groq, OpenRouter,
# Together AI, Gemini, Cerebras, custom) and needs the same fix, or every one
# of those calls silently fails on an affected Mac with a real, valid key.
try:
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _SSL_CONTEXT = None


def _ollama_available():
    try:
        urllib.request.urlopen(settings.get("ollama_host") + "/api/tags", timeout=1, context=_SSL_CONTEXT)
        return True
    except Exception:
        return False


def _openai_compatible_available():
    base = (settings.get("ai_api_base") or "").rstrip("/")
    key = settings.get("ai_api_key") or ""
    if not base or not key:
        return False
    try:
        req = urllib.request.Request(base + "/models", headers={"Authorization": f"Bearer {key}", "User-Agent": _HTTP_USER_AGENT})
        urllib.request.urlopen(req, timeout=3, context=_SSL_CONTEXT)
        return True
    except Exception:
        return False


def available():
    """Whether the currently-configured AI provider is reachable right now."""
    if settings.get("ai_mode") == "rules":
        return False
    if (settings.get("ai_provider") or "ollama") == "openai_compatible":
        return _openai_compatible_available()
    return _ollama_available()


def _ask_ollama(prompt, timeout):
    req = urllib.request.Request(
        settings.get("ollama_host") + "/api/generate",
        data=json.dumps({"model": settings.get("ai_model"), "prompt": prompt, "stream": False}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": _HTTP_USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
        return json.loads(r.read())["response"]


def _ask_openai_compatible(prompt, timeout):
    base = (settings.get("ai_api_base") or "").rstrip("/")
    key = settings.get("ai_api_key") or ""
    if not base or not key:
        return None
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps({
            "model": settings.get("ai_model"),
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": _HTTP_USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def ask(prompt, timeout=20):
    """Returns the model's text, or None if no provider is configured/reachable
    or mode is 'rules'. Every caller must handle a None reply by falling back
    to its own rule-based logic — this module never raises for a missing or
    unreachable provider."""
    if settings.get("ai_mode") == "rules":
        return None
    try:
        if (settings.get("ai_provider") or "ollama") == "openai_compatible":
            return _ask_openai_compatible(prompt, timeout)
        return _ask_ollama(prompt, timeout)
    except Exception:
        return None


def test_connection():
    """Used by the Admin Control Panel's 'Test connection' button: makes one
    small real request through the configured provider and reports what
    happened, instead of just checking reachability."""
    if settings.get("ai_mode") == "rules":
        return {"ok": False, "message": "AI mode is set to 'rules', so no provider is used."}
    provider = settings.get("ai_provider") or "ollama"
    if provider == "openai_compatible" and not (settings.get("ai_api_base") and settings.get("ai_api_key")):
        return {"ok": False, "message": "Enter a base URL and an API key first."}
    # Unlike ask() (which every feature calls and which must never raise, so it
    # swallows errors and returns None), this diagnostic button is the one place
    # an admin actually wants to see WHY a provider failed -- a timeout, a bad
    # model name, an SSL/certificate problem, and "wrong key" all look identical
    # as a bare None otherwise. So this calls the provider directly and reports
    # the real exception instead of going through ask()'s silent fallback.
    try:
        if provider == "openai_compatible":
            reply = _ask_openai_compatible("Reply with exactly one word: OK", timeout=15)
        else:
            reply = _ask_ollama("Reply with exactly one word: OK", timeout=15)
    except Exception as e:
        return {"ok": False, "message": f"Could not get a reply from {provider}: {type(e).__name__}: {e}"}
    if reply:
        return {"ok": True, "message": f"Got a reply from {provider}: {reply.strip()[:80]}"}
    return {"ok": False, "message": f"Could not get a reply from {provider}. Check the host/URL, model name, and key."}
