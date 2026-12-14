# Mani's progress log: OrbitShield

**Owner:** Mani. Only Mani, or Claude Code working for Mani, edits this file.
**Role:** Engine and AI lead (backend: data, propagation, screening, uncertainty, Pc, risk, maneuver, briefings, API).
**Plan and task IDs:** PROJECT_CONTEXT.md Section 10.

---

## Current status

*(Overwrite this block at every update.)*

- **Last updated:** 2026-12-14
- **Phase:** 1 done (data, propagation, live catalog); Phase 2 (screening and alerts) next
- **Working on:** nothing in progress; last prompt M-006 (prompt history, shared)
- **Branch:** none (mani/shared-prompt-history merged)
- **Blocked by:** nothing
- **Contracts v1 signed off:** not yet (B0.2). Pending with it: the contract change proposal "`load_catalog` default `auto`" (see M1.1b entry).
- **Next 3 tasks:**
  1. **M2.1 Altitude-band prefilter.** For each catalog object, compute perigee–apogee altitudes from its TLE and drop objects whose band never overlaps the asset's (plus a margin), so screening propagates only candidates instead of all 32,655 objects. Depends on: M1.1b catalog, M1.2 `propagate` for subsets.
  2. **M2.2 Range-minima finder.** Propagate the asset and candidates over 7 days at 60 s (in chunks). Bracket each closest approach where range-rate changes sign from negative to positive, then refine with Brent's method on fine propagation to get TCA, miss distance and relative speed. Keep miss ≤ 5 km. Depends on: M2.1, M1.2 ECEF/TEME states, config defaults.
  3. **M2.3 Planted-conjunction test.** Build a synthetic object that passes the asset at a known time and distance, and check that M2.2 finds it with the right TCA and miss distance (within tolerance). Depends on: M2.2. After it: M2.4 live `/api/conjunctions`.
- **Also open (both):** B0.1 Space-Track registration for teammate, if not done; B0.2 contracts v1 sign-off.

## Requests for teammate

