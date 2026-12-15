# Mani's progress log: OrbitShield

**Owner:** Mani. Only Mani, or Claude Code working for Mani, edits this file.
**Role:** Engine and AI lead (backend: data, propagation, screening, uncertainty, Pc, risk, maneuver, briefings, API).
**Plan and task IDs:** PROJECT_CONTEXT.md Section 10.

---

## Current status

*(Overwrite this block at every update.)*

- **Last updated:** 2026-12-15 (M6.4, prompt M-012: Mani did teammate's remaining A-tasks)
- **Phase:** 6. Backend, frontend, scenarios, benchmarks, deck and demo script done
- **Working on:** nothing in progress; last prompt M-012
- **Branch:** `mani/M6.4-remaining-tasks` (committed locally, stacked on `mani/M6.3-demo-frontend` / PR #19; not pushed); `shared/contract-v2` (PR #16, open until teammate signs off)
- **Blocked by:** teammate's B0.2 sign-off for contract v2
- **Contracts:** v2 proposed in PR #16. The frontend handles both v1 and v2 shapes.
- **Next 3 tasks:**
  1. **Merge PR #19, then push M6.4 and open its PR.**
     - What: review and merge the demo frontend; push `mani/M6.4-remaining-tasks` (its PR then only shows the M6.4 commits).
     - Depends on: Mani.
  2. **B6.1 rehearsals and A6.2 backup video.**
     - What: two full runs of `docs/pitch/demo_script.md` with `OFFLINE=1`; record the backup video with OBS; check internet at the venue (the frontend loads Cesium/Plotly/satellite.js from CDNs).
     - Depends on: 1, teammate.
  3. **M6.2 Covariance realism for old TLE sources.**
     - What: cautious covariance or minimum sigma for historical TLEs and/or a minimum-miss rule; then re-run `python scenarios/build_scenarios.py`, `python benchmarks/run_benchmarks.py` and the deck script.
     - Depends on: nothing (a Section 14 row needs teammate's agreement).
- **Also open (teammate only):** B0.1 Space-Track registration, B0.2 contract v2 sign-off, A5.3 deployment (needs his Render/Vercel accounts).

## Requests for teammate

*(Things Mani needs from teammate. teammate ticks them in his own log's Notes section when done; Mani ticks them here.)*

- [ ] Register at space-track.org today (approval can take a day).
- [ ] Read PROJECT_CONTEXT.md Sections 4, 7 and 8 and sign off contracts v1 in TEAM_LOG.md.
- [ ] Review and sign off **contract v2** (PR #16, https://github.com/manii376/orbitshield/pull/16) in TEAM_LOG.md; it replaces the v1 sign-off and the four pending changes.

## Notes for teammate

- **Overnight run M-010 (2026-12-15): what changed for you.** Full report: `notebooks/mani/overnight_report_2026-12-15.md`.
  - **Contract v2 is PR #16, open for your sign-off (B0.2).** It covers the four pending changes listed below, plus `miss_z_km` always 0, the full error-code table, `as_of` and `make_synthetic_threat`. MOCK data changes: the example return burn is now negative, `miss_z_km` 0, times with 3 decimals.
  - **Degradation is now real:** `age_offset_days`, `noise_km` and `drop_fraction` on `/api/conjunctions` change the results (seeded, so the same every run). Each combination is its own background screen (503 the first time). Manoeuvre plans are only available for undegraded screens.
  - **Faster:** a 7-day Cartosat-3 screen takes ~18 s (was ~61 s). The top 3 events are pre-planned in the background, so the first manoeuvre request usually returns 200 straight away. `SCREEN_WORKERS` in `.env` sets the number of worker processes (default: CPUs − 1, at most 6; use 1 on a weak laptop).
  - **Confidence re-scaled:** 0.5 when both TLEs are 3 days old at TCA. Today's real events are 0.11–0.95.
  - **`secondary_conjunctions` in a plan have `pc_mc: null`** (Foster Pc only).
  - **Catalog fallback:** if Space-Track fails, the backend tries CelesTrak before a stale Space-Track cache. `notes` says which source was used and how old it is.
  - **Historical replays:** `engine.load_catalog("spacetrack_history", norad_ids=[24946, 22675], as_of=...)` returns the objects as they stood at `as_of`. It is downloaded once and cached for good (Space-Track's gp_history limit is 1 download per lifetime). `engine.run_pipeline(asset_id, as_of=..., catalog=...)` runs the screen.
    - For A4.2/A2.2 you can use this instead of your own fetcher (your choice). The Iridium results are in `notebooks/mani/iridium_replay.md`: HIGH at T−3 d and T−1 d, MEDIUM at T−2 d and T−12 h.
  - **Synthetic threats for the demo:** `engine.make_synthetic_threat(44804, tca, miss_km=0.2, relative_speed_kms=14.0)` returns a "SYNTHETIC DEBRIS (DEMO)" object (NORAD 90000+). Add it to a catalog copy and run the pipeline; see `notebooks/mani/synthetic_demo.md`.
    - TCA more than 24 h away gives HIGH; less than 24 h gives CRITICAL.
  - **Offline mode:** `python -m orbitshield.data.snapshot` once (online), then `OFFLINE=1` in `.env`; see the README "Run it" section. Never commit or share `data/snapshot/`: Space-Track data must not be redistributed, so take your own snapshot.
- The starter kit (PROJECT_CONTEXT.md, CLAUDE.md, both logs, contracts/examples) is ready. I will create the repo (M0.1) and add you as a collaborator.
- Build the frontend against `contracts/examples/*.json` in MOCK mode; you don't need to wait for my API.
- Until each module is real, my endpoints will return those same example files (M0.3), so switching to LIVE mode early is safe.
- /api/catalog is live (M1.3): switch the globe to LIVE mode; ~32,655 objects; use ?mock=true for the old example.
- New rule: prompts are numbered A-001, A-002… and saved in prompts/teammate/ automatically, with your rows in the teammate section of prompts/INDEX.md. Your onboarding opener is A-001. Your Current status will list your next 3 tasks.
- /api/conjunctions is live (M2.4): real conjunctions with pc=null / UNASSESSED until Phase 3; may return 503 SCREENING_IN_PROGRESS for the first ~45 seconds after server start.
  - How it behaves:
    - The default ISS screen starts in the background when the server starts.
    - Until it finishes, the endpoint returns 503 `{"error": {"code": "SCREENING_IN_PROGRESS", ...}}` with a `Retry-After: 10` header. Please show a "screening…" state and retry.
    - Results are cached per (asset_id, days, report_km) and catalog version. The first request for other parameters also starts a background screen and returns 503 (ISS about 40 s, Cartosat-3 about 61 s).
    - Every 2 h the catalog reloads and a new screen runs; meanwhile the previous result is served (no 503).
  - Other responses:
    - The degradation parameters are echoed in `degradation` but don't change results until M5.1.
    - Unknown `asset_id` returns 404 `ASSET_NOT_FOUND`; a failed screen returns 500 `SCREENING_FAILED` (the next request retries).
    - `?mock=true` returns the example.
  - `tca_utc` now has fractional seconds, e.g. `2026-12-15T15:30:52.456000Z` (still ISO 8601 with `Z`; `new Date(...)` parses it). The conjunction `id` keeps whole seconds.
- **/api/conjunctions now has real Pc (M3.3, prompt M-008):** A2.3 (encounter view) and A3.1 can switch to LIVE.
  - Every conjunction is assessed: `pc` (Foster 2D), `pc_method: "foster2d"`, `risk_score` and `risk_level` per Section 5.2, and `encounter_plane` filled.
  - `pc_mc` is a number only when Pc ≥ 1e-5 (100,000 Monte Carlo samples can't resolve smaller values); otherwise `null`.
  - `confidence` and `briefing` stay `null` until M4.1.
  - Encounter-plane convention (same as NASA CARA): x points along the miss vector, so `miss_z_km` is always 0 and `miss_x_km` equals the miss distance. `angle_deg` is the ellipse's major axis measured from x toward z, in [-90, 90). Draw the ellipse at the origin and the hard-body circle at (miss_x, miss_z), or the reverse: Pc is the same.
  - Real values can be tiny, e.g. `8.1e-140`: show "< 1e-10" or "1 in N" with a floor.
  - Sigmas can be tens of km (old or low-altitude TLEs), much bigger than the miss.
- **Default asset is now Cartosat-3 (NORAD 44804)**, catalog name "CARTOSAT 3": for `/api/catalog`, `/api/conjunctions` and the start-up screen. Use `?asset_id=25544` for the ISS.
  - teammate's local `.env` (`ASSET_NORAD_ID`) needs the same change.
  - The first Cartosat-3 screen takes ~65 s after server start, with 503 `SCREENING_IN_PROGRESS` until then.
- **Times now always have exactly 3 decimals**, e.g. `2026-12-18T03:50:26.734Z`, in every response, including `generated_at`, `epoch_utc` and mock responses. The example files in `contracts/examples/` still use 0 decimals (valid input); the API re-serialises them with `.000Z`. `new Date(...)` parses both. The conjunction `id` keeps whole seconds.
- **Catalog numbers above 99999** (1,640 objects in the current catalog, e.g. BABY BIRD 100893) use the Alpha-5 TLE format: `1 A0893U ...` (A = 10, so A0893 = 100893).
  - `norad_id` in our JSON is always the full integer (100893). Use it as the ID, never `satrec.satnum`.
  - satellite.js (current docs): `twoline2satrec` parses these TLEs and propagates them normally, but `satrec.satnum` is the string `'A0893'`. Newer versions have `alpha5ToNumber` to convert it. Not checked: which satellite.js version you use, or whether an older one fails on them; please test one with BABY BIRD.
- **Pending contract changes, please approve with your contracts v1 sign-off (B0.2):**
  1. Default asset Cartosat-3 (44804) instead of the ISS (PROJECT_CONTEXT.md 5.2 and Section 14, v1.3).
  2. Output times with exactly 3 decimals (Section 8.1 and Section 14, v1.3).
  3. Earlier proposal: `engine.load_catalog(source: str = "celestrak", ...)` becomes `load_catalog(source: str = "auto", ...)` (Section 8.4). `"auto"` uses Space-Track when credentials are in `.env`, otherwise CelesTrak; `"spacetrack"` is a new explicit value. Your planned `source="file"` calls are unchanged. Details are in my M1.1b log entry. Once you approve, a `[shared]` PR updates Section 8.4.
  4. New (M-009): `ManeuverPlan.recommended.delta_v_ms`, `options[].delta_v_ms` and `return_burn.delta_v_ms` are signed along `direction` (+ prograde / outward / orbit-normal); `total_delta_v_ms` is the sum of magnitudes (Section 8.3.3). Details are in my M4.2 entry.
- **Manoeuvre endpoint is live (M4.4, prompt M-009): A4.1 can switch to LIVE.** `GET /api/conjunctions/{id}/maneuver?pc_target=1e-6` returns a real `ManeuverPlan` with `source: "live"` for any conjunction `id` from the current `/api/conjunctions` result (any asset already screened).
  - Responses:
    - 200: the plan (cached per id and pc_target).
    - 503 `PLANNING_IN_PROGRESS` with `Retry-After: 10`: planning takes ~11–13 s for Cartosat-3, so the first request usually gets this. Show "planning…" and retry; the second request ~3 s later gets the plan.
    - 422 `NO_MANEUVER_NEEDED`: Pc is already ≤ pc_target (most LOW events). Show "no burn needed", not an error.
    - 422 `NO_FEASIBLE_MANEUVER`: no burn up to 1 m/s passes all checks (e.g. TCA less than one orbit away). Show the message.
    - 404 `CONJUNCTION_NOT_FOUND`: id not in a current screen (e.g. after the 2-hourly catalog reload); refetch `/api/conjunctions`.
    - 500 `PLANNING_FAILED`: the next request retries.
    - `?mock=true` still returns the example plan.
  - `delta_v_ms` is **signed** along `direction`: + prograde / outward / orbit-normal, − the opposite. The return burn is usually negative. `total_delta_v_ms` is the sum of magnitudes. This is a contract clarification for B0.2 (proposal in my M4.2 entry).
  - `trajectory_before` / `trajectory_after`: ECEF km every 60 s from the burn to TCA + 1 orbit (~2,975 points each for Cartosat-3), same timestamps, so they can be drawn as two polylines or diffed.
  - `secondary_conjunctions`: other close approaches ≤ 5 km after the burn, fully assessed (pc, level, briefing).
- **`confidence` and `briefing` are now filled on every conjunction (M4.1).** Briefing example: "MEDIUM risk: CZ-4C DEB passes 1.34 km from CARTOSAT 3 at 03:50 UTC on 18 Dec 2026, in 81.0 h. Collision probability 1.4e-5 (about 1 in 72,000). Monitor; an optional burn is available. Confidence is low (0.35): wait for fresher tracking data before deciding." Below 1e-10 it says "below 1 in 10 billion". Most real events have confidence 0.2–0.4 (TLEs days old, in-track sigmas of tens of km).
- **`pc_mc` is now a number whenever Pc ≥ 1e-6** (was 1e-5), from an adaptive 100,000–20,000,000-sample Monte Carlo.
- **Scenarios are read from `scenarios/output/*.json` (your A4.2 output goes there).** Each file is one `ScenarioDetail` (`{scenario, conjunctions, maneuvers}`), the name is the file name without `.json` (letters, digits, `-`, `_`). `/api/scenarios` lists them with `source: "scenario"`; an invalid file is skipped in the list (and logged) and returns 500 `SCENARIO_INVALID` on its own. While the folder has no `.json` files, both endpoints return the contract examples with `source: "mock"`, as before. Nothing in `scenarios/` was changed.
---

## Log entries (newest first)

### 2026-12-15 · Phase 6 · M6.4 teammate's remaining A-tasks (prompt M-012)

**Task:** "Analyse the tasks that teammate must do and do those."
**Ownership override (extended):** Mani asked for this directly, so this task extends the M6.3 override to teammate's `scenarios/`, `benchmarks/` and `docs/pitch/` areas. teammate has logged no work yet (TEAM_LOG still at Phase 0), so nothing of his is overwritten. His log, prompts and INDEX section were not touched.
**Triage of teammate's open tasks:**
- Done earlier in M6.3: A0.1, A0.2, A1.1, A1.2, A2.1, A2.3, A3.1, A4.1.
- Done now: A4.2 (all scenarios incl. the deceptive miss), A5.1 (replay timeline), A5.2 (robustness lab UI), A3.2 and A5.4 (benchmarks), A6.1 (pitch deck), A6.2 (demo script; the video is still to record).
- Covered by Mani's engine: A2.2 (Iridium/Cosmos history is in `engine.load_catalog("spacetrack_history", ...)`, cached).
- Skipped: A1.3 3D asset model (optional).
- Needs teammate or his accounts: B0.1, B0.2, A5.3 deployment, the backup video, B6.1 rehearsals.
**What was done:**
- `scenarios/build_scenarios.py`: Iridium replay at T−3 d, T−2 d, T−1 d and T−12 h (`iridium-cosmos-2009[-t2d|-t1d|-t12h]`), and `deceptive-miss-cartosat3`: the synthetic threat's exact geometry with `age_offset_days=7`.
- Frontend:
  - Replay timeline (Plotly: Pc per analysis time, coloured by level; click a point to load that run). It is shown for any scenario series (same asset and title prefix).
  - Robustness lab: sliders for extra TLE age, position noise and dropped objects, then a re-screen through `/api/conjunctions`. It shows a clean-vs-degraded summary, and plans are disabled on degraded data.
  - Fixed a race: a slow live screen could overwrite a scenario loaded meanwhile (load token).
- `benchmarks/run_benchmarks.py` → `benchmarks/results.md` / `.json`: screening speed, planning time, Foster vs Monte Carlo on every event with both values, and the CARA test cases.
- `docs/pitch/build_deck.js` → `docs/pitch/OrbitShield_pitch.pptx` (9 slides, numbers read from the repo outputs, speaker notes) and `docs/pitch/demo_script.md` (5-minute run sheet, who says what, fallbacks).
**Outputs:**
- Deceptive miss: same 0.20 km miss as the HIGH case, Pc 6.1e-6 (vs 5.9e-4), MEDIUM, confidence 0.11 (vs 0.79), 1σ ellipse 27.8 km (vs 0.94 km). The planner finds no feasible burn ≤ 1 m/s for it (altitude limit / non-linear check), so the scenario has no plan.
- Iridium timeline: HIGH 6.6e-4 (T−3 d), MEDIUM 4.5e-5, HIGH 1.2e-4, MEDIUM 2.5e-6 (T−12 h), as in `notebooks/mani/iridium_replay.md`.
- Benchmarks (`OFFLINE=1`, 32,674 objects, 12-CPU laptop):
  - 7-day Cartosat-3 screen with Pc and Monte Carlo: 23.1 s, 14 events.
  - Plan for the top event: 5.4 s.
  - Foster vs Monte Carlo: within 0.165 orders of magnitude over 21 events.
  - CARA: 13 tests passed (12 cases + count check).
- Browser check (built-in browser): replay timeline loads and a click switches to T−1 d; the deceptive scenario shows MEDIUM, 0.20 km, Pc 6.1e-6, confidence 0.11. Robustness lab at +7 d: 14 events, 7 with Pc ≥ 1e-6, mean confidence 0.08 (clean: 4 and 0.47). Console: only the config.js 404 and the screening 503 retries.
- Deck: `validate.py` passes; every slide rendered through PowerPoint and checked by eye. Fixed a log-axis crossing, a wrapping title and spacing.
**Files changed:** `scenarios/build_scenarios.py`, `scenarios/output/*.json` (4 new: deceptive + 3 Iridium runs; 2 regenerated), `frontend/index.html`, `css/style.css`, `js/api.js`, `js/charts.js`, `js/main.js`, `benchmarks/` (new), `docs/pitch/` (new), `backend/tests/test_api.py` (deceptive-miss assertion in the scenario-output test).
**Tests / results:** `pytest backend/tests`: 219 passed.
**Decisions:**
- The deck is a .pptx (the hackathon has a PPT round), generated by a script so its numbers follow the repo.
- The deceptive miss reuses the robustness lab's `age_offset_days` on the whole catalog (no per-object age in the engine facade). Its description says so.
**Placeholders / assumptions:**
- Rebuilding the deck needs `pptxgenjs` (`npm install`) and, for theme colours, `PPTX_SKILL` pointing at a folder with `scripts/apply_theme.js`; the committed .pptx already has them.
- Benchmark numbers are from one laptop run; re-run before the final slide.
- Same as M6.3: scenario files hold Space-Track-derived results; frontend CDNs need internet.
**Issues:** none new (the `make_synthetic_threat` +30 h convergence issue from M6.3 still applies; the script tries nearby TCAs).
**Next:** merge #19, push M6.4, rehearsals and video with teammate.

---

### 2026-12-15 · Phase 6 · M6.3 demo frontend (prompt M-011)

**Task:** Build the demo frontend so the whole 5-minute demo runs on the backend: globe, alerts, encounter view, manoeuvre panel, the Iridium replay and the synthetic HIGH threat.
**Ownership override:** Mani decided to take over teammate's frontend work for this task only (`frontend/`, and `scenarios/` for the demo scenario files). Reason: teammate's only frontend work (A0.1, a Cesium skeleton) was never pushed and exists only in his cloud workspace, and the demo needs a working frontend now. teammate's log, prompts and INDEX section were not touched. teammate's A0.1, A0.2, A1.1, A1.2, A2.1, A2.3, A3.1, A4.1 and part of A4.2 are covered by this work; he may replace or extend it.
**What was done:**
- `frontend/index.html`, `css/style.css`, `config.example.js` (copy to the gitignored `config.js`). No Cesium ion token → a banner and Cesium's bundled Natural Earth II imagery, no ion requests.
- `js/api.js`: every call; MOCK (`../contracts/examples/`, `?mode=MOCK` or the button) and LIVE (`API_BASE_URL`, default `http://localhost:8000`). 503 `*_IN_PROGRESS` is retried after `Retry-After` (capped at 5 s) with a "Screening…/Planning…" status.
- `js/globe.js`: the catalog as points (satellite.js SGP4 → ECEF via GMST), coloured by type, propagated 3,000 objects per frame so 32k points stay smooth; the asset as a labelled point with a one-orbit line; Cesium clock and timeline; TCA marker and fly-to; before/after trajectories.
- `js/panels.js`: alerts sorted by level, then score, Pc and TCA; coloured by level; `null` Pc → "not assessed"; Pc also "1 in N" (below 1e-10 → "below 1 in 10 billion"). Encounter facts and briefing; the plan (burn, signed Δv, return burn, constraints, briefing).
- `js/charts.js` (Plotly): encounter plane (1σ and 3σ ellipses at the origin, hard-body circle at (miss_x, miss_z), miss point; works for v1 and v2), fuel-vs-risk (|Δv| vs Pc after, log-log, target and Pc-before lines, recommended burn ringed).
- Alert click: clock jumps to TCA; TCA point from the plan's pre-burn trajectory (nearest sample), else SGP4 of the asset; globe flies there. Trajectories drawn only ±50 min around TCA (the full burn→TCA+1 orbit run is days of loops).
- "0 new conjunctions" badge: HIGH/CRITICAL events in `secondary_conjunctions` other than the avoided object (the list holds every close approach after the burn, mostly pre-existing ones, so a raw count would mislead).
- **Scenarios through the existing API, no backend change:** new `scenarios/build_scenarios.py` (engine facade only) writes `scenarios/output/iridium-cosmos-2009.json` and `synthetic-threat-cartosat3.json`; `/api/scenarios` already serves that folder. The scenario picker switches to them; a scenario more than 30 days from the catalog time (Iridium 2009) hides today's catalog.
**Outputs:**
- Iridium replay (as of T−3 d, cached gp_history): 1 event, COSMOS 2251, HIGH, Pc 6.6e-4, miss 0.688 km, TCA 2009-02-10 16:55:59.893Z; plan −0.0062 m/s, 47.2 h before, Pc after 6.9e-7.
- Synthetic threat (snapshot of 2026-12-14 20:24 UTC + threat): 16 events; SYNTHETIC DEBRIS (DEMO) #90000 HIGH, Pc 5.9e-4 (1 in 1,700), 0.20 km, TCA +31 h; plan +0.0292 m/s in-track 28.6 h before, Pc after 7.2e-7, miss 3.50 km, total 0.0585 m/s, badge 0 new high-risk.
- Browser check (built-in browser, `OFFLINE=1` backend, `python -m http.server 5500`): globe with the full snapshot catalog; 14 live alerts after the ~20 s screen; clicking OBJECT B (MEDIUM, 3.8e-5) shows the encounter plot, flies to TCA and shows the plan (+0.11 m/s, Pc 6.1e-7, 0 new high-risk); both scenarios load, synthetic shows HIGH; MOCK mode shows the UNASSESSED / null-Pc example.
- Console: only the expected 404 for the missing `frontend/config.js` and the 503 responses while screening (retried by design). No JavaScript errors.
**Files changed:** `frontend/` (new: index.html, config.example.js, css/style.css, js/api.js, globe.js, panels.js, charts.js, main.js), `scenarios/build_scenarios.py` and `scenarios/output/*.json` (new), `backend/tests/test_api.py` (+1 test: scenario outputs parse as `ScenarioDetail` and the synthetic HIGH event has a plan).
**Tests / results:** `pytest backend/tests`: 219 passed (+1).
**Decisions:**
- Scenarios use the existing `/api/scenarios`; no new endpoint.
- With files in `scenarios/output/`, `/api/scenarios` no longer falls back to the contract examples (as designed in M4.4). MOCK mode still shows them.
- Badge counts only HIGH/CRITICAL new events (enum-based, so no threshold is hard-coded in the frontend).
- The synthetic scenario only pre-plans the top event (planning all 16 takes minutes and they are MEDIUM/LOW).
**Placeholders / assumptions:**
- Cesium 1.124, Plotly 2.35.2 and satellite.js 6 come from CDNs: the frontend needs internet even with `OFFLINE=1`. Vendor them for an offline venue.
- The synthetic scenario's times are tied to the snapshot (TCA 2026-12-16 03:24Z). Re-run `python scenarios/build_scenarios.py` after a new snapshot.
- `scenarios/output/*.json` hold results derived from Space-Track data (names, TLE ages, ECEF trajectories), not TLEs. Mani to decide whether that is fine to commit/push given the redistribution rule.
- Real Cesium ion imagery is not verified (no token in this environment).
**Issues:**
- `make_synthetic_threat` did not converge for TCA = snapshot + 30 h, +30.5 h or +29.5 h (position error 7–10 km); +31 h worked. The build script tries nearby TCAs. The fit in `data/synthetic.py` could be made more robust later.
- The encounter plot zooms to the 3σ ellipse; with tens-of-km sigmas the 20 m hard body is too small to see (that is the "small miss, low Pc" story, but a zoom inset would help).
**Next:** Mani's OK to push and open the PR; then M6.2, M6.1.

---

### 2026-12-15 · Phase 6 · M6.1 prep: offline snapshot and README run section (prompt M-010)

**Task:** A catalog snapshot for offline demos, `OFFLINE=1`, and the README "Run it" section.
**What was done:**
- `python -m orbitshield.data.snapshot` (new `data/snapshot.py`): loads the catalog as the API does (source "auto"), then writes `data/snapshot/catalog.json` (contract JSON) atomically, plus `data/snapshot/.gitignore` containing `*`.
- **Redistribution:** Space-Track's user agreement does not allow redistributing its data. The snapshot is for our own laptops: never commit or share it; each person takes their own.
- `OFFLINE=1` in `.env` (`config.OFFLINE`):
  - `engine.load_catalog()` ("auto", what the API uses) returns the snapshot and never downloads; a note in `notes` gives the snapshot time.
  - `"spacetrack_history"` uses its cache only; an uncached range raises instead of downloading.
  - No snapshot → 503 `CATALOG_UNAVAILABLE`, with the command to run in the message.
- README "Run it" only: venv, `.env` keys (Space-Track, `ASSET_NORAD_ID`, optional `OFFLINE`/`SCREEN_WORKERS`), server, `/docs`, offline mode, tests.
**Outputs:**
- Real snapshot: 32,674 objects (Space-Track, generated 2026-12-14 20:24 UTC), 10.1 MB. Loads offline in 2.3 s.
- `git status` does not show it.
**Files changed:** `backend/orbitshield/data/snapshot.py` (new), `config.py`, `engine.py`, `backend/tests/test_offline.py` (new), `README.md` (Run it section only, as the prompt allowed).
**Tests / results:** `pytest backend/tests`: 218 passed (+5).
- Snapshot round trip and `.gitignore`.
- `OFFLINE=1`: the engine and `/api/catalog` serve the snapshot with every download patched to fail; history is cache-only; no snapshot gives 503.
**Decisions:**
- `.gitignore` is shared, so the script writes its own `data/snapshot/.gitignore` instead of editing the root one.
- Offline ignores `as_of` for "auto" (`shortcut:` comment in engine.py); historical replays use the cached gp_history.
- Screens start at the snapshot's `generated_at` (the API already uses the catalog time), so the demo shows the same events every time.
- `OFFLINE` is not added to `.env.example` (shared file): it is documented in the README. Adding it is a small `[shared]` change for B0.2.
**Placeholders / assumptions:** none.
**Issues:** none.
**Next:** morning report; teammate's B0.2 sign-off on PR #16.

---

### 2026-12-15 · Phase 5 · [shared] Contract v2 proposal (prompt M-010)

**Task:** Propose contract v2 as an unmerged `[shared]` PR for teammate's B0.2 sign-off.
**Contract change proposal (Section 8.5 step 1):** branch `shared/contract-v2`, PR #16 (https://github.com/manii376/orbitshield/pull/16), **not merged**. No field added, renamed or removed. Changes:
1. Example times with 3 decimals (all outputs already had them).
2. Signed `delta_v_ms` (+ prograde/outward/normal); the return burn has the opposite sign; total = sum of magnitudes. The maneuver example's return burn is now −0.041.
3. `miss_z_km` always 0 (CARA frame). The examples are now miss_x = miss distance, miss_z = 0; example 1's ellipse angle moved 5.0° → 20.4° so its Pc stays 2.4e-4.
4. `load_catalog` default `"auto"`, sources `"spacetrack"` and `"spacetrack_history"` (+ `norad_ids`); `run_pipeline(as_of=...)`, `start` optional; `make_synthetic_threat`.
5. A full error-code table (Section 8.2), incl. `SCREENING_IN_PROGRESS`, `PLANNING_IN_PROGRESS`, `NO_MANEUVER_NEEDED`, `NO_FEASIBLE_MANEUVER`; `models.ErrorCode` enum.
6. Section 14 rows: adaptive Monte Carlo, the re-screen rule, the confidence scale, contract v2.

Who is affected: teammate's MOCK mode (it reads the examples): the negative return burn and `miss_z_km` 0.
**Files changed (on the PR branch only):** `PROJECT_CONTEXT.md` (Sections 8 and 14, contents line), `contracts/examples/*.json`, `backend/orbitshield/models.py`, `backend/tests/test_pc.py`, `backend/tests/test_contracts.py`.
**Tests / results:** `pytest backend/tests` on the branch: 215 passed.
- New tests: the v2 example rules (miss_z 0, opposite Δv signs, total = sum of magnitudes) and every API error code in `ErrorCode`.
**Decisions:**
- This log entry is on main, not on the PR branch, so the unmerged branch doesn't conflict with later log edits.
- The doc's JSON copies were checked to equal the example files.
**Placeholders / assumptions:** none.
**Issues:** needs teammate's sign-off; merge only after it.
**Next:** M6.1 prep.

---

### 2026-12-15 · Phase 5 · M5.5 Synthetic threat generator (prompt M-010)

**Task:** `engine.make_synthetic_threat(...)`: a demo debris object, built with `sgp4init`, that meets the asset as asked.
**What was done:**
- `data/synthetic.py` (new) and `engine.make_synthetic_threat(asset_id, tca, miss_km, relative_speed_kms, approach="crossing", catalog=None)`. Returns a `CatalogObject`: "SYNTHETIC DEBRIS (DEMO)", type DEBRIS, the lowest NORAD ID in 90000–90999 not used in the catalog (none are used in today's Space-Track catalog).
- Geometry at the TCA:
  - The debris velocity is the asset's rotated about the radial axis by θ = 2·asin(v_rel / 2|v|): same speed, so a realistic orbit at the asset's altitude.
  - The miss offset is the radial direction made perpendicular to v_rel, so the TCA is a true minimum.
  - "head-on" = the same with θ ≥ 150° (v_rel ≥ ~14.7 km/s in LEO). A slower head-on needs a sub-circular speed: my first version did that and put the perigee 36 km below the surface.
- Fit: Newton iteration on all six SGP4 mean elements through a TLE round trip, in non-singular form (e·cos ω, e·sin ω, λ = ω + M) because near-circular orbits made the plain form stall at 4–100 km errors.
  - Two stages: first with the epoch at the TCA (the osculating guess is km-close), then carried back to the asset's TLE epoch with SGP4's own secular rates and refined.
  - ~0.01 s per threat. Result on Cartosat-3: TCA within 1 ms, miss within 0.3 m, relative speed exact (0.5–15 km/s).
**Outputs** (`notebooks/mani/synthetic_demo.md`): Cartosat-3, threat at now + 30 h, 0.2 km, 14 km/s crossing:
- Found at TCA +0.002 s, miss 0.2022 km, Pc **6.1e-4** (MC 6.2e-4), **HIGH** (score 80), confidence 0.80.
- Plan (4.3 s): **−0.0292 m/s** in-track 24.5 h before TCA → Pc 6.4e-7, miss 3.04 km.
- Return +0.0293 m/s; total **0.0585 m/s**; altitude change 0.106 km; 17 secondary conjunctions, worst 3.5e-5 (OBJECT B, already 3.8e-5 before).
**Files changed:** `backend/orbitshield/data/synthetic.py` (new), `engine.py`, `backend/tests/test_synthetic.py` (new), `notebooks/mani/synthetic_demo.md` (new).
**Tests / results:** `pytest backend/tests`: 213 passed (+9).
- The screen finds the threat with TCA < 1 s and miss < 50 m of the request, and the relative speed < 0.05 km/s off. Cases: crossing 14, 3 and 0.8 km/s; head-on 15.2 km/s; misses 0.05–1.5 km.
- The planted threat is CRITICAL (Pc > 1e-4, TCA < 24 h).
- IDs don't clash; impossible geometry and an unknown asset raise.
**Decisions:**
- The relative speed for the demo is 14 km/s (the prompt gave none; typical for LEO crossings).
- The TLE epoch is the asset's: the threat looks as fresh as the asset's data, not a future-dated TLE.
- B* = 0 (no drag): fine for a few days.
- `catalog` is an extra optional argument (the asset's TLE comes from it).
**Placeholders / assumptions:** none.
**Issues:** the threat's orbit crosses the asset's again on later passes (Pc ≤ 2.2e-7 in the demo).
**Next:** contract v2 (shared PR, unmerged).

---

### 2026-12-15 · Phase 5 · M5.4 Historical replay: Iridium 33 – Cosmos 2251 (prompt M-010)

**Task:** Backend support for historical runs; replay the 2009 collision with only the TLEs available at T−3 d, T−2 d, T−1 d and T−12 h.
**What was done:**
- `spacetrack.load_history(norad_ids, as_of)`: each object's latest element set with epoch ≤ as_of, ages relative to as_of, source `scenario`.
  - Space-Track gp_history policy "1 / lifetime": one cache file per set of IDs (`data/cache/spacetrack/gp_history_ids_<ids>.json`) records its epoch range.
  - A request needs [as_of − 10 d, as_of]; only the uncovered days are queried and merged (deduplicated by TLE line 1), so no element set is downloaded twice. Rows are filtered to the IDs asked for.
- `engine.load_catalog(source="spacetrack_history", norad_ids=[...], as_of=...)`.
- `engine.run_pipeline(..., as_of=...)`: the analysis time. Without a catalog it loads the default source as of then; `start` is now optional (defaults to as_of, else the catalog time).
- Verified facts:
  - Collision ~16:56 UTC, 10 Feb 2009 (CelesTrak event page: "1656 UTC"; SOCRATES' predicted TCA 16:55:59.806 UTC; predicted miss 584 m in the report issued 15:02 UTC).
  - NORAD 24946 = "IRIDIUM 33" (CelesTrak page and Space-Track records); 22675 = "COSMOS 2251" (Space-Track gp_history records).
**Outputs** (`notebooks/mani/iridium_replay.md` + `.json`; T = 16:56:00 UTC):

| as_of | Predicted TCA − T | Miss km | Pc | Level | Confidence | Plan (Δv, Pc after) |
| --- | --- | --- | --- | --- | --- | --- |
| T−3 d | −0.11 s | 0.688 | 6.6e-4 | HIGH | 0.90 | −0.0062 m/s, 6.9e-7 |
| T−2 d | −0.23 s | 1.039 | 4.5e-5 | MEDIUM | 0.95 | −0.0050 m/s, 2.5e-10 |
| T−1 d | −0.19 s | 0.584 | 1.2e-4 | HIGH | 0.97 | −0.0050 m/s, 5.6e-7 |
| T−12 h | −0.20 s | 0.698 | 2.5e-6 | MEDIUM | 0.97 | −0.0050 m/s, 3.8e-7 |

- Honest reading:
  - The encounter is found 3 days ahead with the TCA right to 0.25 s, and the T−1 d run reproduces SOCRATES' predicted TCA exactly.
  - The level reaches HIGH on 2 of 4 runs only; the miss swings 0.58–1.04 km with each new TLE, as SOCRATES' did.
  - The actual miss was ~0, so the TLE-based miss was ≥ 0.6 km wrong. Our 2026-calibrated covariance gives a 0.17 × 0.08 km ellipse at T−12 h: **overconfident for 2009 TLEs**, which is why Pc falls as the data gets fresher.
  - The 5–6 mm/s burns are only "enough" under that small ellipse.
**Space-Track use:** 4 gp_history queries (one 11-day range, then 3 one-day gaps), 12 requests over about 4 minutes, all cached for good. 55 element sets, 28 Jan–11 Feb 2009.
**Files changed:** `backend/orbitshield/data/spacetrack.py`, `engine.py`, `backend/tests/test_spacetrack.py`, `notebooks/mani/iridium_replay.md` (new), `iridium_replay.json` (new).
**Tests / results:** `pytest backend/tests`: 204 passed.
- New gp_history tests: one download; covered requests re-query nothing; only the gap days are fetched; merged without duplicates; the epoch ≤ as_of rule; missing objects noted.
- Also tested: a bad response caches nothing; the engine needs norad_ids and as_of.
**Decisions:**
- The availability rule is epoch ≤ as_of. Publication lags the epoch by a few hours, so a TLE published just after as_of could be used. Space-Track's `CREATION_DATE` is downloaded too (in the cache) but not used: for 2009 records it isn't known to be the original publication time.
- A 10-day look-back; source `scenario` for historical catalogs.
- 16:56:00 UTC as T (the exact second isn't published as observed).
**Placeholders / assumptions:** `HISTORY_LOOKBACK_DAYS = 10`.
**Issues:**
- The calibrated covariance is overconfident for 2009-era TLEs.
- A conservative covariance scale for old/unvalidated TLE sources, or a minimum-miss rule in the planner, is candidate work (in Current status).
**Next:** M5.5.

---

### 2026-12-15 · Phase 5 · M5.3 Performance and caching (prompt M-010)

**Task:** Full Cartosat-3 7-day screen < 30 s, a manoeuvre plan < 10 s, identical results; pre-plan the top events after each screen.
**What was done:**
- Profiled the serial screen: 60.8 s = SGP4 propagation 35.3 s + search 22.6 s + refinement 1.9 s, all inside the per-chunk loop.
- **Parallel screening** (`screening/workers.py`, new): chunks of candidates go to a pool of persistent worker processes.
  - SGP4's C extension holds the GIL, so threads gave no gain (measured 1.14 s vs 1.08 s).
  - Workers are started as `python -m orbitshield.screening.workers` and fed over pipes. Unlike multiprocessing's spawn, this never re-imports the caller's main script, so scripts using the engine need no `if __name__ == "__main__":` guard.
  - `screen_chunk` is a pure function; the serial path calls the same function. If a worker fails, the remaining chunks run in-process.
  - `config.SCREEN_WORKERS` = min(6, cores − 1) (env override); `SCREEN_CHUNK_OBJECTS` 250 → 100 (~150 MB peak per worker; the machine had ~2.7 GB free).
- **Planner:**
  - The two-body + J2 right-hand side was rewritten with fewer temporary arrays: same formula, differences at 2.6e-16 relative.
  - `secondary_conjunctions` reuse the assessment already made for the new-conjunction check, instead of a second pass with Monte Carlo.
- **Pre-planning (API):** after each clean screen, the 3 events with the highest Pc above 1e-6 are queued on the planner worker (default pc_target), so their first `/maneuver` request is usually a cache hit. New `_Plans.submit`.
**Outputs (same catalog and window for every row, 12,834 candidates, 14 events):**

| | Before | After |
| --- | --- | --- |
| 7-day screen | 60.8 s (1 process) | 18.5 s (6 workers, incl. pool start), 16.7 s (pool warm) |
| Screen + assessment (`run_pipeline`) | ~67 s | 18.2 s |
| Plan OBJECT B (100652, Pc 3.8e-5) | 12.5 s | 4.2 s |
| Plan OBJECT D (59808, Pc 2.8e-5) | n/a | 6.5 s |
| Plan CZ-4C DEB (37567, Pc 1.3e-5) | 13.6 s | 8.1 s |

- Serial and parallel screens give identical Conjunction lists (`model_dump` equal, 14 events).
- Plans:
  - OBJECT B: +0.110 m/s in-track, Pc after 6.1e-7.
  - OBJECT D: +0.088 m/s in-track, Pc after 8.4e-7.
  - CZ-4C: −0.057 m/s (retrograde) in-track, Pc after 9.6e-7, miss after 14.5 km, total 0.113 m/s.
**Files changed:** `backend/orbitshield/screening/workers.py` (new), `screening/screen.py`, `maneuver/delta.py`, `maneuver/planner.py`, `api/main.py`, `config.py`. Tests: `test_screening.py`, `test_api.py`.
**Tests / results:** `pytest backend/tests`: 202 passed (199 before).
- Parallel screen identical to serial: events and every near-cache array.
- A worker failure falls back to serial.
- Pre-planning queues the top 3 above target in Pc order, never twice; degraded screens are neither indexed nor pre-planned.
**Decisions:**
- Subprocess workers over pipes instead of `multiprocessing`, so engine users need no main guard. No numba: the RHS rewrite was enough and adds no dependency (nothing added to requirements).
- `pc_mc` is null on `secondary_conjunctions` (Foster only, validated against CARA). Monte Carlo still runs on every screened event with Pc ≥ 1e-6.
**Placeholders / assumptions:** `PREPLAN_TOP = 3`; 6 workers by default (memory, not cores, is the limit on this machine).
**Issues:** the first screen after a server start pays ~2 s of worker start-up. The worker pool uses ~1.5 GB while a screen runs.
**Next:** M5.4.

---

### 2026-12-15 · Phase 5 · M5.1 Robustness (prompt M-010)

**Task:** Make the degradation parameters real; handle bad inputs; robustness table for the pitch.
**What was done:**
- `data/degrade.py` (new), `degrade(catalog, asset_id, age_offset_days, noise_km, drop_fraction)`, seeded (`config.DEGRADATION_SEED` = 0):
  - `age_offset_days`: added to every object's TLE age (asset included) for the uncertainty model. Sigmas, Pc and confidence change; positions don't.
  - `noise_km`: each secondary gets a Gaussian TEME position error (1-sigma per axis), constant over the window, and its covariance gets + noise_km² on every axis. Never applied to the asset.
  - `drop_fraction`: removes that fraction of objects, never the asset.
  - Draws are indexed by NORAD ID, so each object always gets the same noise and drop draw: reproducible, and the 10% drop set is inside the 30% one.
- The degradation travels with the catalog as private pydantic attributes (never serialised; the contract JSON is unchanged), so screening, `assess` and the planner all use the degraded data:
  - `screen.screen` adds the offsets to the candidate samples and to the refinement states.
  - `risk/assess.state_at` returns a `State` (r, v, age, perigee, noise); `state_covariance` inflates by noise².
  - The near cache is keyed by (asset, degradation).
- `screen.conjunction_list` applies the degradation and returns the degraded catalog as a third value. `engine.run_pipeline` uses it; new `engine.degraded_catalog(...)` gives the same catalog for planning on degraded data.
  - The result's `degradation` block gives the values applied; notes add "Degraded for the robustness lab (seed 0): … N of M objects dropped".
- API `/api/conjunctions`: each degradation setting is its own cached background screen (it used to be only echoed).
  - Only clean screens are registered for `/maneuver`, because a degraded event can share its id with the real one.
- Bad inputs:
  - Empty or malformed TLE data: 0 objects, then "No TLE for NORAD …" (404 `ASSET_NOT_FOUND` in the API).
  - Unknown asset: `ValueError` / 404.
  - A catalog with only the asset: empty list.
  - NaN states (SGP4 failures): never form a bracket.
  - `assess_all` keeps a conjunction UNASSESSED (and names it in notes) if SGP4 fails at TCA, instead of failing the whole list. `state_at` also rejects non-finite states.
- **Data source fallback** (`engine.load_catalog("auto")`, only the first step may contact Space-Track):
  1. Space-Track: fresh cache or one download.
  2. CelesTrak: fresh cache or download.
  3. The Space-Track cache, however old.
  4. The CelesTrak cache, however old.
  - Each fallback is logged and added to `notes` ("Fallback to CelesTrak: Space-Track unavailable (…)"). Stale-cache warnings give the cache age ("using cached gp.json, 30.0 h old (stale)").
  - `cached_get` gained `fetch_allowed` / `stale_ok`.
  - Space-Track data with no usable TLE, or a corrupt cache, now raises instead of returning an empty catalog.
**Outputs:** robustness table in `notebooks/mani/robustness_results.md`. CZ-4C DEB vs Cartosat-3 (TCA 2026-12-18 03:50Z, miss 3.58 km on today's TLEs):

| Setting | Miss km | Pc | Confidence | Note |
| --- | --- | --- | --- | --- |
| clean | 3.58 | 1.29e-5 | 0.38 | 14 events, 4 with Pc ≥ 1e-6 |
| age +1 d | 3.58 | 1.37e-5 | 0.28 | |
| age +3 d | 3.58 | 8.14e-6 | 0.16 | |
| age +7 d | 3.58 | 2.33e-6 | 0.07 | ellipse 6.0 → 46.9 km: dilution |
| noise 0.5 km | 3.79 | 1.64e-5 | 0.38 | 16 events, 6 with Pc ≥ 1e-6 |
| noise 1 km | 4.01 | 1.57e-5 | 0.38 | 16 events, 9 |
| noise 2 km | 4.45 | 1.01e-5 | 0.38 | 18 events, 17 |
| drop 10% | 3.58 | 1.29e-5 | 0.38 | 14 events |
| drop 30% | n/a | n/a | n/a | 10 events, CZ-4C dropped |

**Files changed:** `backend/orbitshield/data/degrade.py` (new), `data/cache.py`, `data/spacetrack.py`, `data/celestrak.py`, `engine.py`, `models.py` (private attributes only), `screening/screen.py`, `risk/assess.py`, `maneuver/planner.py`, `api/main.py`, `config.py`. Tests: `test_robustness.py` (new), `test_spacetrack.py`, `test_api.py`, `test_screening.py`. Notebook: `notebooks/mani/robustness_results.md`.
**Tests / results:** `pytest backend/tests`: 199 passed (180 before).
- +14 robustness tests: identity without degradation; seeded, nested drops that spare the asset; Gaussian noise never on the asset; age and noise reaching the states; Pc and confidence moving the right way on the planted event; drop 100%; empty or malformed TLEs; unknown asset; asset-only catalog; NaN states; unassessable conjunctions kept.
- +5 source tests: the 4-step fallback, one Space-Track try only; the stale-cache age in the warning; no usable TLEs; a corrupt cache.
- The API degradation test now expects a separate screen.
**Decisions:**
- Noise is a constant inertial offset per secondary over the window: a simple model of a position-measurement error, not an orbit-consistent perturbation.
- Age offset doesn't change the reported `tle_age_days` (the prompt says "for the uncertainty model").
- Fallback order as the prompt asks: CelesTrak before a stale Space-Track cache, even if that cache is only hours old (CelesTrak has fewer objects, ~13k vs ~32k).
- Degraded screens aren't registered for manoeuvre planning (shared ids).
**Placeholders / assumptions:** `DEGRADATION_SEED = 0`.
**Issues:** the confidence formula ignores noise below the TLE in-track sigma (by design: hypot with a 6 km sigma), so the noise rows keep 0.38.
**Next:** M5.3.

---

### 2026-12-15 · Phase 5 · M5.0 Confirmations and confidence re-scale (prompt M-010)

**Task:** Record the confirmed re-screen rule; re-scale `confidence` so it is not "low" for nearly every event.
**What was done:**
- **Decision confirmed by Mani:** a burn is rejected only when its re-screen finds a new conjunction with Pc ≥ 1e-4 (`RESCREEN_REJECT_PC` = `PC_MANEUVER_TRIGGER`). Documented in `config.py`.
- New confidence = 1 / (1 + σ_in / σ½).
  - σ_in is the combined calibrated in-track sigma at TCA, √(σ_in1² + σ_in2²), so it grows with both TLE ages.
  - σ½ comes from calibration.json: σ_in for two low-regime TLEs both `CONFIDENCE_HALF_AGE_DAYS` = 3 days old (8.96 km).
  - Low regime (Cartosat-3), both TLEs at the same age at TCA:

    | Age | Confidence |
    | --- | --- |
    | 0.5 d | 0.96 |
    | 1 d | 0.89 |
    | 3 d | 0.50 |
    | 7 d | 0.16 |
    | 10 d | 0.08 |

    That meets the targets (≥ 0.7, ~0.5, ≤ 0.25).
  - Higher orbits (perigee ≥ 600 km) keep their accuracy longer, so the same ages give higher confidence there.
- Removed: the M4.1 miss-distance factor and the two placeholder scales (`CONFIDENCE_AGE_SCALE_DAYS`, `CONFIDENCE_SIGMA_SCALE`). Confidence is now purely about data quality.
- The "low confidence" sentence is unchanged below 0.4.
**Outputs:** Cartosat-3, 7 days from 2026-12-14 19:21:39Z (Space-Track refreshed since M-009: 14 events now, not 17; the earlier `gp.json` was overwritten by the 2-hourly refresh, so the 17 can't be re-run). Ages are each TLE's age at TCA (age now + time to TCA):

| Secondary | NORAD | Ages at TCA (d) | Pc | Old conf (M4.1) | New conf | Level |
| --- | --- | --- | --- | --- | --- | --- |
| OBJECT B | 100652 | 4.42 / 4.43 | 3.82e-5 | n/a | 0.317 | MEDIUM |
| OBJECT D | 59808 | 3.97 / 3.97 | 2.83e-5 | n/a | 0.365 | MEDIUM |
| CZ-4C DEB | 37567 | 3.54 / 4.14 | 1.29e-5 | 0.349 | 0.377 | MEDIUM |
| NUSAT-64 | 101099 | 4.10 / 6.28 | 1.96e-6 | n/a | 0.231 | MEDIUM |
| SPRITE | 100954 | 5.42 / 5.62 | 8.48e-7 | n/a | 0.230 | LOW |
| PEGASUS DEB | 39922 | 5.09 / 9.92 | 1.41e-7 | n/a | 0.113 | LOW |
| FLOCK 4H 30 | 66733 | 2.68 / 2.88 | 3.05e-10 | n/a | 0.536 | LOW |
| CELTEE 1 | 41850 | 4.18 / 4.34 | 2.24e-12 | n/a | 0.333 | LOW |
| CELTEE 1 | 41850 | 4.12 / 4.28 | 1.78e-12 | n/a | 0.340 | LOW |
| SATELIOT_8 | 100952 | 2.19 / 2.39 | 2.45e-13 | 0.610 | 0.628 | LOW |
| GYEONGGISAT-2A | 100950 | 2.19 / 2.39 | 8.75e-24 | 0.579 | 0.628 | LOW |
| GEN1A-2 | 69005 | 1.11 / 1.55 | 7.38e-46 | 0.751 | 0.816 | LOW |
| SBSS (USA 216) | 37168 | 1.77 / 2.19 | 2.30e-96 | 0.664 | 0.686 | LOW |
| ORBASTRO-JEN1 | 69006 | 0.52 / 0.63 | 0 (below double precision) | 0.837 | 0.949 | LOW |

**Files changed:** `backend/orbitshield/config.py`, `risk/assess.py`, `backend/tests/test_briefing.py`
**Tests / results:** `pytest backend/tests`: 180 passed.
- Confidence tests now check:
  - Bounded on 500 random sigmas.
  - Strictly decreasing in sigma and in either age, in both regimes.
  - 0.5 exactly at σ½.
  - The three age targets.
  - Higher orbits score higher at the same age.
**Decisions:**
- Confidence measures data quality only (calibrated in-track sigma), with no miss-distance term, so the age targets hold whatever the geometry. The dilution-region warning moves to the briefing only if needed later.
- σ½ is computed from calibration.json, not hard-coded, so a re-calibration keeps "3 days → 0.5".
**Placeholders / assumptions:** none (the two M4.1 placeholder scales are gone).
**Issues:** 9 of 14 events are still below 0.4. The ages that count are ages **at TCA**: a TLE that is 1 day old today is 4 days old at a TCA 3 days ahead, so events days away are legitimately low-confidence. The message now flips as TCA approaches and fresher TLEs arrive.
**Next:** M5.1.

---

### 2026-12-15 · Phase 4 · M4.4 Live manoeuvre and scenario endpoints (prompt M-009)

**Task:** `GET /api/conjunctions/{id}/maneuver` returns the real plan; `/api/scenarios` reads `scenarios/output/`; `engine.plan_maneuver` per Section 8.4.
**What was done:**
- `engine.plan_maneuver(conjunction, catalog, pc_target)` calls `maneuver/planner.plan`. It raises `NoManeuverNeeded` or `NoFeasibleManeuver` (both `ValueError`).
- `api/main.py`:
  - Every finished screen registers its conjunctions in `conjunction_index` (id → conjunction, catalog), so any asset already screened can be planned.
  - Manoeuvre endpoint:
    - 404 for an unknown id; 422 `NO_MANEUVER_NEEDED` before any work when Pc ≤ pc_target.
    - Otherwise one background planner worker, cached by (id, pc_target). The request waits up to 8 s (`PLAN_WAIT_S`), then answers 503 `PLANNING_IN_PROGRESS` with `Retry-After: 10`.
    - `NoFeasibleManeuver` gives 422 `NO_FEASIBLE_MANEUVER` (cached: it is deterministic). Other errors give 500 `PLANNING_FAILED` (not cached: retried).
    - `?mock=true` kept.
  - Scenarios: each `scenarios/output/<name>.json` is validated as `ScenarioDetail`. Names must match `[A-Za-z0-9_-]+` (no paths from the URL). Invalid files are skipped in the list (with a warning) and give 500 `SCENARIO_INVALID` on their own. With no files: the contract examples, `source: "mock"`.
**Outputs:** live server on port 8765, Cartosat-3: `/api/conjunctions` 200 after 80 s (17 events). GYEONGGISAT-2A's maneuver gave 422 `NO_MANEUVER_NEEDED`. CZ-4C gave 503 `PLANNING_IN_PROGRESS` at 8.0 s, then 200 `live` at 11.1 s, the same plan as below. `/api/scenarios` gave `mock` (the folder is empty).
**Files changed:** `backend/orbitshield/api/main.py`, `engine.py`, `backend/tests/test_api.py`
**Tests / results:** +6 API tests: in progress → live and cached per pc_target, not needed, infeasible/failed/retried, unknown id and mock, screen indexing, scenario files (valid, broken, names). An autouse fixture points the API at an empty temporary scenarios folder, so teammate's real files can't change the mock tests. The old "plan_maneuver not implemented" test was removed.
**Decisions:** the 503 pattern is the same as screening's. One planner worker: plans are CPU-bound and the screen uses its own worker.
**Placeholders / assumptions:** `PLAN_WAIT_S = 8` s (the prompt says "if it takes more than 10 s"; 8 s leaves margin for HTTP overhead).
**Issues:** planning takes 11–13 s on Cartosat-3, so the first request always gets one 503 (M5.3: pre-plan the top events after each screen).
**Next:** M5.1.

---

### 2026-12-15 · Phase 4 · M4.3 Re-screen, constraints, return burn (prompt M-009)

**Task:** Re-screen the burned trajectory over the whole window from cached candidate data; altitude constraint; return burn; trajectories; plan briefing.
**What was done:**
- `screening/screen.py` keeps a `NearCache` per asset after every screen: every candidate sample within 300 km (`RESCREEN_RADIUS_KM`) plus the gate distance of the asset, with the asset's own states.
- `screening/rescreen.py` replaces only the asset positions and re-runs the closest-approach rule (range-rate sign change, gate, Hermite + Brent) on those rows. A vectorised straight-line pre-check skips Brent on brackets that can't come within 5 + 2 km. That cut the re-screen from 37 s to < 1 s per call, with the same events.
- The cache is valid while the burned trajectory stays within 300 − 5 km of the screened one. The planner checks this (largest displacement on the CZ-4C plan: 37 km).
- `maneuver/planner._verify`, for each candidate, in Δv order:
  1. The non-linear delta (two-body + J2 pair from the burn) is added to SGP4.
  2. Pc against the secondary is recomputed.
  3. Altitude change (max radial offset until the return burn) ≤ 1 km.
  4. Return burn half an orbit after TCA, opposite in-track. Δa is measured exactly at the burn point and removed at the return point, comparing osculating values at one position so J2 short-period terms cancel. A first version compared the two trajectories and gave −0.104 m/s for a +0.0707 m/s burn; now −0.0708.
  5. Re-screen of the whole window, with the return burn included.
- New events (not the same pass of the same object within 600 s in the unburned re-screen) with Pc ≥ `RESCREEN_REJECT_PC` reject the candidate. The next one is tried, up to 10 per Δv value and 40 in total.
- `secondary_conjunctions`: every other approach ≤ 5 km after the burn, fully assessed (Pc, MC, briefing).
- `trajectory_before` / `trajectory_after`: ECEF km every 60 s from the burn to TCA + 1 orbit.
- Plan briefing in the contract-example style: burn, Pc before → after, miss after, other approaches and the worst Pc among them, altitude change against the limit, return burn and total.
**Outputs (real CZ-4C plan, below in M4.2):** return burn −0.0708 m/s at 2026-12-18 04:37:50Z; altitude change 0.255 km (limit 1 km); 8 secondary conjunctions, worst Pc 3.3e-6.
**Files changed:** `backend/orbitshield/screening/screen.py`, `screening/rescreen.py` (new), `maneuver/planner.py`, `config.py`
**Tests / results:** the re-screen reproduces the screened planted conjunction (TCA < 1 s, miss < 10 m); the end-to-end planner test checks the return burn, total, constraints and trajectories (see M4.2).
**Decisions:**
- **New-conjunction rule (differs from the prompt, please review):** the prompt says to reject a burn that creates a new conjunction with Pc ≥ pc_target (1e-6). On real data that rejected every burn: 16 of the 30 candidates checked were rejected for "new" events at 1e-6–3e-5.
  - With days-old TLEs, any pass within 5 km of a large-sigma object has Pc ~1e-6–1e-5 (dilution region). The unburned trajectory already has 7 such events in the window, and moving the asset a few km along-track trades some for others.
  - New config `RESCREEN_REJECT_PC` = `PC_MANEUVER_TRIGGER` (1e-4): a dodge must not create a conflict that would itself need a burn. Lower new events are listed in `secondary_conjunctions`, and the plan briefing gives the worst one.
  - Setting `RESCREEN_REJECT_PC = PC_MANEUVER_TARGET` restores the literal rule; with it, CZ-4C has no feasible plan (422 `NO_FEASIBLE_MANEUVER`).
- The return burn restores the semi-major axis; it does not undo the phase drift accumulated before it.
**Placeholders / assumptions:** `SAME_EVENT_S = 600` s for matching a pass before and after the burn; `MAX_PER_LEVEL = 10`, `MAX_VERIFIED = 40`.
**Issues:** none open.
**Next:** M4.4.

---

### 2026-12-15 · Phase 4 · M4.2 Manoeuvre planner (prompt M-009)

**Task:** Impulsive-burn search by burn time × direction × Δv with the delta method; smallest Δv meeting pc_target.
**What was done:**
- `maneuver/delta.py`: two-body + J2 (DOP853, rtol 1e-11, atol 1e-10).
  - `delta(r, v, dv, t)` integrates the nominal and burned states together and returns the difference, which is added to SGP4.
  - `stm` gives the state transition matrix by central differences.
- `maneuver/planner.plan`:
  - Burn times: max(window start, TCA − 48 h) to TCA − 1 orbit, every quarter orbit (118 for CZ-4C).
  - Directions: ±in-track, ±radial, ±cross-track (RIC at the burn).
  - Δv: 25 log-spaced values 0.005–1.0 m/s (`DELTA_V_GRID_POINTS`).
  - Search: every combination is evaluated with the linear STM (9,204 Foster evaluations, ~3 s): new TCA state, miss and Pc with the same covariances.
  - Candidates meeting pc_target are verified in order of Δv, then altitude change, then later burn, with the non-linear delta method (M4.3).
  - Recommended = first verified; its `pc_after` and miss are the non-linear values.
  - `options` = the 25-value sweep at the chosen time and direction (linear values; the chosen row uses the non-linear ones), each with `meets_target`.
- Pc ≤ pc_target gives `NoManeuverNeeded` (422 in the API).
**Outputs, real CZ-4C DEB (37567) plan (Cartosat-3, TCA 2026-12-18 03:50:26.734Z, miss 1.343 km), planned in 12.8 s:**

| Field | Value |
| --- | --- |
| Burn | 2026-12-16 03:50:26.734Z (48.0 h before TCA), in-track prograde |
| Δv | +0.0707 m/s |
| Pc before → after | 1.39e-5 → 4.90e-7 (linear estimate 2.91e-7) |
| Miss after | 13.776 km |
| Return burn | −0.0708 m/s at 2026-12-18 04:37:50.280Z |
| Total Δv | 0.1415 m/s |
| Altitude change | 0.255 km (limit 1 km, within station-keeping) |
| Secondary conjunctions | 8: SBSS (USA 216) 8.0e-95, GYEONGGISAT-2A 3.2e-19, SATELIOT_8 2.3e-11, OBJECT A 4.0e-26, CELTEE 1 1.8e-10, NUSAT-64 2.4e-6, ELECTRON KICK STAGE R/B 3.3e-6, SPRITE 1.7e-6 |
| Trajectories | 2,975 points each |

- Options: Δv 0.0567 m/s gives 1.08e-6 (just misses the target); 0.0882 gives 3.8e-8; 0.110 gives 1.5e-9.
**Files changed:** `backend/orbitshield/maneuver/delta.py` (new), `maneuver/planner.py` (new), `config.py` (`DELTA_V_GRID_POINTS`)
**Tests / results:**
- Delta method:
  - Zero Δv gives exactly zero change.
  - A 1 cm/s prograde burn on a circular 500 km orbit drifts 3·Δv·t within 10% after 5, 10 and 20 orbits (measured ratio 0.996).
  - The STM agrees with the non-linear delta within 0.1%.
- Planner on a planted 0.1 km conjunction (Pc > 1e-4):
  - The plan validates against the contract and meets the target.
  - `options` is consistent with `recommended`; return burn opposite and of similar size; altitude ≤ 1 km; trajectories at 60 s and ECEF.
  - Pc ≤ target raises `NoManeuverNeeded`; TCA < 1 orbit away raises `NoFeasibleManeuver`.
**Decisions:**
- **Contract proposal (Section 8.5, for B0.2): `delta_v_ms` is signed along `direction`** (+ prograde / outward / orbit-normal). The contract has one `direction` enum without a sign, and a return burn must be able to say "retrograde". The contract example (0.042) stays valid. `total_delta_v_ms` = |burn| + |return|.
- The linear STM is only used to rank candidates; every reported number is non-linear. The linear estimate is ~40% optimistic for CZ-4C (2.9e-7 vs 4.9e-7). That matters only near the target, where the non-linear check rejects a candidate and the next is tried.
**Placeholders / assumptions:** impulsive burns; the asset's covariance at TCA is unchanged by the burn (same TLE age); J2 only in the delta model (drag ignored over ≤ 3 days).
**Issues:** none open.
**Next:** M4.3.

---

### 2026-12-15 · Phase 4 · M4.1 Confidence and briefings (prompt M-009)

**Task:** A documented, monotonic, bounded `confidence`; template briefings; filled on every assessed conjunction.
**What was done:**
- `risk/assess.confidence` = 1/(1 + (age₁ + age₂)/A) × 1/(1 + (σ_in / max(miss, HBR))/S).
  - age = each TLE's age at TCA in days, clamped ≥ 0.
  - σ_in = combined in-track sigma (km), the hypot of both objects' in-track sigmas.
  - A = 10 days (`CONFIDENCE_AGE_SCALE_DAYS`), S = 20 (`CONFIDENCE_SIGMA_SCALE`). Fresh data and a sigma small against the miss give 1; ages summing to 10 days halve it; so does an in-track sigma 20× the miss.
  - Strictly decreasing in each age and in σ_in, increasing in miss, always in (0, 1].
- `briefing/templates.py`: conjunction briefing = level, secondary, miss, TCA (short UTC), hours to go, Pc as "about 1 in N" (2 significant figures; below 1e-10 "below 1 in 10 billion"), "above the 1e-4 threshold" when it is, then the action line:
  - Pc ≥ 1e-4: "Burn recommended: <plan summary>" ("open the manoeuvre planner" when no plan is attached; conjunction lists don't plan every event).
  - 1e-6 ≤ Pc < 1e-4: "Monitor; an optional burn is available."
  - Pc < 1e-6: "No action needed."
  - Confidence < 0.4 adds "Confidence is low (0.31): wait for fresher tracking data before deciding."
**Outputs, the 2 example briefings (real run):**
- CZ-4C: "MEDIUM risk: CZ-4C DEB passes 1.34 km from CARTOSAT 3 at 03:50 UTC on 18 Dec 2026, in 81.0 h. Collision probability 1.4e-5 (about 1 in 72,000). Monitor; an optional burn is available. Confidence is low (0.35): wait for fresher tracking data before deciding."
- GYEONGGISAT-2A (the deceptive miss: 2.29 km but Pc 5.0e-20): "LOW risk: GYEONGGISAT-2A passes 2.29 km from CARTOSAT 3 at 19:30 UTC on 16 Dec 2026, in 48.6 h. Collision probability is below 1 in 10 billion. No action needed."
**Files changed:** `backend/orbitshield/risk/assess.py`, `briefing/templates.py` (new), `config.py`
**Tests / results:** +17 in `test_briefing.py`:
- Confidence: bounded on 500 random inputs; monotonic in each age, sigma and miss; the two half-points.
- Briefings: 1-in-N formatting and the 1e-10 floor; the contract-example sentence; the action line at each Pc boundary; low confidence.
- The planted-conjunction assess test now checks that confidence and briefing are filled.
**Decisions:** confidence uses the in-track sigma (the dominant TLE error) relative to the miss, not the full covariance; simple and explainable in a demo.
**Placeholders / assumptions:** `# PLACEHOLDER:` A = 10 days and S = 20 are judgement values, not calibrated.
**Issues:** most real events have confidence 0.2–0.4, so they carry the low-confidence line; that matches days-old TLEs with 20–30 km in-track sigmas.
**Next:** M4.2.

---

### 2026-12-15 · Phase 4 · Monte Carlo fix (prompt M-009)

**Task:** Adaptive Monte Carlo in the encounter plane; run it whenever Pc ≥ 1e-6; log hits and the 95% CI; Foster vs MC on every event.
**What was done:**
- `risk/pc.pc_monte_carlo` now samples the 2D relative position in the encounter plane: eigen-decomposed covariance, the same clip as Foster, batches of 1,000,000.
  - N = clamp(100/Pc, 100,000, 20,000,000), about 100 expected hits.
  - A hit is a sample within HBR of the miss vector.
  - Returns `MonteCarlo(pc, hits, samples, ci95)`, with a Clopper-Pearson 95% interval.
- `assess` runs it when Pc ≥ `MONTE_CARLO_MIN_PC` (now 1e-6), with a per-event seed (CRC32 of the id), and logs the line below. The contract is unchanged (`pc_mc` only).
**Outputs, all 7 real events with Pc ≥ 1e-6 (Cartosat-3), Foster inside the MC 95% CI on every one:**

| Event | Foster | MC | Hits / samples | 95% CI | MC/Foster |
| --- | --- | --- | --- | --- | --- |
| CZ-4C DEB | 1.387e-5 | 1.304e-5 | 94 / 7,209,293 | 1.05–1.60e-5 | 0.940 |
| OBJECT A 100651 | 8.472e-6 | 9.234e-6 | 109 / 11,804,135 | 7.58e-6–1.11e-5 | 1.090 |
| MARS-1 | 7.232e-6 | 7.811e-6 | 108 / 13,827,244 | 6.41–9.43e-6 | 1.080 |
| FOSSASAT2E19 | 6.786e-6 | 7.396e-6 | 109 / 14,737,174 | 6.07–8.92e-6 | 1.090 |
| LEGION 4 | 4.950e-6 | 5.250e-6 | 105 / 20,000,000 | 4.29–6.36e-6 | 1.061 |
| BABY BIRD | 1.493e-6 | 1.400e-6 | 28 / 20,000,000 | 0.93–2.02e-6 | 0.938 |
| SPRITE 100954 | 1.014e-6 | 9.000e-7 | 18 / 20,000,000 | 0.53–1.42e-6 | 0.887 |

**Files changed:** `backend/orbitshield/risk/pc.py`, `risk/assess.py`, `config.py`, `backend/tests/test_pc.py`
**Tests / results:**
- MC agrees with Foster within 5 binomial standard errors on all 12 CARA cases (was 10), at the adaptive N, and its CI contains it.
- New tests: N clamping; batch-size invariance; a zero-hit CI.
**Decisions:**
- A per-event seed instead of seed 0 for all. With one seed, 2 of 7 events fell just outside the CI (ratios 1.22 and 0.79). A brute-force grid integral matched Foster to 6 digits and other seeds bracketed it, so it was sampling noise shared across events.
- New config: `MONTE_CARLO_MAX_SAMPLES` 20,000,000, `MONTE_CARLO_TARGET_HITS` 100, `MONTE_CARLO_BATCH` 1,000,000. `MONTE_CARLO_SAMPLES` (100,000) is now the minimum, and `MONTE_CARLO_MIN_PC` changed from 1e-5 to 1e-6.
  - Section 5.2's "Monte Carlo samples 100,000" needs a `[shared]` Section 14 row (planned with M6.1).
**Placeholders / assumptions:** none.
**Issues:** the slowest event (20M samples) takes ~0.7 s; the 7 together add ~4 s to the assessment.
**Next:** M4.1.

---

### 2026-12-14 · Phase 3 · M3.4 NASA CARA validation (prompt M-008)

**Task:** Port NASA CARA's 2D Pc (Foster) unit-test cases into pytest and match them within CARA's tolerance.
**What was done:**
- Source: github.com/nasa/CARA_Analysis_Tools (commit 4d1d54e, 2026-12-07), `DistributedMatlab/ProbabilityOfCollision/UnitTests/Pc2D_Foster_UnitTest.m`.
- Ported 12 cases into `backend/tests/fixtures/cara_pc2d_foster.json` (source and NASA Open Source Agreement noted in the file and the test):
  - `testCircularHBR`: Omitron Test Case 01, km, HBR 20 m, expected 2.70601573490125e-05.
  - `testAlfano`: Alfano 2009 cases 1–11. Inputs are the at-TCA ECI states and the position block of the 6×6 covariances from `DataFiles/AlfanoInputData/Alfano_2009_Test_Cases/Case<N> data at TCA.xls`, read with CARA's own row layout (`get_alfano_test_case.m`). Units are m. HBRs and expected values are from the unit test.
- Tolerance: CARA's `RelTol` 0.001 for every case.
- Not ported:
  - `testSquareHBR` and `testEqAreaSquareHBR`: square hard bodies, which we don't support.
  - `testNonPositiveDefinite`: needs CARA's CDM reader and an RTN→J2000 covariance conversion.
  - `testInvlidHBRType`: a MATLAB error-type check.
- Our Foster uses CARA's encounter frame and CARA's eigenvalue clip (1e-4·HBR)².
**Outputs:** 12 of 12 match. **Worst relative error: 1.11e-4 (Alfano case 05, LEO, linear)**, against a tolerance of 1e-3; the next worst are cases 09/10 (5.3e-5) and 04 (2.7e-5). Monte Carlo (100,000 samples) agrees with Foster within 5 binomial standard errors on the 10 cases with Pc > 1e-3.
**Files changed:** `backend/tests/fixtures/cara_pc2d_foster.json` (new), `backend/tests/test_pc.py` (new)
**Tests / results:** all pass (totals in the M3.3 entry).
**Decisions:** none.
**Placeholders / assumptions:** none.
**Issues:** none.
**Next:** M4.1.

---

### 2026-12-14 · Phase 3 · M3.3 Collision probability (prompt M-008)

**Task:** Encounter plane, Foster 2D Pc, Monte Carlo cross-check, risk score and level; `engine.assess`, `run_pipeline` and `/api/conjunctions` assessed.
**What was done:**
- `risk/pc.py`:
  - `encounter_plane`: y along the relative velocity, z along r×v, x = y×z (CARA's frame, so the miss lies on x). Projects r2−r1 and the summed 3×3 position covariances.
  - `foster_pc`: in the covariance's principal axes, the narrow axis is an exact normal probability (log-space, no tail cancellation), leaving a 1D `quad` over x = HBR·sin θ (relative tolerance 1e-10). Eigenvalues are clipped at (1e-4·HBR)² as CARA does.
  - `ellipse` gives sigma_major, sigma_minor and the major-axis angle from x toward z, in [-90, 90).
  - `pc_monte_carlo`: 3D samples of the relative position from the summed covariance; a hit is a sample whose straight-line pass (distance ⟂ relative velocity) is within HBR; fixed seed.
- `risk/assess.py`:
  - `assess` runs SGP4 for both TLEs at TCA. Each object's RIC sigmas come from its TLE age at TCA, rotated to TEME and summed. Then Foster Pc, with Monte Carlo only when Pc ≥ `MONTE_CARLO_MIN_PC` (1e-5, new config default).
  - `risk_score` and `risk_level` follow Section 5.2 (the contract examples give 74 and 42, as listed). `confidence` and `briefing` stay null (M4.1).
  - `assess_all` adds a sentence on the Pc method and calibration status to `notes`.
- `engine.assess` is real. `run_pipeline` = load → screen → assess. The API's `run_screen` assesses too (`pc_method: "foster2d"`).
**Outputs:** see "Real run" below. A live server start gave the first 200 for Cartosat-3 (17 assessed conjunctions, valid `ConjunctionList`) after its ~65 s screen; `?asset_id=25544` started its own screen (503 meanwhile).
**Files changed:** `backend/orbitshield/risk/pc.py`, `risk/assess.py` (new), `engine.py`, `api/main.py`, `config.py`, `screening/screen.py` (notes), `backend/tests/test_pc.py`, `test_screening.py`, `test_api.py`
**Tests / results:** `pytest backend/tests`: **144 passed** (92 before).
- +35 Pc tests: 12 CARA cases plus a count check, 10 Monte Carlo cross-checks, and 12 contract-example/plane/ellipse/limit/score/level tests.
- +8 uncertainty, +4 window-edge, +1 assessed planted conjunction, +4 time-format and +1 Alpha-5 tests.
- −1: the `assess` stub case.
**Decisions:**
- The encounter frame follows CARA (miss on x, `miss_z_km` = 0), so the code validated against CARA is the code that runs in production.
- Monte Carlo is applied only for Pc ≥ 1e-5, as asked.
**Placeholders / assumptions:**
- The same hard-body radius (20 m) for every pair.
- Straight-line relative motion at TCA (fine for these 1–15 km/s encounters; the slow 1.25 km/s pairs are the least linear).
- RIC axes are treated as uncorrelated.
**Issues:**
- At 1.4e-5, the Monte Carlo estimate is 1 hit in 100,000, consistent with Foster but only to ±100% (Poisson). The threshold rule makes this the usual case for real events.
- Many real events sit in the "dilution region": the uncertainty is so large that Pc *drops* as it grows. M4.1's confidence must reflect this.
**Real run (Cartosat-3 44804, 7 days from 2026-12-14 18:02:06Z, 32,655 objects, 12,833 candidates, 64.6 s in total, assessment < 2 s):** 17 conjunctions, by Pc:

| Secondary | NORAD | Type | TCA (UTC) | Miss km | Pc | pc_mc | Level | Score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CZ-4C DEB | 37567 | DEBRIS | 12-18 03:50 | 1.343 | 1.39e-5 | 1.0e-5 | MEDIUM | 52 |
| OBJECT A | 100651 | PAYLOAD | 12-20 07:04 | 2.339 | 8.47e-6 | null | MEDIUM | 40 |
| MARS-1 | 68830 | PAYLOAD | 12-20 04:57 | 1.908 | 7.23e-6 | null | MEDIUM | 40 |
| FOSSASAT2E19 (TAT-E) | 62676 | PAYLOAD | 12-19 03:37 | 0.931 | 6.79e-6 | null | MEDIUM | 44 |
| LEGION 4 | 60453 | PAYLOAD | 12-18 20:01 | 3.123 | 4.95e-6 | null | MEDIUM | 44 |
| BABY BIRD | 100893 | PAYLOAD | 12-18 17:21 | 1.553 | 1.49e-6 | null | MEDIUM | 38 |
| SPRITE | 100954 | PAYLOAD | 12-20 00:57 | 4.987 | 1.01e-6 | null | MEDIUM | 31 |
| COSMOS 2251 DEB | 40799 | DEBRIS | 12-21 08:57 | 1.897 | 6.30e-7 | null | LOW | 23 |
| CELTEE 1 | 41850 | PAYLOAD | 12-18 19:19 | 4.892 | 2.90e-11 | null | LOW | 13 |
| CELTEE 1 | 41850 | PAYLOAD | 12-18 17:44 | 4.248 | 2.81e-11 | null | LOW | 13 |
| SATELIOT_8 | 100952 | PAYLOAD | 12-16 19:30 | 3.861 | 8.76e-12 | null | LOW | 21 |
| SPRITE | 100954 | PAYLOAD | 12-20 00:10 | 4.611 | 6.08e-15 | null | LOW | 7 |
| GYEONGGISAT-2A | 100950 | PAYLOAD | 12-16 19:30 | 2.289 | 5.03e-20 | null | LOW | 21 |
| OBJECT A | 59917 | PAYLOAD | 12-18 12:37 | 4.654 | 5.20e-26 | null | LOW | 14 |
| GEN1A-2 | 69005 | PAYLOAD | 12-15 17:37 | 4.645 | 3.89e-39 | null | LOW | 26 |
| SBSS (USA 216) | 37168 | PAYLOAD | 12-16 09:28 | 4.340 | 4.94e-84 | null | LOW | 23 |
| ORBASTRO-JEN1 | 69006 | PAYLOAD | 12-15 03:23 | 4.075 | 8.14e-140 | null | LOW | 28 |

- **Highest Pc:** CZ-4C DEB (37567), 1.39e-5 at a 1.343 km miss: a 13.9 km/s crossing whose small uncertainty ellipse (6.5 × 0.44 km) is oriented toward the hard body.
- **Deceptive-miss candidates:**
  - The *smallest* miss, FOSSASAT2E19 at 0.931 km, has only half the top Pc (6.8e-6). It is a slow 2.1 km/s pass, and its 26 km ellipse dilutes the probability.
  - A *larger* miss can carry a far higher Pc: LEGION 4 at 3.123 km has Pc 4.95e-6, while GYEONGGISAT-2A at 2.289 km has 5.0e-20. The latter's thin 6.5 × 0.27 km ellipse points away from the hard body.
  - The best demo pair is GYEONGGISAT-2A vs LEGION 4 (miss up, Pc up 10^14×), or FOSSASAT vs CZ-4C for "closest is not most dangerous".
- No event reaches the 1e-4 manoeuvre trigger this week. HIGH/CRITICAL demos will come from scenarios (A4.2).
- **Foster vs Monte Carlo on real events:** only CZ-4C DEB qualifies (Pc ≥ 1e-5): Foster 1.39e-5 vs MC 1.0e-5 (1 hit of 100,000, 1.39 expected): consistent. On the 10 CARA cases with Pc > 1e-3 they agree within 5 standard errors.
**Next:** M3.4.

---

### 2026-12-14 · Phase 3 · M3.2 Calibration from TLE history (prompt M-008)

**Task:** Fit the M3.1 model from Space-Track TLE history: ~300 objects per regime, 30 days.
**What was done:** `uncertainty/calibrate.py` (`python -m orbitshield.uncertainty.calibrate`).
- **Space-Track policy** (documentation page, read 2026-12-14):
  - `gp_history` is "1 / lifetime": "Once you download an object's history, you need to store it on your own servers; do not download it again".
  - "For queries of many objects or large date ranges", it recommends the yearly zip files.
  - Overall limits: < 30 requests/min and < 300/hour.
- **What we did:** one `gp_history` query per regime (2 in total; each is login, query, logout = 6 requests), with comma-separated integer NORAD IDs and `EPOCH/2026-11-14--2026-12-15`.
  - The results are cached in `data/cache/spacetrack/gp_history_{low,high}.json` with their ID lists. The script never queries again while those files exist; refits reuse them.
  - **Deviation to note:** 300 objects per query is arguably "many objects", for which Space-Track prefers the zip files. We judged 2 one-off 30-day queries acceptable and will not repeat them. Use the zip files if more history is ever needed.
- **Sample:**
  - From the current catalog: LEO objects (apogee < 2000 km, perigee ≥ 300 km) with a TLE under 3 days old, Starlink excluded (its frequent autonomous manoeuvres would dominate the < 600 km errors).
  - Regimes: "low" perigee < 600 km, "high" ≥ 600 km. 300 objects each, random with seed 42.
- **Method:**
  - **Deviation:** every TLE pair of an object 0–10 days apart, not only consecutive pairs. Consecutive pairs are ~0.3 d apart for most objects and would leave the 2–10 d bins nearly empty.
  - The older TLE is propagated to the newer one's epoch. The position and velocity error are taken in the newer TLE's RIC frame.
  - 0.5-day bins. Per bin and axis, |e − median| > 5 × 1.4826 × MAD is dropped (manoeuvres, cross-tags; 6–16% of pairs per bin), then the RMS is taken.
  - Fit: a, b, c ≥ 0 by NNLS on relative residuals, weighted by √pairs / RMS. A first fit on absolute residuals missed the < 2 d bins by up to 3×; this one follows every bin closely.
- Outputs: `backend/orbitshield/uncertainty/calibration.json` (parameters, counts, per-bin RMS) and `notebooks/mani/calibration_rms_vs_age.png`.
**Outputs (samples and fitted 1-sigma):**

| Regime | Objects | TLEs | Pairs | Axis | 1 d | 3 d | 7 d |
| --- | --- | --- | --- | --- | --- | --- | --- |
| low (perigee < 600 km) | 300 | 30,829 | 767,393 | radial | 0.072 km | 0.225 km | 0.630 km |
| | | | | in-track | 0.798 km | 6.336 km | 34.02 km |
| | | | | cross-track | 0.041 km | 0.120 km | 0.309 km |
| high (≥ 600 km, LEO) | 300 | 26,967 | 547,626 | radial | 0.054 km | 0.155 km | 0.362 km |
| | | | | in-track | 0.163 km | 0.610 km | 2.543 km |
| | | | | cross-track | 0.056 km | 0.166 km | 0.392 km |

**Files changed:** `backend/orbitshield/uncertainty/calibrate.py`, `uncertainty/calibration.json` (new), `notebooks/mani/calibration_rms_vs_age.png` (new), `backend/tests/test_uncertainty.py`, `requirements.txt` (Mani section: `matplotlib`)
**Tests / results:**
- Synthetic errors with a known quadratic growth are recovered within 8% at 1, 3 and 7 d.
- The history download happens once, then comes from the cache (fake fetch, URL checked).
- Identical TLEs give no pairs.
**Decisions:** all pairs up to 10 days instead of consecutive pairs; Starlink excluded; a relative-residual fit (all three noted above).
**Placeholders / assumptions:**
- **Limitation: the newer TLE is a proxy for truth, not truth.** Its own error is included, which mainly raises the intercept.
- The outlier cut makes the sigmas describe well-behaved objects; manoeuvring objects are under-represented.
- Calibrated on the current (high) solar activity.
- Objects above 2000 km use the "high" parameters, which were not calibrated for them.
**Issues:** the in-track error below 600 km grows fast (34 km at 7 days), so old debris TLEs there give very diluted Pc.
**Next:** M3.3.

---

### 2026-12-14 · Phase 3 · M3.1 Uncertainty model (prompt M-008)

**Task:** Per-object RIC position uncertainty growing with TLE age, per orbit regime, with velocity uncertainty.
**What was done:** `uncertainty/model.py`.
- σ_axis(age) = a + b·age + c·age² for radial, in-track and cross-track (km) and for the three velocity axes (km/s, fitted the same way in M3.2).
- Negative ages count as 0. Two regimes are split at perigee 600 km.
- `position_covariance(r, v, age, perigee)` = Mᵀ·diag(σ²)·M, with M's rows the R, I, C unit vectors, in the frame of r, v (TEME).
- Parameters load from `calibration.json`; if it is missing, the `# PLACEHOLDER` values in the module are used (test-covered).
**Outputs:** none beyond the module (numbers in M3.2).
**Files changed:** `backend/orbitshield/uncertainty/model.py` (new)
**Tests / results:**
- Sigmas grow with age, with in-track the largest.
- Negative age equals age 0.
- The regime split works.
- The calibration file loads with counts; a missing file falls back to the placeholders.
- The RIC→inertial rotation is checked against a hand-built case.
**Decisions:** velocity uncertainty is calibrated like position (consistent and cheap). Pc uses only the position covariance.
**Placeholders / assumptions:**
- The placeholder parameters are used only without `calibration.json`.
- RIC axes are uncorrelated.
**Issues:** none.
**Next:** M3.2.

---

### 2026-12-14 · Phase 3 · M-007 fixes: default asset, 3-decimal times, window edges, Alpha-5 (prompt M-008)

**Task:** Part 0 of M-008.
**What was done:**
- **Default asset Cartosat-3 (44804):**
  - `config.ASSET_NORAD_ID` default, the `.env.example` line and the local `.env` line (only that line).
  - The start-up screen uses it; the ISS is still available via `?asset_id=25544`.
  - Tests now pin the ISS through an autouse fixture (`tests/conftest.py`), so they no longer depend on the local `.env`; the live API tests pass `asset_id=25544`.
- **Times:**
  - `models.UtcTime` serialises every contract time to JSON as `YYYY-MM-DDTHH:MM:SS.mmmZ` (UTC, sub-ms truncated). Inputs with 0, 3 or more decimals and any offset are accepted.
  - The contract example files are unchanged (0 decimals, valid input); the tests compare against them after normalising to `.000Z`.
- **Window edges:**
  - The screening grid now starts one coarse step before the window and ends one step after it, rounded up to whole steps. TCAs outside [start, start + days] are dropped, and `hours_to_tca` stays relative to the window start.
  - Honest scope: with the default 7 days at 60 s, the old grid already covered both edges. The fix matters when the window isn't a whole number of steps: a 3,620 s window missed a TCA 10 s before its end (the new test fails on the old code and passes now).
- **Alpha-5:**
  - 1,640 catalog objects have NORAD > 99999. Their TLEs use Alpha-5, e.g. `1 A0893U 26227L ...` for 100893.
  - python-sgp4 2.27 parses them: `satnum` 100893, `satnum_str` "A0893", and they propagate normally.
  - Our `parse_norad_id` already handled them. A new test uses the real BABY BIRD TLE through parse, SGP4 and JSON (`"norad_id":100893`).
- **[shared] PROJECT_CONTEXT.md v1.3:** Section 5.2 asset row (Cartosat-3 44804, ISS for testing), Section 8.1 times (3 decimals), and two Section 14 rows dated 2026-12-14. Both are listed for teammate's B0.2 sign-off.
**Outputs:** n/a.
**Files changed:**
- `backend/orbitshield/config.py`, `models.py`, `screening/screen.py`
- `backend/tests/conftest.py` (new), `test_api.py`, `test_contracts.py`, `test_data.py`, `test_screening.py`
- `.env.example`, `PROJECT_CONTEXT.md`
**Tests / results:** all pass (totals in the M3.3 entry).
**Decisions:** default asset Cartosat-3; 3-decimal times (PROJECT_CONTEXT.md Section 14).
**Placeholders / assumptions:** none.
**Issues:** satellite.js was not tested with Alpha-5 TLEs (teammate's side; see Notes for teammate).
**Next:** M3.1.

---

### 2026-12-14 · Phase 2 · M2.4 Live /api/conjunctions (prompt M-007)

**Task:** Serve real conjunctions in the Section 8.3.2 shape, cached, computed in the background because a screen takes more than 10 s.
**What was done:**
- `api/main.py`: `/api/conjunctions` is live (`source: "live"`).
- `_Screens`: one background worker. Results are cached by (asset_id, days, report_km, catalog version) and stored as soon as they finish. While a newer screen runs, the previous result for the same parameters is served.
- A screen still running with no earlier result returns 503 `SCREENING_IN_PROGRESS` (+ `Retry-After: 10`). Unknown asset → 404 `ASSET_NOT_FOUND`; failed screen → 500 `SCREENING_FAILED`, retried on the next request; no catalog → 503 `CATALOG_UNAVAILABLE`.
- Server startup (FastAPI lifespan) starts the default asset's screen in a background thread.
- The catalog cache got a version counter (`get_catalog`) that keys the conjunction cache.
- Degradation parameters are echoed and don't change results (M5.1); `?mock=true` is kept; the maneuver endpoint is still mock.
**Outputs:**
- Real server: up after 5.4 s; `/api/conjunctions` returned 503 until 45.5 s after launch, then 200 with 3 ISS conjunctions.
- Cached calls 0.22 s; `asset_id=99999` → 404.
**Files changed:** `backend/orbitshield/api/main.py`, `backend/tests/test_api.py`
**Tests / results:** `pytest backend/tests`: 92 passed (77 before; +11 screening tests, +6 conjunctions-API tests, −2 engine stub cases that are now real).
- The API tests use a blocking fake screen and a fake clock: 503 then 200, computed once; degradation echo; cache key per parameter and catalog version (the old result served during a re-screen); 404; 500 then retry; mock.
- The engine stub cases for `screen_asset`/`run_pipeline` were removed, now that they are real.
**Decisions:** all screens run in the background, as a measured ISS screen takes ~40 s (over the 10 s threshold).
**Placeholders / assumptions:** degradation is not applied yet (M5.1).
**Issues:** none.
**Real-run summary (window 2026-12-14 17:33Z + 7 d, Space-Track catalog of 32,655 objects):**
- **ISS 25544:** 8,564 candidates after the prefilter, 3 conjunctions, total 39.7 s.
  - SL-3 R/B (12465, ROCKET_BODY): TCA 2026-12-15 15:30:52.456Z, miss 1.168 km, 14.01 km/s.
  - DELTA 2 DEB (DPAF) (29110, DEBRIS): TCA 2026-12-18 12:27:11.829Z, miss 2.252 km, 14.67 km/s.
  - FLOCK 4BE 13 (60512, PAYLOAD): TCA 2026-12-17 09:03:31.893Z, miss 4.381 km, 7.20 km/s.
- **Cartosat-3** (catalog name "CARTOSAT 3", NORAD 44804): 12,833 candidates, 17 conjunctions, total 60.9 s. The 5 closest:
  - FOSSASAT2E19 (TAT-E) (62676, PAYLOAD): 2026-12-19 03:37:26.712Z, 0.931 km, 2.14 km/s.
  - CZ-4C DEB (37567, DEBRIS): 2026-12-18 03:50:26.732Z, 1.343 km, 13.91 km/s.
  - BABY BIRD (100893, PAYLOAD): 2026-12-18 17:21:02.549Z, 1.553 km, 1.25 km/s.
  - COSMOS 2251 DEB (40799, DEBRIS): 2026-12-21 08:57:45.954Z, 1.897 km, 3.11 km/s.
  - MARS-1 (68830, PAYLOAD): 2026-12-20 04:57:36.431Z, 1.908 km, 11.72 km/s.
  - The default asset is unchanged (25544); Mani decides.
**Next:** M3.1.

---

### 2026-12-14 · Phase 2 · M2.3 Planted-conjunction tests (prompt M-007)

**Task:** Prove the finder on synthetic trajectories and on a planted SGP4 object, without network.
**What was done:** `backend/tests/test_screening.py`.
- **Core:** an equatorial and a polar circular orbit (R = 7000 km) cross at a known time T0 with a known miss distance d.
  - The exact-state and Hermite paths both find TCA within 0.1 s and the miss within 1 m, with relative speed √2·R·ω.
  - Same-plane objects half an orbit apart give no event, and a 100 km pass gives none.
  - Two node crossings in the window give two events.
  - 5.01 km is not reported and 4.99 km is.
  - A NaN trajectory doesn't crash.
- **End to end:** a 98°-inclined secondary is built with `Satrec.sgp4init`.
  - Newton iteration on RAAN, mean anomaly and mean motion, through a TLE round trip, plants it 1 km radially from the ISS fixture TLE about 7 h after its epoch.
  - Truth comes from a brute-force 0.1 s scan over ±60 s, then a 1 ms scan around the best sample.
  - `engine.screen_asset` over a 1 h window finds it with TCA within 1 s and miss within 10 m of the truth. The contract fields are checked (id format, nulls, `UNASSESSED`, object type, `hours_to_tca`), and the `ConjunctionList` envelope validates and echoes degradation.
**Outputs:** n/a (tests).
**Files changed:** `backend/tests/test_screening.py` (new)
**Tests / results:** all pass (suite totals in the M2.4 entry).
**Decisions:** none.
**Placeholders / assumptions:** the planted object uses mock ID 90010, as in the contract examples.
**Issues:** none.
**Next:** M2.4.

---

### 2026-12-14 · Phase 2 · M2.2 Closest-approach finder (prompt M-007)

**Task:** Asset-centric screening over 7 days at 60 s: range-rate brackets, gate, Brent refinement on direct SGP4, contract Conjunctions; `engine.screen_asset` and `run_pipeline`.
**What was done:**
- `screening/core.py`: `screen_trajectories(times, asset_pos_vel, cand_pos_vel, ids, report_km, state_fn=None)` is a pure function on TEME arrays.
  - A range-rate sign change from − to + brackets a minimum.
  - Gate: coarse range ≤ report_km + relative speed × step / 2.
  - Each bracket is refined by bounded Brent minimisation of |r_rel|² (`xatol` 0.1 ms) on `state_fn`, or by default on a cubic Hermite interpolation of the samples.
  - NaN samples never bracket.
- `screening/screen.py`:
  - prefilter → SGP4 of the asset → candidates in chunks of 250 (TEME only, via the new `sgp4_batch.teme_states`) → `screen_trajectories` with an exact SGP4 `state_fn` for the two objects.
  - Builds Conjunctions per Section 8.3.2: id `<primary>-<secondary>-<TCA YYYYMMDDTHHMMSSZ>`; TCA rounded to 1 ms; `hours_to_tca` from the window start; `pc`/`pc_mc`/`risk_score`/`confidence`/`encounter_plane`/`briefing` null; `pc_method` "pending"; `UNASSESSED`. Sorted by TCA.
  - `conjunction_list` wraps the result in the envelope.
- `engine.screen_asset` (unknown asset → ValueError). `engine.run_pipeline`: load → screen, with the degradation parameters echoed.
- `sgp4_batch`: `satrecs`, `julian` and `teme_states` made public, for screening.
**Outputs:** real ISS 7-day screen: 3 conjunctions ≤ 5 km, 39.7 s in total (target < 2 min).
- Time: prefilter 0.4 s · SGP4 propagation 29.4 s · bracket search 9.1 s · Brent refinement 0.8 s.
**Files changed:** `backend/orbitshield/screening/core.py`, `screening/screen.py` (new), `propagation/sgp4_batch.py`, `engine.py`
**Tests / results:** see M2.3 (screening tests) and M2.4 (suite totals).
**Decisions:** none new.
**Placeholders / assumptions:**
- Minima within one step of the window edges are not reported (no full bracket).
- `tca_utc` carries milliseconds (ISO 8601); the id uses whole seconds.
**Issues:** none.
**Next:** M2.3.

---

### 2026-12-14 · Phase 2 · M2.1 Altitude-band prefilter (prompt M-007)

**Task:** Keep only candidates whose perigee–apogee band overlaps the asset's band widened by a margin.
**What was done:**
- `screening/prefilter.py`: `altitude_band` gives the mean perigee and apogee altitude from SGP4's initialisation of the TLE (mean motion + eccentricity; `altp`/`alta` × WGS-72 radius).
- `prefilter(objects, asset, margin_km)` keeps overlapping bands. It skips the asset itself, TLEs that SGP4 rejects (error set or non-finite values) and perigees below the surface.
- New config: `PREFILTER_MARGIN_KM = 50`, `SCREEN_CHUNK_OBJECTS = 250`.
**Outputs:** ISS 25544 keeps 8,564 of 32,655 objects (0.4 s). Cartosat-3 keeps 12,833.
**Files changed:** `backend/orbitshield/screening/prefilter.py` (new), `backend/orbitshield/config.py`
**Tests / results:** ISS band 400–440 km; GEO and COSMOS 2251 (~780 km) dropped; the Molniya object kept only if its perigee is in range; a huge margin keeps everything except the asset; junk TLEs are skipped. (Suite totals in the M2.4 entry.)
**Decisions:** none new.
**Placeholders / assumptions:** the bands use mean elements, so short-period variations of a few km are covered by the 50 km margin.
**Issues:** none.
**Next:** M2.2.

---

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
