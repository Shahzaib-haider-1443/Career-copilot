# Career Copilot (first working version)

Free stack only: Python FastAPI, SQLite, plain HTML, CSS and JavaScript. No paid service, no token limit.
Everything uses dummy data: `data/jobs.json` (50 sample jobs) and `data/questions.json` (interview question bank).

## Run it
```
cd career-copilot
pip install -r requirements.txt
cd backend
python -m uvicorn main:app --reload
```
Open http://localhost:8000

## What works
1. Sign up and log in.
2. Details form -> profile. Skills are also found inside the projects text and grouped by category.
3. Curriculum vitae from a template and rules (no model). Print or save as PDF from the browser.
4. Jobs list sorted by skill match, with the missing skills shown.
5. Personalised curriculum vitae per job (the skills that job asks for come first).
6. Roadmap: the skills missing most often across the jobs, with interview questions.
7. Apply: email is written to `data/outbox/` (test mailbox); jobs without an email show the apply link.
8. Dashboard: applied, interview, rejected, hired, with status history.
9. Mock interview when the status is "interview": questions, typed or spoken answers, score from a fixed rubric
   (key ideas 60, length 25, filler words 15). Pass mark 70. Take it again until the score improves.
10. Fee record is created only when the status becomes "hired".

## Test
```
python test_flow.py
```

## Where each person works (equal split)
- Mehak: `frontend/` (details, curriculum vitae, dashboard, interview screens) and the profile, curriculum vitae, dashboard and interview parts of `backend/main.py`.
- Shahzaib: jobs, skill groups, roadmap, apply and fee parts of `backend/main.py`, `backend/skills.py`, `data/`.

## Next (after the first two months)
Real job collection (public interfaces, then Playwright and n8n), a local free model (Ollama) for skill extraction and roadmap text,
real email sending, speech to text with Whisper, and fee payment.