*(Things Mani needs from teammate. teammate ticks them in his own log's Notes section when done; Mani ticks them here.)*

- [ ] Register at space-track.org today (approval can take a day).
- [ ] Read PROJECT_CONTEXT.md Sections 4, 7 and 8 and sign off contracts v1 in TEAM_LOG.md.

## Notes for teammate

- The starter kit (PROJECT_CONTEXT.md, CLAUDE.md, both logs, contracts/examples) is ready. I will create the repo (M0.1) and add you as a collaborator.
- Build the frontend against `contracts/examples/*.json` in MOCK mode; you don't need to wait for my API.
- Until each module is real, my endpoints will return those same example files (M0.3), so switching to LIVE mode early is safe.
- /api/catalog is live (M1.3): switch the globe to LIVE mode; ~32,655 objects; use ?mock=true for the old example.
- New rule: prompts are numbered A-001, A-002… and saved in prompts/teammate/ automatically, with your rows in the teammate section of prompts/INDEX.md. Your onboarding opener is A-001. Your Current status will list your next 3 tasks.
- **Pending contract change proposal, please approve with your contracts v1 sign-off (B0.2):** `engine.load_catalog(source: str = "celestrak", ...)` becomes `load_catalog(source: str = "auto", ...)` (Section 8.4). `"auto"` uses Space-Track when credentials are in `.env`, otherwise CelesTrak; `"spacetrack"` is a new explicit value. Your planned `source="file"` calls are unchanged. Details are in my M1.1b log entry. Once you approve, a `[shared]` PR updates Section 8.4.

---

## Log entries (newest first)

### 2026-12-14 · Phase 1 · [shared] Prompt history and numbering (prompt M-006)

**Task:** Numbered prompt history (`prompts/`, `INDEX.md`), detailed next 3 tasks in Current status, and the autonomous working rule (agreed with teammate).
**What was done:**
- The zip `OrbitShield-prompt-history.zip` was not in Downloads. The prompt files were written from the session instead:
  - M-001 to M-006, with the exact prompt texts and Results; M-005's Result has the PRs, test totals and real-run numbers.
  - A-001 (teammate's opener for his Claude chat), status pending.
- `prompts/README.md` (ID scheme, file naming, INDEX.md, ownership) and `prompts/INDEX.md` (Mani and teammate sections).
- CLAUDE.md:
  - ownership rows for `prompts/`;
  - Section 7: the "work autonomously" rule, new step 0 (save the prompt, INDEX row), the next-3-tasks and prompt-ID rule in the log step, and a last step (Result + INDEX row).
- PROJECT_CONTEXT.md v1.2:
  - `prompts/` in the Section 7 tree, plus ownership rule 6;
  - Section 11: prompt IDs, next 3 tasks, prompt history;
  - 12.1 step 5 and the 12.2 opener updated; the 12.3 template's first line is now `Prompt <ID> · <name>`;
  - new 12.5 "Prompt IDs and history";
  - new Section 14 decision row.
- This log: Current status rewritten with the next 3 tasks (M2.1, M2.2, M2.3) and their dependencies. Notes for teammate: the prompt rule, and the pending `load_catalog` contract proposal for B0.2.

**Outputs:** `prompts/` with 7 prompt files, README.md, INDEX.md.
**Files changed:** `prompts/**` (new), `CLAUDE.md`, `PROJECT_CONTEXT.md`, `progress/MANI_LOG.md`
**Tests / results:** no code changed; the full test suite was run once at the end as the single verification.
**Decisions:** every Claude Code prompt has an ID and is saved with its result (Section 14). Claude Code works autonomously (CLAUDE.md Section 7).
**Placeholders / assumptions:**
- M-001 to M-005 originally had no `Prompt <ID> · <name>` first line; their IDs are in the file titles. Their texts are otherwise exact.
- In the CLAUDE.md step 0 wording, `prompts/<name>/` means the person's folder (`mani` or `teammate`); this is clarified in brackets.
**Issues:** none.
**Next:** M2.1.

---

### 2026-12-14 · Phase 1 · M1.3 Live /api/catalog (prompt M-005)

**Task:** `/api/catalog` returns the real catalog in the Section 8.3.1 shape, with gzip and an in-memory cache, and keeps a `?mock=true` option.
**What was done:**
- `/api/catalog` calls `engine.load_catalog()` (Space-Track by default) and returns `source: "live"`.
- `asset_id` (default `config.ASSET_NORAD_ID`) is the object flagged `is_asset: true`; an unknown ID returns 404 `ASSET_NOT_FOUND` ("No TLE for NORAD …", as in Section 8.2).
- If no data and no cache exist, it returns 503 `CATALOG_UNAVAILABLE`.
- `?mock=true` returns `contracts/examples/catalog.json` without touching the engine.
- In-memory cache: the catalog and its serialised JSON per asset are kept until `DATA_REFRESH_HOURS` (2 h) have passed, then reloaded. A lock means only one request loads at a time.
- `GZipMiddleware` (minimum 1 kB, level 5).
- The other endpoints are still mock (M2.4, M4.4).

**Outputs:** real check with uvicorn on localhost:
- 32,655 objects, ISS 25544 flagged as the only asset.
- Response size: 10.0 MB raw, 2.39 MB gzipped.
- Time: first call 2.0 s (load + serialise); cached 0.24 s raw, 0.63 s gzipped (compression runs on each request).
- `?mock=true` returns the 510-byte example; `asset_id=99999` returns 404.

**Files changed:** `backend/orbitshield/api/main.py`, `backend/tests/test_api.py`, `progress/MANI_LOG.md`
**Tests / results:** `pytest backend/tests`: 77 passed (7 new). The new tests use a mocked engine and a fake clock. They cover shape validation, the asset flag (default and other asset), 404 for an unknown asset, `?mock=true`, caching and the 2 h reload, the gzip header, and the 503.
**Decisions:** none new.
**Placeholders / assumptions:**
- The in-memory cache expires 2 h after loading, not exactly when the cache file refreshes; the gap is at most 2 h.
- `tle_age_days` is relative to load time.
**Issues:** none.
**Next:** M2.1.

---

### 2026-12-14 · Phase 1 · M1.2 Propagation (prompt M-005)

**Task:** Vectorised SGP4 over a catalog and a time grid, giving TEME and Earth-fixed ITRF/ECEF positions and velocities. Failures become NaN, work is chunked, and subsets can be propagated.
**What was done:**
- `propagation/sgp4_batch.py`:
  - `time_grid(start, days=7, step_s=60)`, defaults from config.
  - `propagate(objects, times)` returns an `Ephemeris` for a subset: `r/v_teme`, `r/v_ecef` (km, km/s, shape N×T×3), an `error` mask (N×T SGP4 codes) and `error_counts()`.
  - `iter_chunks(...)` streams the full catalog in blocks of 2,000 objects × 1,440 steps (about 0.3 GB).
- Propagation uses sgp4's `SatrecArray` (compiled extension).
- TEME → ITRS uses Skyfield's `itrs.rotation_at(t) · TEME.rotation_at(t)ᵀ`, computed once per time step and applied to every object. Velocity adds the Earth-rotation term −ω × r, the same constant `ANGVEL` that Skyfield's ITRS frame uses.
- SGP4 failures (decayed, eccentricity out of range, unusable TLE, which sgp4 flags as error 2 rather than raising) set NaN and the error code; they are logged as counts per message and never crash.

**Outputs:** benchmark on the real Space-Track catalog (Windows laptop, Python 3.12):
- ISS alone, 7 days at 60 s (10,081 steps): 0.36 s.
- 1,000 random objects, 1 day at 60 s (1,441 steps): 0.73 s, 138 MB of arrays.
- Whole catalog (32,655 objects), 1 day at 10 min, streamed in chunks: 2.4 s. 10 objects fail SGP4 (5 decayed, 5 with eccentricity out of range): NaN, no crash.

**Files changed:**
- `backend/orbitshield/propagation/sgp4_batch.py` (new)
- `backend/tests/test_propagation.py` (new), `backend/tests/fixtures/celestrak_mix.tle` (new: 4 real CelesTrak TLEs — ISS, FLTSATCOM 8 near-GEO, MERIDIAN 7 Molniya, COSMOS 2251)
- `progress/MANI_LOG.md`

**Tests / results:** `pytest backend/tests`: 70 passed (7 new).
- ITRS positions agree with Skyfield's `EarthSatellite(...).at(t).frame_xyz_and_velocity(itrs)` to within 1 m and velocities to within 1 mm/s, for all 4 orbit types at 9 times over 2 days. TEME matches Skyfield's raw SGP4.
- GOCE's last TLE (from the Skyfield docs) gives errors 1, 0, 6 on 9, 10 and 13 Nov 2013, with NaN where it fails.
- Chunked and unchunked runs are identical (TEME and error codes bit-identical; ECEF within 1 ulp from Skyfield's rotation arithmetic).
- Subset results equal the full run's; an empty subset works.
**Decisions:** none new.
**Placeholders / assumptions:**
- Polar motion is not applied: Skyfield's default xp = yp = 0, which is metre-level and the same as Skyfield's own output.
- UT1 comes from Skyfield's built-in tables (no download).
**Issues:** none.
**Next:** M1.3.

---

### 2026-12-14 · Phase 1 · M1.1b Full catalog from Space-Track (prompt M-005)

**Task:** Add Space-Track as a catalog source to cover inactive spacecraft, rocket bodies and all debris, following Space-Track's API policy.
**What was done:**
- **Space-Track API policy** (space-track.org/documentation, read 2026-12-14):
  - fewer than 30 requests per minute and 300 per hour;
  - GP data (TLEs) at most once per hour, using `/decay_date/null-val/epoch/>now-10/` for propagable on-orbit objects;
  - one bulk query, never one query per satellite; one account per person.
  - We refresh at most every 2 h (`DATA_REFRESH_HOURS`), which is stricter than the policy.
- `data/spacetrack.py`:
  - One refresh is login (POST, credentials only in the body) → GP query → logout.
  - The query is the recommended one, as JSON, with `predicates` limiting it to NORAD ID, name, `OBJECT_TYPE` and the TLE lines (about 8 MB).
  - Sending the query inside the login POST returned HTTP 400, so it is a separate GET.
  - `OBJECT_TYPE` mapping: PAYLOAD → PAYLOAD, ROCKET BODY → ROCKET_BODY, DEBRIS → DEBRIS, anything else (e.g. TBA) → UNKNOWN.
  - TLEs older than `STALE_TLE_DAYS` (30, new in config) are kept, counted in `notes` and logged.
- `data/cache.py`: the shared download-with-cache logic, moved out of `celestrak.py` (behaviour unchanged).
- `engine.load_catalog`:
  - New default `source="auto"`: Space-Track if credentials are in `.env`; otherwise, or if Space-Track has neither data nor cache, the CelesTrak groups, with a warning.
  - `"spacetrack"`, `"celestrak"` and `"file"` can still be chosen explicitly.
  - De-duplication keeps the newest epoch.

**Outputs:** real Space-Track catalog (2026-12-14 17:09Z): 32,655 objects.
- Per type: PAYLOAD 19,800 · DEBRIS 10,134 · ROCKET_BODY 2,221 · UNKNOWN 500.
- Malformed 0 · stale 0. The `epoch > now-10` filter already drops older elements, so the 30-day stale count only matters for file or old cached data.
- TLE age: median 0.61 d, max 9.9 d.
- Alpha-5 numbers (> 99999): 1,640.
- ISS 25544 is present, PAYLOAD, `is_asset: true`, 0.49 d old; it is the only asset.
- Compared with CelesTrak (18,451 objects, 1 rocket body), this covers dead satellites and rocket bodies.

**Files changed:**
- `backend/orbitshield/data/spacetrack.py` (new), `backend/orbitshield/data/cache.py` (new), `backend/orbitshield/data/celestrak.py`
- `backend/orbitshield/config.py`, `backend/orbitshield/engine.py`
- `backend/tests/test_spacetrack.py` (new), `backend/tests/test_data.py`
- `progress/MANI_LOG.md`

**Tests / results:** `pytest backend/tests`: 63 passed (11 new). Mocked HTTP and fake credentials only. The new tests cover parsing, type mapping, de-duplication, the malformed and stale counts, cache reuse and 2 h expiry, fallback to the cache, the password never appearing in errors or notes, the login/query/logout sequence (logout also after a failed login), and engine source selection.
**Decisions:** Space-Track is the default live source when credentials exist.
**Placeholders / assumptions:** some epochs are up to 4.5 d in the future (negative `tle_age_days`, as with CelesTrak); M3.1 must clamp them to 0.
**Issues:** none.
**Contract change proposal (Section 8.4), for teammate to agree:**
- **Change:** `load_catalog(source: str = "celestrak", ...)` becomes `load_catalog(source: str = "auto", ...)`, with new values `"auto"` and `"spacetrack"`.
- **Why:** Space-Track gives the full on-orbit catalog, which the brief needs for inactive spacecraft.
- **Who is affected:** nobody's code yet. teammate's scenario scripts call `source="file"`, which is unchanged. Section 8.4 is updated in a later `[shared]` PR once teammate agrees.
**Next:** M1.2.

---

### 2026-12-14 · Phase 1 · M1.1 Data ingestion

**Task:** Download CelesTrak data with a 2 h cache, parse TLEs into the `Catalog` model, tag object types, de-duplicate, implement `engine.load_catalog`. Before that, check the `httpx2` dependency added in M0.2.
**What was done:**
- **httpx2 check:** it is legitimate, not a look-alike, so it stays.
  - Author: Tom Christie (also the author of httpx and Starlette). Maintainer: Pydantic Services Inc. Source: github.com/pydantic/httpx2 (Pydantic organization).
  - 29 releases since 2026-05-11; about 514M downloads in the last month (httpx: about 889M).
  - The installed Starlette 1.10.0 imports httpx2 first for its TestClient and warns only on the httpx fallback; its docs say httpx2 is "Required if you want to use the TestClient". FastAPI 0.168.0 lists `httpx2>=2.0.0` in its `[standard]` extra.
- **Sources checked on celestrak.org:**
  - GP groups `active`, `cosmos-2251-debris`, `iridium-33-debris`, `fengyun-1c-debris` via `https://celestrak.org/NORAD/elements/gp.php?GROUP=<g>&FORMAT=TLE`.
  - SATCAT `https://celestrak.org/satcat/records.php?GROUP=<g>&FORMAT=CSV` for `OBJECT_TYPE` (PAY / R/B / DEB / UNK).
- `data/tle.py` (no network):
  - Parses 3-line (also Space-Track `0 NAME`) and bare 2-line TLEs, checking line length, checksums and matching catalog numbers. Supports Alpha-5 catalog numbers.
  - Malformed records are skipped and counted.
  - Object type: SATCAT first, then name rules (` DEB`, `R/B`, PAYLOAD in `active`, else UNKNOWN).
  - De-duplication keeps the newest epoch, ignoring epochs after `as_of`.
  - Ages are relative to `generated_at`; `is_asset` comes from `config.ASSET_NORAD_ID`.
- `data/celestrak.py`:
  - Cache in `data/cache/celestrak/`; a group is re-downloaded only when its cache is older than `DATA_REFRESH_HOURS` (2 h).
  - Cache writes are atomic, and error pages are never cached.
  - A failed download falls back to the cache with a warning (logged and added to `notes`).
- `engine.load_catalog`: `source="celestrak"` gives `source: "live"`; `source="file"` (with a `path`) gives `source: "scenario"`; `as_of` sets the age reference and ignores later TLEs (for historical replays).

**Outputs:** first real download (2026-12-14 16:54Z): 18,451 objects.
- Per group: active 15,767 · cosmos-2251-debris 582 · iridium-33-debris 108 · fengyun-1c-debris 1,994 (no duplicates across groups).
- Per type: PAYLOAD 15,769 · DEBRIS 2,681 · ROCKET_BODY 1 · UNKNOWN 0.
- Malformed: 0.
- Oldest epoch: 2026-11-15T05:03:28Z (FENGYUN 1C DEB 41001, 29.5 d). Newest epoch: 2026-12-15T04:50:08Z (CXO 25867).
- ISS 25544 is present, PAYLOAD, `is_asset: true`, TLE age 0.48 d; it is the only asset.

**Files changed:**
- `backend/orbitshield/data/tle.py`, `backend/orbitshield/data/celestrak.py`, `backend/orbitshield/engine.py`
- `backend/tests/test_data.py`, `backend/tests/fixtures/sample.tle`, `backend/tests/test_api.py` (dropped the `load_catalog` stub case)
- `progress/MANI_LOG.md`

**Tests / results:** `pytest backend/tests`: 52 passed (26 old + 26 new), with no network use. The new tests cover parsing, epoch and age (the fixture ISS TLE gives the contract's epoch 2019-12-09T16:38:29Z and age 0.307 d), object-type rules, de-duplication and `as_of`, cache freshness, stale and failed downloads (fake clock and downloader), the file source, and `Catalog` validation.
**Decisions:** none new.
**Placeholders / assumptions:**
- `epoch_utc` is rounded to whole seconds for display; the TLE lines keep the exact epoch.
- `tle_age_days` is rounded to 3 decimals.
- Fixture objects use the contract's mock IDs (90001+) with recomputed checksums.
- The file source has no SATCAT, so it uses the name rules only.
**Issues:** CelesTrak gives CXO (25867) and XMM-NEWTON (25989) epochs about 0.5 d and 0.16 d in the future, so their `tle_age_days` is negative. I left the data as it is; M3.1's uncertainty model must clamp negative ages to 0.
**Next:** M1.2.

---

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
