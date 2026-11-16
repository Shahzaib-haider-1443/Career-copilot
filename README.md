# Career Copilot

Free stack: Python FastAPI, SQLite, plain HTML, CSS and JavaScript (GSAP for animation). No paid service.
Sample data: `data/jobs.json` (50 sample jobs), `data/skill_tests.txt` (178 skill test questions for 55 skills).

## Run it: the Control Center
The first time you start it, the website opens and the Control Center opens beside it so you can add an AI key. After that only the website opens. Open the Control panel again from the menu button (top left) or from your avatar menu (top right). Manage your account on the Profile page, also in the avatar menu.

**Mac:** double-click `Start Career Copilot.command` (first time: right-click, Open), or in Terminal:
```
cd career-copilot
pip3 install -r requirements.txt
python3 control.py --start
```
**Windows:** double-click `Start Career Copilot.bat`, or in Command Prompt: `py -3 -m pip install -r requirements.txt` then `py -3 control.py --start`. Python 3.10 or newer is needed on both.

Either way This opens the **Control Center** in your browser (http://localhost:8700) and starts the website (http://localhost:8000). If a double-click is blocked, right-click the file, choose Open, then Open.

Everything is managed there, with no code or file editing:
| Tab | What you can do |
|---|---|
| Website | Start, stop, restart; live log; install requirements; change the port |
| AI providers | Add any AI: one-click presets (Groq, Gemini, OpenRouter, Cerebras, Mistral, OpenAI, Anthropic Claude, DeepSeek, Ollama) or your own address, model and key, in OpenAI style or Claude style. Test each one, set their order. If one fails (free limit reached), the next is used. Model settings. Recent AI calls |
| Agents | Choose which AI each agent uses, see the tools each agent can call, turn agents on or off |
| Scoring and rules | Pass mark, AI share, every weight, speaking speed, interview formats and job types, skill test and roadmap numbers |
| AI prompts | Edit the instructions each agent gives the AI, reset to the original |
| Email | Mail server settings and a test email button |
| Data and tests | Database backup and reset; run the test suites |

After a change, press "Restart now" in the bar at the bottom; the website then uses the new settings. Settings and keys are saved in `data/settings.json` on your computer only.

Without any provider the app still works with fixed rules. To get free keys: Groq https://console.groq.com, Google AI Studio https://aistudio.google.com, OpenRouter https://openrouter.ai. Free limits and model names change; if a test fails, check the provider page and edit the model name.

Running the website without the Control Center: `cd backend && python3 -m uvicorn main:app --reload`.

## Where things are (so you can change them)
| What | File |
|---|---|
| The Control Center app | `control.py`, `control_ui.html` |
| Every setting: its name, default and help text (values are saved from the Control Center to `data/settings.json`; `.env` also works) | `backend/config.py` |
| Every instruction given to the AI | `backend/prompts.py` |
| The model client (only file that calls a model) | `backend/llm.py` |
| The agents | `backend/agents/` (`base.py`, `interview.py`, `career.py`) |
| Rule scoring and the improvement plan fallback | `backend/interview.py` |
| Repeated-word and padding check (no AI) | `backend/quality.py` |
| Voice to text with Whisper (Groq free) | `backend/stt.py` |
| Pre-written interview questions | `backend/bank.py`, `data/questions.json` |
| Skill test questions | `data/skill_tests.txt` |

## The agents
These are real agents. Each one runs a loop: it reads the task, may call its own tools (look up the job, check keywords, run an ATS check, check facts against your saved details, see your earlier attempts), looks at the result, then gives a final answer that is checked before use. If the answer fails the check it gets one repair try. The steps are shown in the app under "How the AI worked" (interview report, roadmap) and in the Control Center under Recent AI calls. Limits: `CC_AGENT_STEPS`, switch tools off with `CC_AGENT_TOOLS`. If no AI is reachable, the app falls back to fixed rules.

| Agent | Job | Without AI |
|---|---|---|
| Skill reader | lists the skills in a job text | word matching |
| Question writer | rewrites the pre-written interview questions for the exact job | original wording |
| Answer auditor | finds repeated words, padding, copied questions and off-topic talk, and lowers scores that are too high (it uses the program check in `backend/quality.py` as a tool) | the program check alone |
| Answer judge | scores every answer on correctness, relevance, completeness, structure, communication; lists strengths and gaps; writes a better answer | key-idea matching, length, filler words |
| Reviewer (off by default) | double-checks the judge | none |
| Interview coach | reads all scores, delivery and camera numbers; writes the summary, improvements and a 7 day plan | fixed rules |
| Template designer | turns one sentence into a CV template (layout, colours, skill style) | rules that read the words |
| CV reviewer | written opinion and rewrites for weak lines, no invented numbers | rule-based score only |
| CV writer | rewrites headline, summary and bullets for a job (only from your saved facts) | template text |
| Cover letter | writes the email body | fixed text |
| Roadmap coach | why each skill matters, weekly steps, a proof project | basic steps |
| Test writer / Test coach | writes a test for skills with none; explains wrong answers | pre-written tests / answer review |

An answer's score is `CC_AI_WEIGHT` (default 0.75) from the AI judge and the rest from the rules. Turn any agent off in `config.py` or with `CC_AGENT_<NAME>=0`.

## What we use for each part
| Part | Technology |
|---|---|
| Pages | Plain HTML, CSS, JavaScript (no build step); GSAP for motion |
| Fonts | DM Sans for all text (one variable file); saved in `frontend/vendor/fonts` |
| Website server | Python, FastAPI, Uvicorn |
| Database | SQLite (one file) |
| AI | Any OpenAI-style or Claude-style API, tried in order (`backend/llm.py`); real tool-using agents (`backend/agents/`) |
| Voice to text | Whisper on Groq (free) when a Groq key is added; browser recognition as backup; the browser also removes echo and noise |
| Interviewer voice | Browser speech |
| Face and expression | face-api.js models running in the browser (video never leaves the computer) |
| Scoring | AI judge + auditor agent + fixed rules + program repeated-word check + strictness curve |
| Email | Python `smtplib` with Gmail or Brevo (steps in the Control Center, Setup guide tab) |
| Control Center | Python standard library |

Free model suggestions (names and limits change, check the provider page): judge, auditor and coach: `openai/gpt-oss-120b` on Groq or `gemini-2.5-flash` on Google AI Studio. Fast helpers: `llama-3.3-70b` on Cerebras or `mistral-small-latest`. Voice: `whisper-large-v3-turbo` on Groq. Backup: any `:free` model on OpenRouter.

## Design
Version 8, "Slate and Cobalt". A dark, professional look: near-black navy ground, raised dark cards, one cobalt blue for actions and light blue for highlights, green for done. DM Sans is the only font. There is no sidebar and no graph, and every page works on phone, tablet and desktop. The CV studio builds your CV from your details only; it never depends on a mock interview, and Home puts "Build your CV" before interview practice (which is optional).

- Landing page and sign-in use a calm blue wave illustration. Home has a hero with a readiness card, four steps (details, CV, apply, practise), your next step, and best-match and skill lists.
- Job cards carry an abstract cover that is different for every company, a match badge and coloured skill chips.
- Press `/` anywhere to search jobs and pages.
- Ask Copilot (button at the bottom right) answers about your jobs, skills, roadmap, applications, CV, interviews and how the app works. It reads your own data, offers one-tap follow-up questions and works with no AI key (rule based); with a key it uses the AI agent.
- The Control panel uses the same look.
- Logo: a "C" ring with a rising arrow inside it. Files (SVG and PNG, on dark and light) are in `frontend/brand/`; `logo/make_logo.py` is not needed to run the app.
- Fix: "unable to open database file" on Mac. The site now keeps one database connection per worker instead of opening a new one for every request, so it no longer runs out of open files.
- Styles live in `frontend/ui.css` (the older `style.css`, `app.css` and `cv.css` remain as a base for older components). The frame is `frontend/js/shell.js`, drawings are in `frontend/js/art.js`, and the Home page is `frontend/js/home.js`.
- The design boards are published in Claude Design as the "Career Copilot: Slate and Cobalt (dark)" artifact.

## Features
- Your details, skills (also found in project text), profile.
- CV studio: 31 built-in templates (sidebar, banner, split, timeline, cards and plain ATS layouts), photo upload, larger skill tags with capital letters, edit any text, tailor per job, download as PDF.
- Create with AI: describe a look in one sentence and a new template is designed and saved to your list (the AI designer when a key is set, plain rules otherwise). Your own designs can be deleted.
- Check and rate: scores the CV out of 100 in 8 areas, lists what to fix, explains why you may not get replies (from your own applications) and gives an optional AI review.
- Jobs: search, filters, match rings, applied / not applied filter.
- Apply: records the email, saves the CV used. Applications tabs: All, Applied, Interview, Rejected, Hired, Sent emails. Change the CV and resend.
- Roadmap: built from the most demanded skills (last 30 days), updates as jobs change, keeps versions and history. Every roadmap step has a checkbox that is saved. Each skill needs a passed test (about two thirds correct) before it counts as completed.
- Mock interview (own page): AI video meeting. The interviewer speaks, listens, converts speech to text, scores each answer, and reads face expressions through the camera in the browser (nothing is uploaded; only summary numbers are saved). Four formats, questions chosen by job type, weak skills first. Report: score, grade, what to improve, better sample answers, history.
- Interviewer voice: pick a voice and speed on the interview page; speech is split into short phrases with natural pauses. Pick a Natural, Neural or Google voice in the list for the most human sound.
- Hired status records the success fee.

## Real email
Default is a test mailbox (`data/outbox` and the Sent emails tab). To send for real, set the `CC_SMTP_*` lines in `.env` (this path is not tested here).

## Limits to know
- The Control Center runs only on this computer and cannot be reached from other devices. It is not the place for a public website's admin; it is a local tool.
- Voice needs Chrome or Edge. Typing always works.
- Expression reading measures head direction, face visibility, smile, tension and steadiness. It does not read eye pupils or true emotion. Thresholds are not calibrated on real webcams.
- Resource links in the roadmap are not checked.
- The AI agents were tested against a stand-in server, not a live provider. Default model names for Gemini and OpenRouter are unverified; set `CC_LLM_MODEL` if a call fails.

## Tests
```
python3 test_flow.py
python3 test_ai.py
python3 test_control.py
```
