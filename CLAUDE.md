# CLAUDE.md: instructions for Claude Code

You are building **OrbitShield** for the AICUXORA 2027 hackathon (Space Technology, Problem Statement 1: space debris collision prediction and avoidance). The team is two people: **Mani** and **teammate**.

**Read `PROJECT_CONTEXT.md` before any task.** It holds the plan, ownership, interface contracts, team defaults and decisions. The two progress logs in `progress/` hold the current status.

## 1. Who you are working for

- At the start of a session, find out whether you are working for Mani or teammate: from the prompt ("I am Mani…"), or from the branch name (`mani/...` or `teammate/...`). If it is unclear, ask before editing anything.
- Refer to people by name: Mani and teammate.

## 2. Ownership (hard rule)

| Area | Owner |
| --- | --- |
| `backend/` | Mani |
| `frontend/`, `scenarios/`, `benchmarks/`, `docs/pitch/` | teammate |
| `notebooks/mani/` / `notebooks/teammate/` | Mani / teammate |
| `progress/MANI_LOG.md` / `progress/TEAM_LOG.md` | Mani / teammate |
| `prompts/mani/` + the Mani section of `prompts/INDEX.md` / `prompts/teammate/` + the teammate section | Mani / teammate |
| `PROJECT_CONTEXT.md`, `CLAUDE.md`, `README.md`, `requirements.txt`, `.gitignore`, `.env.example`, `contracts/`, `prompts/README.md` | Shared |

- Edit only the areas owned by the person you are working for.
- Shared files: do not edit them unless the prompt explicitly says this is a `[shared]` change agreed by both. In `requirements.txt`, add packages only under the current person's section.
- If the task needs a change in the other person's area, **stop**: do not make it. Write a request under "Requests for Mani" or "Requests for teammate" in the current person's log, and tell the user.
- teammate's Python code imports Mani's engine only through `backend/orbitshield/engine.py` (PROJECT_CONTEXT.md Section 8.4).

## 3. Contracts

- API responses and the engine facade must match PROJECT_CONTEXT.md Section 8 exactly: field names, units, `null` handling and enums. Examples are in `contracts/examples/`.
- `backend/orbitshield/models.py` (pydantic) is the code form of the contract. Backend tests should check responses against it.
- The frontend must handle every documented value, including `null` and `UNASSESSED`.
- Never change a contract silently. If one seems wrong, propose a change in the log (Section 8.5 of PROJECT_CONTEXT.md).

## 4. Conventions

- Units: km, km/s, Δv in m/s; times ISO 8601 UTC with `Z`; positions in ECEF km; probabilities as plain floats.
- Team defaults live in `backend/orbitshield/config.py` (PROJECT_CONTEXT.md Section 5.2); never hard-code them elsewhere.
- Python 3.11+, type hints, short docstrings that explain the physics or maths in plain words, `pytest` tests next to each feature.
- Frontend: plain HTML/JS modules, CesiumJS, satellite.js, Plotly.js. All network calls go through `frontend/js/api.js` (MOCK and LIVE modes).
- Mark any placeholder value or assumption with a `# PLACEHOLDER:` comment and mention it in the log entry.
- Never invent NORAD IDs, dataset names or test results. If something must be verified, say so.

## 5. Commands

```bash
# setup (once)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e backend

# run the API
uvicorn orbitshield.api.main:app --reload --port 8000

# run the frontend (from repo root), then open http://localhost:5500/frontend/
python -m http.server 5500

# tests
pytest backend/tests
```

## 6. Secrets

Never read out, print, log or commit `.env`, `frontend/config.js`, tokens or passwords. Space-Track credentials and the Cesium ion token come from `.env` / `frontend/config.js`, which are gitignored. `data/cache/` and `scenarios/raw/` are gitignored too.

## 7. Workflow for every task

**Work autonomously.** Don't ask for confirmation between steps; make reasonable choices, note them in the log, and do ONE verification at the end (full test suite + a short final report). Stop and ask only for: passwords/logins, deleting files or data, changes to the other person's area, shared-contract changes, or a failure you can't fix.

0. Every prompt starts with 'Prompt <ID> · <name>'. Save the exact prompt to prompts/<name>/<ID>_<date>_<task-ID>_<short-name>.md and add a row to your section of prompts/INDEX.md. If a prompt has no ID, take the next number for that person and tell the user. (`<name>` here is the person's folder, `mani` or `teammate`; see `prompts/README.md`.)
1. Confirm the person, task ID and branch. Work only on that person's branch.
2. Read the relevant PROJECT_CONTEXT.md sections and the latest entries of both logs.
3. Make the smallest change that completes the task. Write or update tests.
4. Run the full test suite. Fix failures you caused.
5. Summarise what changed, why, and any placeholders or assumptions.
6. **Append a log entry** to the current person's log (newest first, under "Log entries") using the entry template at the bottom of that log, and update its "Current status" block. Never edit the other person's log. Current status must list the next 3 tasks, each with a one-line description of what it involves and anything it depends on. Log entries mention their prompt ID.
7. Suggest a commit message in the format `[mani] M2.2 screening: ...` or `[teammate] A2.1 panels: ...`.
8. Fill in the prompt file's Result and update its INDEX.md row (status, PR link).
