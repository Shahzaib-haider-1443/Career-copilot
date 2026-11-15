"""Shared paths, constants, and the dummy data every module reads from."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_PATH = os.environ.get("CC_DB", str(DATA / "app.db"))
OUTBOX = DATA / "outbox"        # test mailbox: applications land here instead of a real inbox

PASS_MARK = 70                  # interview score needed to pass a mock interview
FEE_AMOUNT = None               # decided later; the fee record is only created once hired
STATUSES = ["applied", "interview", "rejected", "hired"]

JOBS = json.loads((DATA / "jobs.json").read_text())
QUESTIONS = json.loads((DATA / "questions.json").read_text())
JOB_BY_ID = {j["id"]: j for j in JOBS}
