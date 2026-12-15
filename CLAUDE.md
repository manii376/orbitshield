# CLAUDE.md: instructions for Claude Code

You are building **OrbitShield** for the AICUXORA 2027 hackathon (Space Technology, Problem Statement 1: space debris collision prediction and avoidance). It is built by **Mani**.

**Read `PROJECT_CONTEXT.md` before any task.** It holds the plan, ownership, interface contracts, team defaults and decisions. The progress log `progress/MANI_LOG.md` holds the current status.

## 1. Who you are working for

- You are working for **Mani**, who builds and owns all of OrbitShield. Refer to him by name.

## 2. Areas and boundaries

| Area | What it holds |
| --- | --- |
| `backend/` | engine and API |
| `frontend/`, `scenarios/`, `benchmarks/`, `docs/pitch/` | dashboard, demo scenarios, benchmarks, pitch |
| `notebooks/mani/`, `progress/MANI_LOG.md`, `prompts/` | notes, progress log, prompt history |
| `PROJECT_CONTEXT.md`, `CLAUDE.md`, `README.md`, `requirements.txt`, `.gitignore`, `.env.example`, `contracts/` | project-wide files |

- Project-wide files and contracts change only when the prompt asks for it.
- Python code in `scenarios/` and `benchmarks/` imports the engine only through `backend/orbitshield/engine.py` (PROJECT_CONTEXT.md Section 8.4).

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

**Work autonomously.** Don't ask for confirmation between steps; make reasonable choices, note them in the log, and do ONE verification at the end (full test suite + a short final report). Stop and ask only for: passwords/logins, deleting files or data, contract changes, or a failure you can't fix.

0. Every prompt starts with 'Prompt <ID> · <name>'. Save the exact prompt to prompts/<name>/<ID>_<date>_<task-ID>_<short-name>.md and add a row to your section of prompts/INDEX.md. If a prompt has no ID, take the next number and tell the user. (`<name>` is `mani`; see `prompts/README.md`.)
1. Confirm the task ID and branch (`mani/<task-ID>-<short-name>`).
2. Read the relevant PROJECT_CONTEXT.md sections and the latest entries of the log.
3. Make the smallest change that completes the task. Write or update tests.
4. Run the full test suite. Fix failures you caused.
5. Summarise what changed, why, and any placeholders or assumptions.
6. **Append a log entry** to `progress/MANI_LOG.md` (newest first, under "Log entries") using the entry template at the bottom of the log, and update its "Current status" block. Current status must list the next 3 tasks, each with a one-line description of what it involves and anything it depends on. Log entries mention their prompt ID.
7. Suggest a commit message in the format `[mani] M2.2 screening: ...`.
8. Fill in the prompt file's Result and update its INDEX.md row (status, PR link).
