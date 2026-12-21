"""Career Copilot backend. Free stack only: FastAPI + SQLite, no paid service.

One file per module:
  auth.py          Auth (Login / Sign Up)
  user_profile.py  Profile / Your details
  cv.py            CV Studio + CV Checker
  jobs.py          Jobs Listing
  roadmap.py       Roadmap
  applications.py  Applications Tracker (+ fees)
  interview.py     Interview Practice
  admin.py         Admin Control Panel
  ai.py            shared AI status + skill-extraction endpoints
  settings.py      live, editable AI/API settings (mode, model, Ollama host)
  live_jobs.py     live job postings fetched from a free public job-board API,
                   cached in SQLite, with an offline fallback to data/jobs.json
  skills.py / agents.py / llm.py  shared AI layer
  config.py / db.py               shared paths, constants, SQLite
This file only creates the app, includes each module's router, and serves the frontend.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import ROOT
from db import init_db
from settings import init_settings

import admin
import ai
import applications
import assistant
import auth
import cv
import interview
import jobs
import roadmap
import user_profile

init_db()
init_settings()

app = FastAPI(title="Career Copilot")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

for module in (auth, ai, user_profile, cv, jobs, roadmap, applications, interview, admin, assistant):
    app.include_router(module.router)

app.mount("/static", StaticFiles(directory=str(ROOT / "frontend")), name="static")
# Pages reference their scripts/styles as a plain relative "js/x.js" / "css/x.css",
# which the browser resolves against the current URL (e.g. "/jobs" -> "/js/x.js"),
# not against "/static/...". Mount those two folders directly so those paths resolve.
app.mount("/js", StaticFiles(directory=str(ROOT / "frontend" / "js")), name="js")
app.mount("/css", StaticFiles(directory=str(ROOT / "frontend" / "css")), name="css")
app.mount("/img", StaticFiles(directory=str(ROOT / "frontend" / "img")), name="img")

# Each screen is its own HTML file (frontend/*.html) served at a clean URL.
PAGES = {
    "/": "index.html",
    "/login": "login.html",
    "/signup": "login.html",   # one page (Stitch's combined Login & Sign Up design), two tabs
    "/dashboard": "dashboard.html",
    "/jobs": "jobs.html",
    "/roadmap": "roadmap.html",
    "/cv": "cv.html",
    "/cv-checker": "cv-checker.html",
    "/applications": "applications.html",
    "/interview": "interview.html",
    "/interview-run": "interview-run.html",
    "/profile": "profile.html",
    "/admin": "admin.html",
}
for route, filename in PAGES.items():
    app.add_api_route(route, lambda filename=filename: FileResponse(ROOT / "frontend" / filename), methods=["GET"])
