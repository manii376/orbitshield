# Mani's progress log: OrbitShield

**Owner:** Mani. Only Mani, or Claude Code working for Mani, edits this file.
**Role:** Engine and AI lead (backend: data, propagation, screening, uncertainty, Pc, risk, maneuver, briefings, API).
**Plan and task IDs:** PROJECT_CONTEXT.md Section 10.

---

## Current status

*(Overwrite this block at every update.)*

- **Last updated:** 2026-12-14
- **Phase:** 0 (setup and contracts)
- **Working on:** M0.2 backend skeleton + M0.3 stub endpoints done (all endpoints serve the contract examples)
- **Branch:** mani/M0.2-backend-skeleton (merged)
- **Blocked by:** nothing
- **Next up:** M1.1 CelesTrak download with cache, TLE parsing, `Catalog` model · B0.1 register at space-track.org · B0.2 sign off contracts v1
- **Contracts v1 signed off:** not yet (do this in B0.2)

## Requests for teammate

*(Things Mani needs from teammate. teammate ticks them in his own log's Notes section when done; Mani ticks them here.)*

- [ ] Register at space-track.org today (approval can take a day).
- [ ] Read PROJECT_CONTEXT.md Sections 4, 7 and 8 and sign off contracts v1 in TEAM_LOG.md.

## Notes for teammate

- The starter kit (PROJECT_CONTEXT.md, CLAUDE.md, both logs, contracts/examples) is ready. I will create the repo (M0.1) and add you as a collaborator.
- Build the frontend against `contracts/examples/*.json` in MOCK mode; you don't need to wait for my API.
- Until each module is real, my endpoints will return those same example files (M0.3), so switching to LIVE mode early is safe.

---

## Log entries (newest first)

### 2026-12-14 · Phase 0 · M0.2 + M0.3 Backend skeleton and stub endpoints

**Task:** Backend package, team defaults, contract models, engine facade stubs, FastAPI app whose endpoints serve the contract examples.
**What was done:**
- `backend/pyproject.toml`: `pip install -e backend` installs `orbitshield` (Python ≥ 3.11).
- Subpackages `data`, `propagation`, `screening`, `uncertainty`, `risk`, `maneuver`, `briefing`, `api`, each with a one-line docstring.
- `config.py`: every Section 5.2 default as a typed constant; `ASSET_NORAD_ID` read from `.env` (default 25544).
- `models.py`: pydantic models mirroring Section 8.3 (catalog, conjunctions, encounter plane, maneuver plan, scenarios, error body), with enums for object type, risk level, source and direction; unknown fields are rejected.
- `engine.py`: Section 8.4 signatures, each raising `NotImplementedError("Phase N")`.
- `api/main.py`: all Section 8.2 endpoints with CORS (all origins). They serve `contracts/examples/` validated through the models (`source: "mock"`). Every error (404, 405, 422) uses the Section 8.2 error body: `CONJUNCTION_NOT_FOUND`, `SCENARIO_NOT_FOUND`, `NOT_FOUND`, `INVALID_REQUEST`.
- Query parameters are validated (`days`, `report_km` > 0; robustness-lab values ≥ 0; `drop_fraction` ≤ 1; 0 < `pc_target` < 1).
- `requirements.txt` (Mani section): added `httpx2` for FastAPI's TestClient (Starlette deprecates `httpx` for it).

**Outputs:** API on `uvicorn orbitshield.api.main:app --port 8000`; all endpoints checked with curl (200s, plus 404 error bodies).
**Files changed:** `backend/` (new), `requirements.txt` (Mani section), `progress/MANI_LOG.md`
**Tests / results:** `pytest backend/tests`: 27 passed. Every contract example validates and round-trips to identical JSON (times keep the `Z`); each endpoint returns its example; 404, 422 and unknown-route error bodies; CORS header; engine stubs raise.
**Decisions:** none new.
**Placeholders / assumptions:**
- CORS allows all origins (restrict before deployment).
- `ASSET_NORAD_ID` 25544 (ISS) until the Cartosat-3 ID is confirmed.
- `risk_score` is typed as an integer (the contract examples are 74 and 42).
- `secondary_conjunctions` items are assumed to be conjunctions in the 8.3.2 shape (the example is an empty list).
- Mock maneuver: only `25544-90001-20261216T043512Z` has a plan; other IDs return 404 `CONJUNCTION_NOT_FOUND`.
- Mock `/api/scenarios/{name}`: each listed scenario returns the example conjunctions and plan. M4.4 will read `scenarios/output/`.
- Query parameters (`asset_id`, `days`, ...) are accepted but do not change the mock output yet.
**Issues:** none.
**Next:** M1.1.

---

### 2026-12-14 · Phase 0 · [shared] Workflow: Claude chat as planning assistant

**Task:** Switch the workflow docs to Claude (chat) as the planning and prompt-writing assistant (agreed with teammate).
**What was done:**
- `PROJECT_CONTEXT.md` v1.1: Section 0 renamed "Instructions for the planning assistant (Claude chat)"; Sections 1, 12.1, 12.2, 12.4 updated; Mani and teammate each use their own Claude chat and upload PROJECT_CONTEXT.md + both logs at the start of a new chat.
- Section 14: workflow row updated; new decision row "Claude chat replaces ChatGPT as planning/prompting assistant; Claude Code still builds".
- `README.md`: same wording change.

**Outputs:** PR from `mani/shared-claude-workflow`.
**Files changed:** `PROJECT_CONTEXT.md`, `README.md`, `progress/MANI_LOG.md`
**Tests / results:** grep finds the old tool name in PROJECT_CONTEXT.md/README.md only in the new decision row. No code changed.
**Decisions:** Claude (chat) replaces the previous planning assistant (Section 14).
**Placeholders / assumptions:** older log entries keep their original wording as a historical record.
**Issues:** none.
**Next:** M0.2 backend skeleton.

---

### 2026-12-14 · Phase 0 · M0.1 GitHub repo created

**Task:** Create the GitHub repo with the starter files, add teammate as collaborator, protect `main`.
**What was done:**
- Pushed the starter kit to the existing empty private repo https://github.com/manii376/orbitshield (created earlier today).
- Sanity checks before the first commit: all `contracts/examples/*.json` parse; no `.env`, tokens or passwords in the tree; `.gitignore` covers `.env`, `frontend/config.js`, `data/cache/`, `scenarios/raw/`.
- Collaborator: collaborator already had write access (invite call returned 204, no new invite needed).

**Outputs:** repo https://github.com/manii376/orbitshield, branch `main`.
**Files changed:** none beyond the starter kit (first commit `[shared] Starter kit: project context, CLAUDE.md, logs, contracts`).
**Tests / results:** JSON parse check passed for 4 contract files.
**Decisions:** reused the existing empty repo instead of creating a new one.
**Placeholders / assumptions:** branch protection: not available (GitHub API 403: "Upgrade to GitHub Pro or make this repository public"; free account + private repo). Until then, both follow the PR-only workflow by convention.
**Issues:** none.
**Next:** M0.2 backend skeleton.

---

### 2026-12-14 · Phase 0 · Project planning and starter kit

**Task:** Choose the problem statement, design the system, set up the team workflow.
**What was done:**
- Reviewed all 10 AICUXORA 2027 Space Technology problem statements and chose Problem 1 (space debris collision prediction and avoidance).
- Learned the core terminology: TLE, SGP4, conjunction, TCA, covariance, encounter plane, Pc, Δv, RIC frame.
- Designed OrbitShield: pipeline, screens, demo story, validation approach (NASA CARA test cases, Iridium-Cosmos 2009 replay).
- Chose the stack (Python/FastAPI, CesiumJS/satellite.js) and tools (ChatGPT for planning, Claude Code for building).
- Split the work: Mani = engine and AI, teammate = product and demo.
- Wrote the contract-first interfaces (PROJECT_CONTEXT.md Section 8) with mock JSON examples.

**Outputs:**
- `PROJECT_CONTEXT.md` (master context for ChatGPT and the team)
- `CLAUDE.md` (rules Claude Code follows in the repo)
- `progress/MANI_LOG.md`, `progress/TEAM_LOG.md`
- `contracts/examples/catalog.json`, `conjunctions.json`, `maneuver.json`, `scenarios.json`
- `README.md`, `requirements.txt`, `.gitignore`, `.env.example`
- Earlier build plan doc in Mani's Claude workspace (superseded by PROJECT_CONTEXT.md)

**Files changed:** all starter files above (new).
**Tests / results:** Mock contract values checked for consistency: the Foster 2D Pc of the first mock conjunction's encounter plane computes to about 2.4e-4, matching its `pc` field; the second computes to about 3.0e-6. The mock TLE parses with python-sgp4.
**Decisions:** see PROJECT_CONTEXT.md Section 14 (all entries dated 2026-12-14).
**Placeholders / assumptions:** 10-day timeline until the deadline is known; Cartosat-3 NORAD ID still to confirm; ISS (25544) used during development.
**Issues:** none.
**Next:** Phase 0 tasks B0.1, M0.1, M0.2, M0.3, B0.2.

---

## Entry template (copy above the newest entry)

```
### YYYY-MM-DD · Phase N · <Task ID> <short name>

**Task:** <what was asked>
**What was done:** <bullets>
**Outputs:** <files, endpoints, numbers, screenshots>
**Files changed:** <paths>
**Tests / results:** <which tests, pass/fail, key numbers>
**Decisions:** <any decision made; also add to PROJECT_CONTEXT.md Section 14 via a [shared] PR>
**Placeholders / assumptions:** <anything not final>
**Issues:** <problems, open bugs>
**Next:** <next task ID>
```
