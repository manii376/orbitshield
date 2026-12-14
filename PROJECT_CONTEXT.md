# OrbitShield: Project Context

**AICUXORA 2027 · Space Technology track · Problem Statement 1**
**Team:** Mani and teammate · **File version:** 1.3 · **Last updated:** 2026-12-14

> This is the single source of truth for the project. Upload it, together with `progress/MANI_LOG.md` and `progress/TEAM_LOG.md`, at the start of every new Claude (chat) conversation. Claude Code reads `CLAUDE.md`, which points here.
>
> If this file and a log disagree about **status**, the newest log entry wins. If they disagree about **ownership or contracts**, this file wins until both Mani and teammate change it.

## Contents

0. Instructions for the planning assistant (Claude chat)
1. Team and tools
2. The hackathon problem
3. How we got here
4. What we are building
5. Architecture and technical design
6. Tech stack
7. Repository structure and ownership
8. Interface contracts (v2)
9. Git workflow
10. Build plan: phases, tasks, gates
11. Communication and progress logs
12. How we use Claude (chat) and Claude Code
13. Definition of done
14. Decisions log
15. Glossary
16. Judge Q&A preparation
17. Open questions
18. Resources

---

## 0. Instructions for the planning assistant (Claude chat) (read first)

You are the planning and prompting assistant for a two-person hackathon team: **Mani** and **teammate**. They build with Claude Code, and you help them think, plan, and write precise prompts for Claude Code.

1. Call them Mani and teammate. If you don't know who is talking, ask "Are you Mani or teammate?" before planning anything.
2. Before suggesting work, read Section 10 (build plan) and the latest entries in both logs to know what is done, what is in progress and what is blocked.
3. Never plan work that edits the other person's files (Section 7). If a task needs something from the other person, write a short request they can paste into their log under "Requests for Mani" or "Requests for teammate".
4. Never change an interface contract (Section 8) on your own. If one must change, write a "Contract change proposal" for both of them to approve.
5. When asked for help building something, produce a Claude Code prompt using the template in Section 12.3: one task per prompt, small enough to finish in about 2 hours, with the task ID from Section 10.
6. Use the team defaults in Section 5.2 and the conventions in Section 8.1 unless Mani or teammate says otherwise.
7. Be honest about uncertainty. Say when something needs checking instead of inventing numbers, NORAD IDs, dataset names or library functions.
8. End every work plan by reminding the person to update their log (Section 11).

---

## 1. Team and tools

| Name | Role | Owns | Primary judge topics |
| --- | --- | --- | --- |
| **Mani** | Engine and AI lead | Backend engine: data, propagation, screening, uncertainty, collision probability, risk ranking, maneuver planning, briefings, API | How the maths works, validation numbers, why the burn is optimal |
| **teammate** | Product and demo lead | Frontend 3D dashboard, demo scenarios, historical data, benchmarks, deployment, pitch deck, demo script | What the operator sees, the Iridium-Cosmos replay, impact, scaling, limitations |

Both of them test, rehearse, and must be able to answer any judge question.

**Tools**

- **Claude (chat):** thinking, planning, explaining, writing Claude Code prompts. Mani and teammate each use their own Claude chat; at the start of a new chat, upload this file and both logs.
- **Claude Code:** writes, runs and tests code inside the repo. Reads `CLAUDE.md` automatically.
- **GitHub:** one shared repository; `main` is protected and every change arrives by pull request.
- **Daily sync:** a 10-minute call or chat each morning (Section 11).

---

## 2. The hackathon problem

**Event:** AICUXORA 2027 (aicuxora.incuxai.com), Space Technology track.
**Problem Statement 1:** Intelligent Space Debris Collision Prediction and Autonomous Avoidance System.

**What it asks for (summarised in our words)**

- Monitor active satellites, dead spacecraft and orbital debris to find possible collisions.
- Process orbital parameters and predict future trajectories.
- Calculate collision probability while accounting for uncertainty in orbital measurements.
- Identify high-risk close approaches (conjunctions).
- Recommend avoidance manoeuvres that use as little fuel as possible and disrupt the satellite's mission as little as possible.

**Expected solution:** a simulated orbital-traffic monitoring platform with 2D/3D visualisation, collision alerts and optimised avoidance recommendations.

**Core technical challenges listed in the brief**

- C1: Process Two-Line Element (TLE) data and propagate orbits with suitable numerical methods.
- C2: Estimate closest approach and collision probability, including uncertainty in position and velocity.
- C3: Build adaptive risk ranking and identify the most time-critical events.
- C4: Optimise avoidance manoeuvres under fuel, orbit-safety and mission constraints.
- C5: Test robustness against stale, incomplete and noisy orbital observations.

**Feasibility and validation (from the brief):** use public orbital-element data and SGP4 or another validated propagator; validate predictions against known or simulated conjunction scenarios; no physical satellite is required.

### 2.1 Requirement traceability

| ID | Requirement | Our module | Owner | Evidence for judges |
| --- | --- | --- | --- | --- |
| R1 | Process TLEs and propagate with a validated method (C1) | data + propagation (SGP4) | Mani | SGP4 test vectors pass; live globe |
| R2 | Closest approach + Pc with uncertainty (C2) | screening + uncertainty + risk (Foster 2D, Monte Carlo) | Mani | NASA CARA test cases match; encounter-plane view |
| R3 | Adaptive risk ranking, time-critical first (C3) | risk score and levels | Mani (logic), teammate (alert panel) | Ranked alert panel |
| R4 | Fuel-optimal avoidance under constraints (C4) | maneuver planner + re-screening | Mani (logic), teammate (planner panel) | Δv, fuel-vs-risk chart, zero new conjunctions |
| R5 | Robust to stale, incomplete, noisy data (C5) | covariance from TLE age, degradation tests | Mani (logic), teammate (robustness lab UI) | Confidence drops as data degrades, no crash |
| R6 | Monitoring platform with 2D/3D visualisation and alerts | frontend dashboard | teammate | Live demo |
| R7 | Validate against known or simulated conjunctions | CARA tests, planted events, Iridium-Cosmos replay | Mani and teammate | Validation slide and replay |

---

## 3. How we got here

**2026-12-14, planning session (Mani with Claude)**

1. Reviewed all 10 Space Technology problem statements and their detail pages.
2. Chose **Problem 1** because:
    - the brief asks for a simulated platform, so no special data or hardware is needed;
    - real orbit data (TLEs) is free and SGP4 is a standard, installable library;
    - it gives a strong visual demo (3D globe, live alerts, animated burn);
    - it has real technical depth (uncertainty, probability, optimisation) and a clear validation path (NASA CARA test cases, the 2009 Iridium-Cosmos collision).
3. Alternatives considered: Problem 4 (disaster intelligence) had the highest real-world impact but depends on heavy satellite-imagery pipelines; Problem 2 (fault diagnosis digital twin) is a strong AI fit but less visual.
4. Main risk noted: this is a popular topic. We stand out through uncertainty handling, validation and fuel-optimal planning, not just a pretty globe.
5. Learned the terminology (Section 15), designed OrbitShield, chose the tools, wrote a build plan, then wrote this file.

An earlier build plan doc exists in Mani's Claude workspace (https://claude.ai/artifact/K8mEvY2UDXFa5ZoTKRqW3n, private unless Mani shares it). **This file supersedes it** wherever they differ.

---

## 4. What we are building

### 4.1 One-line pitch

**OrbitShield** is a mission-control web app that protects a chosen satellite: it predicts close approaches days ahead, calculates the real collision probability including uncertainty, ranks threats, and recommends the cheapest safe avoidance burn.

### 4.2 Demo story (5 minutes)

1. A 3D globe shows thousands of real tracked objects. Our protected satellite (an ISRO Earth-observation satellite) is highlighted.
2. An alert fires: a debris fragment will pass close in about 2 days. The panel shows time of closest approach (TCA), miss distance, collision probability (Pc) and confidence.
3. The encounter view explains why: the uncertainty ellipse overlaps the collision zone, so Pc is high. A second alert shows the opposite case: a tiny miss distance but low Pc, because old data makes the position very uncertain.
4. The planner proposes a small in-track burn, shows the fuel vs risk trade-off and proves the new orbit creates no new conflicts.
5. Validation: we replay the real 2009 Iridium 33 / Cosmos 2251 collision and show what our system would have flagged beforehand.

### 4.3 Screens

1. **3D globe:** all objects as points, protected satellite highlighted with its orbit, uncertainty ellipsoids at close approaches.
2. **Alert panel:** conjunctions ranked by risk with TCA, miss distance, Pc (also as "1 in N"), risk level, confidence and a plain-language briefing.
3. **Encounter view:** 2D encounter plane with the uncertainty ellipse, the collision circle (hard-body radius) and the miss point.
4. **Maneuver planner:** recommended burn (time, direction, Δv), before/after trajectory on the globe, fuel vs risk chart, "0 new conjunctions" check, return burn.
5. **Robustness lab:** settings that age, noise or drop the input data and re-run a scenario, so judges watch confidence fall sensibly.
6. **Scenario picker:** precomputed demo cases including the Iridium-Cosmos replay.

### 4.4 What makes it win

- Validation against NASA's own Pc test cases and a real historical collision.
- Visible uncertainty: "small miss ≠ high risk" shown, not just stated.
- A fuel vs risk trade-off chart instead of a single answer.
- Template-based operator briefings (AI-style explanations with no API dependency).
- Hard numbers on one slide: screening speed, formula vs Monte Carlo agreement, Δv saved versus a naive dodge.
- A rock-solid demo: precomputed scenarios, offline fallback and a backup video.

### 4.5 Scope

- **Must have:** TLE → propagation → screening → Pc with uncertainty → ranked alerts → recommended burn with re-check → 3D dashboard.
- **Should have:** Iridium-Cosmos replay, fuel vs risk chart, briefings, robustness lab, benchmark slide.
- **Nice to have:** ML risk model trained on ESA Kelvins data, live "pick any satellite" mode, all-vs-all catalog screening, optional local LLM (Ollama) briefings.
- **Out of scope:** controlling real satellites, multi-satellite fleet planning, low-thrust manoeuvres, paid LLM APIs.

---

## 5. Architecture and technical design

### 5.1 Pipeline

```
 Data ingestion ──> SGP4 propagation ──> Screening + TCA ──> Uncertainty + Pc
 (CelesTrak,        (whole candidate      (closest points      (covariance from TLE age,
  Space-Track)       set, 7 days)          with the asset)      Foster 2D, Monte Carlo)
                                                ^                        |
                                                | re-screen new orbit    v
 Dashboard <── FastAPI backend <────── Maneuver planner <────── Risk ranking
 (globe, alerts,  (JSON per Section 8)  (min Δv burn search)    (score, level,
  encounter view,                                                confidence, briefing)
  planner)
```

Every alert passes through uncertainty-aware Pc before reaching the operator. Every proposed burn goes back through screening so a dodge never creates a new conflict.

### 5.2 Team defaults

These live in `backend/orbitshield/config.py`. Change them only by agreement and record the change in Section 14.

| Parameter | Default | Notes |
| --- | --- | --- |
| Prediction window | 7 days | |
| Coarse time step | 60 s | for finding approach minima |
| Report threshold | miss distance ≤ 5 km | |
| Hard-body radius (combined) | 0.02 km (20 m) | team default; configurable per object later |
| Manoeuvre trigger | Pc ≥ 1e-4 | common operational threshold |
| Manoeuvre target | Pc_after ≤ 1e-6 | 100× safety margin below the trigger |
| Risk levels | HIGH: Pc ≥ 1e-4 · MEDIUM: 1e-6 ≤ Pc < 1e-4 · LOW: Pc < 1e-6 · CRITICAL: HIGH and TCA < 24 h · UNASSESSED: Pc not yet computed | team convention |
| Risk score (0–100) | 100 × (0.7 × clamp((log10(Pc) + 8) / 6) + 0.3 × clamp(1 − hours_to_tca / 168)) | null when Pc is null |
| Monte Carlo samples | 100,000 | |
| Δv search range | 0.005–1.0 m/s | impulsive burns |
| Burn-time search | from 48 h before TCA up to 1 orbit before TCA, every quarter orbit | |
| Max altitude change | 1 km | proxy for staying in the station-keeping box |
| Protected asset | Cartosat-3 (catalog name "CARTOSAT 3", NORAD 44804) | ISRO Earth-observation satellite; ISS (25544) for testing via `?asset_id=25544` |
| Data refresh | at most once every 2 hours, cached locally | be polite to CelesTrak |

### 5.3 Module design notes

**Data (Mani).** Download CelesTrak GP data in TLE format: the active-satellites group plus the debris groups for Cosmos 2251, Iridium 33 and Fengyun-1C (check exact group names on celestrak.org). Cache in `data/cache/` (gitignored). Tag each object as PAYLOAD, ROCKET_BODY, DEBRIS or UNKNOWN. Historical TLEs for the replay come from Space-Track (teammate's script, Section 10).

**Propagation (Mani).** Use `python-sgp4` with `SatrecArray` to propagate many objects at once. SGP4 outputs the TEME frame; convert to Earth-fixed (ECEF/ITRF) for the frontend, for example with Skyfield. Filter candidates first (screening step 1), then propagate only those, in time chunks, to keep memory small.

**Screening (Mani).** The main mode is asset-centric: the protected satellite against every candidate object.
1. Altitude-band prefilter: drop objects whose perigee–apogee range never overlaps the asset's (with a margin).
2. At 60 s steps, compute asset–object distance and range-rate; a sign change of range-rate from negative to positive brackets a closest approach.
3. Refine each bracket with Brent's method on fine propagation to get TCA, miss distance and relative velocity.
4. Keep events with miss distance ≤ 5 km.
An all-vs-all catalog mode using a k-d tree (`scipy.spatial.cKDTree`) is a nice-to-have.

**Uncertainty (Mani).** TLEs carry no covariance, so we model position uncertainty in the RIC frame (radial, in-track, cross-track) as a function of TLE age; in-track grows fastest. Calibrate it: for many objects, propagate an older TLE to a newer TLE's epoch, measure the difference, and fit growth versus age per orbit regime. Any placeholder values used before calibration must be clearly marked as placeholders in code and logs.

**Collision probability (Mani).** Combine both objects' covariances, project onto the encounter plane (perpendicular to relative velocity at TCA), and integrate the 2D Gaussian over the hard-body circle (Foster method). Cross-check with Monte Carlo sampling. Port NASA CARA's 2D Pc test cases into pytest and match their expected results.

**Risk ranking (Mani).** Score and level per Section 5.2. Confidence (0–1) must decrease as TLE age, noise or missing data increase; Mani defines the exact formula and documents it. An ML model trained on the ESA Kelvins collision-avoidance dataset is optional (Phase 5).

**Maneuver planner (Mani).** Search burn time × direction (in-track first, then radial, cross-track) × Δv. SGP4 cannot take a Δv directly, so use the **delta method**: take the asset's state at burn time, propagate it numerically (two-body + J2, `scipy.integrate.solve_ivp`) both with and without the burn, and add the difference to the SGP4 trajectory. Pick the smallest Δv reaching Pc_after ≤ 1e-6, re-screen the new trajectory for new conjunctions, check the altitude-change limit, and plan a return burn after TCA.

**Briefings (Mani).** Template-based sentences filled from the numbers (examples in Section 8.3). An optional local LLM (Ollama) may rephrase them; the template is always the fallback.

**API (Mani).** FastAPI with CORS enabled, serving exactly the JSON in Section 8. Until a module is real, its endpoint returns the matching contract example so teammate can integrate from day 1.

**Frontend (teammate).** Plain HTML/JS (no React), CesiumJS for the globe, satellite.js to animate objects from their TLEs in the browser, Plotly.js for the encounter view and charts. One `api.js` layer with a MOCK mode (reads `../contracts/examples/*.json`) and a LIVE mode (calls `API_BASE_URL`).

### 5.4 Known limitations (say these openly to judges)

- TLE accuracy is roughly kilometre-level and TLEs have no covariance; NASA CARA states that TLEs alone are not sufficient for real-world mitigation decisions. Our inputs are designed so better data (conjunction data messages or ephemerides with covariance) could plug in.
- Impulsive-burn model; no low-thrust or attitude constraints.
- One protected satellite at a time.
- Hard-body radius is a single team default, not per-object sizes.

---

## 6. Tech stack

| Layer | Choice |
| --- | --- |
| Language (backend) | Python 3.11+ |
| Orbit propagation | `sgp4` (python-sgp4), `skyfield` for time and frame conversion |
| Maths | `numpy`, `scipy` (Brent, `solve_ivp`, `cKDTree`, integration) |
| Data handling | `pandas`, `requests`, `python-dotenv` |
| API | `fastapi`, `uvicorn`, `pydantic` |
| ML (optional) | `scikit-learn` or `xgboost` |
| Tests | `pytest` |
| Frontend | HTML/CSS/JS, CesiumJS, satellite.js, Plotly.js |
| Deployment | Render (backend), Vercel or Netlify (frontend) |
| Pitch | slide deck, OBS Studio for the backup video |

---

## 7. Repository structure and ownership

```
orbitshield/                          (repo root)
├── PROJECT_CONTEXT.md                shared
├── CLAUDE.md                         shared
├── README.md                         shared
├── requirements.txt                  shared, one section per person
├── .gitignore, .env.example          shared
├── contracts/examples/*.json         shared (Section 8)
├── prompts/                          every Claude Code prompt with its result (Section 12.5)
│   ├── README.md                     shared: ID scheme and file naming
│   ├── INDEX.md                      one row per prompt; Mani section / teammate section
│   ├── mani/                         Mani only (M-###)
│   └── teammate/                        teammate only (A-###)
├── progress/
│   ├── MANI_LOG.md                   Mani only
│   └── TEAM_LOG.md                  teammate only
├── backend/                          Mani
│   ├── pyproject.toml                makes `orbitshield` installable (pip install -e backend)
│   ├── orbitshield/
│   │   ├── engine.py                 public facade: the ONLY module teammate's code imports
│   │   ├── models.py                 pydantic models that mirror Section 8
│   │   ├── config.py                 team defaults (Section 5.2)
│   │   ├── data/  propagation/  screening/  uncertainty/
│   │   ├── risk/  maneuver/  briefing/
│   │   └── api/main.py               FastAPI app
│   └── tests/
├── frontend/                         teammate
│   ├── index.html
│   ├── config.example.js             copy to config.js (gitignored) and add tokens
│   ├── css/style.css
│   └── js/  api.js  globe.js  panels.js  charts.js
├── scenarios/                        teammate
│   ├── fetch_historical.py           Space-Track downloads into scenarios/raw/ (gitignored)
│   ├── build_scenarios.py            runs the engine, writes scenarios/output/
│   └── output/*.json                 committed; the API serves them read-only
├── benchmarks/                       teammate (calls engine.py only)
├── notebooks/
│   ├── mani/                         Mani only
│   └── teammate/                        teammate only
└── docs/pitch/                       teammate
```

**Ownership rules**

1. Only the owner edits a folder. Claude Code working for Mani edits only Mani's areas; the same for teammate.
2. teammate's Python (scenarios, benchmarks) imports Mani's code **only** through `backend/orbitshield/engine.py`. If teammate needs a new engine function, he writes a request in his log under "Requests for Mani".
3. Mani's API reads `scenarios/output/` read-only; it never writes there.
4. **Shared files** change only by a pull request titled `[shared] ...` that the other person approves. `requirements.txt` has a `# --- Mani ---` and a `# --- teammate ---` section; each person adds packages only in their own section.
5. Each person edits only their own log.
6. Each person saves prompts only in their own `prompts/` folder and edits only their own section of `prompts/INDEX.md`; `prompts/README.md` is shared.

---

## 8. Interface contracts (v2)

**v2 (proposed by Mani in M-010, pending teammate's B0.2 sign-off).** Changes from v1:
- Example times carry 3 decimals, like every output.
- `delta_v_ms` is signed.
- `miss_z_km` is always 0.
- Documented: the `load_catalog` sources, `as_of` in `run_pipeline`, `make_synthetic_threat`, and the error codes.

No field was added, renamed or removed.

Contract-first rule: both sides build against these shapes from day 1. Mani's API must return exactly these fields; teammate's frontend must handle every documented value, including `null`. Example files live in `contracts/examples/` and are copied below.

### 8.1 Conventions

| Item | Convention |
| --- | --- |
| Times | ISO 8601 UTC with `Z` and exactly 3 decimals in every output and example, e.g. `2026-12-16T04:35:12.456Z`; inputs may have 0 or 3 decimals. The conjunction `id` keeps whole seconds |
| Distances | kilometres (`_km`) |
| Speeds | km/s (`_kms`); Δv in m/s (`_ms`) |
| Δv sign | `delta_v_ms` is signed along its `direction`: + prograde (in-track), outward (radial), orbit-normal (cross-track); − the opposite. The return burn has the opposite sign of the first burn. `total_delta_v_ms` is the sum of the magnitudes (always ≥ 0) |
| Positions | Earth-fixed ECEF/ITRF, km (Cesium needs metres: multiply by 1000) |
| Probabilities | plain floats (e.g. `2.4e-4`), never percentages or logs |
| Object IDs | NORAD catalog numbers (integers) |
| Object types | `PAYLOAD`, `ROCKET_BODY`, `DEBRIS`, `UNKNOWN` |
| Risk levels | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `UNASSESSED` |
| Conjunction ID | `<primary>-<secondary>-<TCA as YYYYMMDDTHHMMSSZ>` |
| `source` field | `live`, `mock` or `scenario` |
| Directions | `in-track`, `radial`, `cross-track` |
| Not yet computed | `null` (e.g. `pc`, `risk_score`, `encounter_plane`) |
| Encounter plane | NASA CARA frame: x along the miss vector, y along the relative velocity, z completing the set. So `miss_x_km` = the miss distance and `miss_z_km` is always 0; the ellipse (`sigma_major_km`, `sigma_minor_km`, `angle_deg` from x) carries the geometry |

### 8.2 REST endpoints

| Method and path | Returns | Notes |
| --- | --- | --- |
| `GET /api/health` | `{"status": "ok", "version": "0.1.0"}` | |
| `GET /api/catalog?asset_id=25544` | catalog (8.3.1) | objects with TLE lines; the asset has `is_asset: true` |
| `GET /api/conjunctions?asset_id=25544&days=7&report_km=5&age_offset_days=0&noise_km=0&drop_fraction=0` | conjunction list (8.3.2) | last three parameters drive the robustness lab; defaults 0 |
| `GET /api/conjunctions/{id}/maneuver?pc_target=1e-6` | maneuver plan (8.3.3) | 404 if the ID is unknown |
| `GET /api/scenarios` | scenario list (8.3.4) | |
| `GET /api/scenarios/{name}` | `{"scenario": {...}, "conjunctions": <8.3.2 body>, "maneuvers": {"<conjunction id>": <8.3.3 body>}}` | read from `scenarios/output/<name>.json` |

Errors use HTTP status codes and this body: `{"error": {"code": "ASSET_NOT_FOUND", "message": "No TLE for NORAD 99999"}}`. Codes:

| Status | Code | When |
| --- | --- | --- |
| 404 | `ASSET_NOT_FOUND` | no TLE for `asset_id` |
| 404 | `CONJUNCTION_NOT_FOUND` | unknown conjunction id (or not in the current screens) |
| 404 | `SCENARIO_NOT_FOUND` | no `scenarios/output/<name>.json` |
| 404 / 405 / other | `NOT_FOUND` / `METHOD_NOT_ALLOWED` / `HTTP_ERROR` | unknown path / wrong method / any other HTTP error |
| 422 | `INVALID_REQUEST` | a query parameter is missing or out of range |
| 422 | `NO_MANEUVER_NEEDED` | Pc is already at or below `pc_target` |
| 422 | `NO_FEASIBLE_MANEUVER` | no burn in the search grid meets `pc_target` within the constraints |
| 503 | `SCREENING_IN_PROGRESS` | a screen for these parameters is running; retry after the `Retry-After` header (seconds) |
| 503 | `PLANNING_IN_PROGRESS` | the manoeuvre is being planned; retry after `Retry-After` |
| 503 | `CATALOG_UNAVAILABLE` | no catalog could be downloaded and no cache is usable |
| 500 | `SCREENING_FAILED` / `PLANNING_FAILED` / `SCENARIO_INVALID` | an internal error; the message says what failed |

The frontend should poll on 503 (`*_IN_PROGRESS`) and show the message for every other code.

### 8.3 JSON examples

All values below are mock values for shape only.

#### 8.3.1 Catalog (`contracts/examples/catalog.json`)

```json
{
  "source": "mock",
  "generated_at": "2019-12-10T00:00:00.000Z",
  "notes": "Mock for shape only. The TLE is an old ISS example (epoch Dec 2019); set the globe clock to generated_at when using it.",
  "count": 1,
  "objects": [
    {
      "norad_id": 25544,
      "name": "ISS (ZARYA)",
      "object_type": "PAYLOAD",
      "is_asset": true,
      "epoch_utc": "2019-12-09T16:38:29.000Z",
      "tle_age_days": 0.31,
      "tle_line1": "1 25544U 98067A   19343.69339541  .00001764  00000-0  38792-4 0  9991",
      "tle_line2": "2 25544  51.6439 211.2001 0007417  17.6667  85.6398 15.50103472202482"
    }
  ]
}
```

#### 8.3.2 Conjunction list (`contracts/examples/conjunctions.json`)

```json
{
  "source": "mock",
  "generated_at": "2026-12-14T12:00:00.000Z",
  "notes": "Mock for shape only. Object names marked (MOCK) are invented. Encounter-plane numbers are consistent with the Pc values.",
  "asset": { "norad_id": 25544, "name": "ISS (ZARYA)" },
  "window": { "start_utc": "2026-12-14T12:00:00.000Z", "days": 7.0 },
  "degradation": { "age_offset_days": 0.0, "noise_km": 0.0, "drop_fraction": 0.0 },
  "conjunctions": [
    {
      "id": "25544-90001-20261216T043512Z",
      "primary": { "norad_id": 25544, "name": "ISS (ZARYA)", "object_type": "PAYLOAD", "tle_age_days": 0.4 },
      "secondary": { "norad_id": 90001, "name": "COSMOS 2251 DEB (MOCK)", "object_type": "DEBRIS", "tle_age_days": 2.1 },
      "tca_utc": "2026-12-16T04:35:12.456Z",
      "hours_to_tca": 40.6,
      "miss_distance_km": 0.42,
      "relative_speed_kms": 11.3,
      "pc": 2.4e-4,
      "pc_method": "foster2d",
      "pc_mc": 2.3e-4,
      "risk_score": 74,
      "risk_level": "HIGH",
      "confidence": 0.71,
      "encounter_plane": {
        "miss_x_km": 0.42,
        "miss_z_km": 0.0,
        "sigma_major_km": 1.2,
        "sigma_minor_km": 0.068,
        "angle_deg": 20.4,
        "hbr_km": 0.02
      },
      "briefing": "HIGH risk: COSMOS 2251 DEB (MOCK) passes 0.42 km from ISS (ZARYA) at 04:35 UTC on 16 Dec 2026, in 40.6 h. Collision probability 2.4e-4 (about 1 in 4,200), above the 1e-4 threshold. Recommended: 0.042 m/s prograde in-track burn at 10:05 UTC on 15 Dec; probability falls to 3.1e-7."
    },
    {
      "id": "25544-90002-20261218T110000Z",
      "primary": { "norad_id": 25544, "name": "ISS (ZARYA)", "object_type": "PAYLOAD", "tle_age_days": 0.4 },
      "secondary": { "norad_id": 90002, "name": "FENGYUN 1C DEB (MOCK)", "object_type": "DEBRIS", "tle_age_days": 9.2 },
      "tca_utc": "2026-12-18T11:00:00.000Z",
      "hours_to_tca": 95.0,
      "miss_distance_km": 0.25,
      "relative_speed_kms": 14.1,
      "pc": 3.0e-6,
      "pc_method": "foster2d",
      "pc_mc": null,
      "risk_score": 42,
      "risk_level": "MEDIUM",
      "confidence": 0.31,
      "encounter_plane": {
        "miss_x_km": 0.25,
        "miss_z_km": 0.0,
        "sigma_major_km": 20.0,
        "sigma_minor_km": 3.3,
        "angle_deg": 20.0,
        "hbr_km": 0.02
      },
      "briefing": "MEDIUM risk: FENGYUN 1C DEB (MOCK) passes 0.25 km from ISS (ZARYA) at 11:00 UTC on 18 Dec 2026, in 95.0 h. Collision probability 3.0e-6 (about 1 in 330,000) because the debris orbit data is 9.2 days old and its position is very uncertain. Confidence is low (0.31): wait for fresher tracking data before deciding on a burn."
    },
    {
      "id": "25544-90003-20261219T221000Z",
      "primary": { "norad_id": 25544, "name": "ISS (ZARYA)", "object_type": "PAYLOAD", "tle_age_days": 0.4 },
      "secondary": { "norad_id": 90003, "name": "SL-16 R/B (MOCK)", "object_type": "ROCKET_BODY", "tle_age_days": 1.2 },
      "tca_utc": "2026-12-19T22:10:00.000Z",
      "hours_to_tca": 130.2,
      "miss_distance_km": 3.9,
      "relative_speed_kms": 7.6,
      "pc": null,
      "pc_method": "pending",
      "pc_mc": null,
      "risk_score": null,
      "risk_level": "UNASSESSED",
      "confidence": null,
      "encounter_plane": null,
      "briefing": null
    }
  ]
}
```

#### 8.3.3 Maneuver plan (`contracts/examples/maneuver.json`)

```json
{
  "source": "mock",
  "generated_at": "2026-12-14T12:00:00.000Z",
  "notes": "Mock for shape only. Real trajectories have one point every 60 s; these are shortened to 2 points.",
  "conjunction_id": "25544-90001-20261216T043512Z",
  "pc_before": 2.4e-4,
  "pc_target": 1e-6,
  "recommended": {
    "burn_time_utc": "2026-12-15T10:05:12.000Z",
    "hours_before_tca": 18.5,
    "direction": "in-track",
    "delta_v_ms": 0.042,
    "pc_after": 3.1e-7,
    "miss_distance_after_km": 4.6
  },
  "options": [
    { "burn_time_utc": "2026-12-15T10:05:12.000Z", "direction": "in-track", "delta_v_ms": 0.01, "pc_after": 1.4e-4, "miss_distance_after_km": 1.3, "meets_target": false },
    { "burn_time_utc": "2026-12-15T10:05:12.000Z", "direction": "in-track", "delta_v_ms": 0.02, "pc_after": 2.6e-5, "miss_distance_after_km": 2.4, "meets_target": false },
    { "burn_time_utc": "2026-12-15T10:05:12.000Z", "direction": "in-track", "delta_v_ms": 0.03, "pc_after": 3.2e-6, "miss_distance_after_km": 3.3, "meets_target": false },
    { "burn_time_utc": "2026-12-15T10:05:12.000Z", "direction": "in-track", "delta_v_ms": 0.042, "pc_after": 3.1e-7, "miss_distance_after_km": 4.6, "meets_target": true },
    { "burn_time_utc": "2026-12-15T10:05:12.000Z", "direction": "in-track", "delta_v_ms": 0.06, "pc_after": 4.0e-9, "miss_distance_after_km": 6.6, "meets_target": true },
    { "burn_time_utc": "2026-12-15T10:05:12.000Z", "direction": "in-track", "delta_v_ms": 0.1, "pc_after": 2.0e-13, "miss_distance_after_km": 11.0, "meets_target": true }
  ],
  "return_burn": { "burn_time_utc": "2026-12-16T05:20:12.000Z", "delta_v_ms": -0.041 },
  "total_delta_v_ms": 0.083,
  "secondary_conjunctions": [],
  "constraints": { "max_altitude_change_km": 1.0, "altitude_change_km": 0.08, "within_station_keeping": true },
  "trajectory_before": [
    { "t": "2026-12-15T10:05:12.000Z", "x_km": 4512.3, "y_km": -3021.8, "z_km": 3876.1 },
    { "t": "2026-12-15T10:06:12.000Z", "x_km": 4655.9, "y_km": -2734.2, "z_km": 3990.4 }
  ],
  "trajectory_after": [
    { "t": "2026-12-15T10:05:12.000Z", "x_km": 4512.3, "y_km": -3021.8, "z_km": 3876.1 },
    { "t": "2026-12-15T10:06:12.000Z", "x_km": 4655.9, "y_km": -2734.1, "z_km": 3990.5 }
  ],
  "briefing": "Recommended: 0.042 m/s prograde in-track burn at 10:05 UTC on 15 Dec, 18.5 h before closest approach. Collision probability falls from 2.4e-4 to 3.1e-7 and the miss distance grows to 4.6 km. No new conjunctions in the 7-day window. Return burn of 0.041 m/s at 05:20 UTC on 16 Dec; total 0.083 m/s."
}
```

#### 8.3.4 Scenario list (`contracts/examples/scenarios.json`)

```json
{
  "source": "mock",
  "generated_at": "2026-12-14T12:00:00.000Z",
  "notes": "Response of GET /api/scenarios. GET /api/scenarios/{name} returns {scenario, conjunctions, maneuvers}: see PROJECT_CONTEXT.md Section 8.3.",
  "scenarios": [
    {
      "name": "iridium-cosmos-2009",
      "title": "Iridium 33 / Cosmos 2251 replay",
      "description": "Replays the 10 Feb 2009 collision using the TLEs available in the days before it.",
      "asset_norad_id": 24946,
      "as_of_utc": "2009-02-08T00:00:00.000Z"
    },
    {
      "name": "deceptive-miss",
      "title": "Small miss, low probability",
      "description": "A 0.25 km miss with old debris data: low Pc and low confidence, so no burn yet.",
      "asset_norad_id": 25544,
      "as_of_utc": "2026-12-14T12:00:00.000Z"
    }
  ]
}
```

### 8.4 Python engine facade (`backend/orbitshield/engine.py`)

teammate's `scenarios/` and `benchmarks/` code may import only these functions. Return types are pydantic models from `models.py` that serialise to the JSON above.

```python
from datetime import datetime
from orbitshield.models import Catalog, CatalogObject, Conjunction, ConjunctionList, ManeuverPlan

def load_catalog(source: str = "auto", path: str | None = None,
                 as_of: datetime | None = None, norad_ids: list[int] | None = None) -> Catalog: ...
    # source: "auto" (default: Space-Track if credentials are in .env, else CelesTrak; falls back to
    #   the other source, then to a stale cache, with a note in Catalog.notes),
    #   "spacetrack" (full on-orbit GP catalog), "celestrak" (active + 3 debris groups),
    #   "spacetrack_history" (the objects in norad_ids as they stood at as_of, from Space-Track
    #   gp_history: downloaded once and cached for good; needs norad_ids and as_of),
    #   or "file" (a TLE file at `path`, e.g. scenarios/raw/...).
    # as_of: TLEs with epochs after it are ignored; ages are relative to it.

def screen_asset(catalog: Catalog, asset_id: int, start: datetime,
                 days: float = 7.0, report_km: float = 5.0) -> list[Conjunction]: ...
    # TCA, miss distance, relative speed; pc may still be None

def assess(conjunction: Conjunction, catalog: Catalog) -> Conjunction: ...
    # fills covariance, encounter_plane, pc, pc_mc, risk_score, risk_level, confidence, briefing

def plan_maneuver(conjunction: Conjunction, catalog: Catalog,
                  pc_target: float = 1e-6) -> ManeuverPlan: ...

def run_pipeline(asset_id: int, start: datetime | None = None, days: float = 7.0,
                 catalog: Catalog | None = None, age_offset_days: float = 0.0,
                 noise_km: float = 0.0, drop_fraction: float = 0.0,
                 as_of: datetime | None = None) -> ConjunctionList: ...
    # as_of: analysis time for historical replays (catalog loaded as it stood then);
    # start defaults to as_of, else to the catalog's generated_at

def make_synthetic_threat(asset_id: int, tca: datetime, miss_km: float, relative_speed_kms: float,
                          approach: str = "crossing", catalog: Catalog | None = None) -> CatalogObject: ...
    # demo debris "SYNTHETIC DEBRIS (DEMO)", NORAD 90000-90999, DEBRIS, TLE built with sgp4init;
    # meets the asset at tca (within 1 s) with miss_km (within 50 m). approach "crossing"
    # (v_rel up to ~15 km/s) or "head-on" (v_rel >= ~14.7 km/s). Add it to a catalog copy, then screen.
```

### 8.5 Changing a contract

1. Write a "Contract change proposal" in your log: what changes, why, and who is affected.
2. The other person agrees in their log.
3. One `[shared]` PR updates Section 8, `contracts/examples/`, and Mani's `models.py` together; bump the contract version (v1 → v2) in this section's title.
4. Adding an optional field is low risk; renaming or removing a field needs both people present.

---

## 9. Git workflow

1. `main` is protected: changes arrive only through pull requests. Add each other as collaborators.
2. Branch names: `mani/<task-id>-<short-name>` or `teammate/<task-id>-<short-name>`, e.g. `mani/M2.2-range-minima`.
3. One task = one branch = one PR. Keep PRs small.
4. Before starting and before opening a PR: `git pull --rebase origin main`.
5. Commit messages: `[mani] M2.2 screening: add range-rate minima finder` or `[teammate] A2.1 panels: alert list with risk colours`.
6. A PR that touches only your own folders can be merged by you once tests pass. A PR touching shared files needs the other person's approval.
7. Never force-push `main`. Never commit `.env`, `frontend/config.js`, tokens, passwords, `data/cache/` or `scenarios/raw/`.
8. If you hit a merge conflict in a shared file, stop and message the other person before resolving it.

---

## 10. Build plan: phases, tasks, gates

Task IDs: `M` = Mani, `A` = teammate, `B` = both. Day numbers assume a 10-day build; rescale when the deadline is confirmed (Section 17). Thanks to the mock contracts, teammate is never blocked waiting for Mani. A **gate** is the check that ends a phase.

### Phase 0: Setup and contracts (day 1)

- **B0.1** Both register at space-track.org (approval can take a day).
- **M0.1** Create the GitHub repo with these starter files; protect `main`; add teammate as collaborator.
- **M0.2** Backend skeleton: `pyproject.toml`, `orbitshield` package, `config.py` with Section 5.2 defaults, `models.py` matching Section 8, FastAPI app with `/api/health` and CORS. Tests pass.
- **M0.3** Stub endpoints that return the contract example files, so the frontend can call the real API from day 1.
- **A0.1** Get a Cesium ion token; frontend skeleton: `index.html` with the globe and empty panel layout; `config.example.js`.
- **A0.2** `api.js` with MOCK mode (reads `../contracts/examples/`) and LIVE mode (`API_BASE_URL`).
- **B0.2** Both read Sections 4, 7 and 8 and sign off contracts v1 in their logs.
- **Gate G0:** contracts v1 signed off by both; repo runs on both laptops.

### Phase 1: Data, propagation, globe (days 1–2)

- **M1.1** CelesTrak download with local cache (refresh at most every 2 h), TLE parsing, object-type tagging, `Catalog` model.
- **M1.2** Vectorised SGP4 propagation, TEME → ECEF conversion, tests against the library's test vectors.
- **M1.3** `/api/catalog` returns live data with the asset flagged.
- **A1.1** `globe.js`: catalog as points from TLEs via satellite.js, coloured by object type; asset highlighted with its orbit line; clock controls.
- **A1.2** Performance: smooth with the full catalog (points, not models; sensible update interval).
- **A1.3** 3D model for the asset (`.glb` from NASA 3D Resources or a generated one), shown when zoomed in.
- **Gate G1:** the globe shows the live catalog from `/api/catalog`.

### Phase 2: Screening and alerts (days 3–4)

- **M2.1** Altitude-band prefilter.
- **M2.2** Range-minima finder (range-rate sign change at 60 s) + Brent refinement → TCA, miss distance, relative speed.
- **M2.3** Planted-conjunction test: a synthetic object placed to pass the asset must be detected with the right TCA.
- **M2.4** `/api/conjunctions` live (Pc may be `null` until Phase 3).
- **A2.1** `panels.js` alert list sorted by risk, coloured by level, handling `null` Pc and `UNASSESSED`; clicking flies the globe to the TCA point.
- **A2.2** `scenarios/fetch_historical.py`: Space-Track download of Iridium 33 (NORAD 24946) and Cosmos 2251 (NORAD 22675) TLEs for 1–10 Feb 2009 into `scenarios/raw/`. Verify both NORAD IDs on Space-Track. Credentials come from `.env`.
- **A2.3** Encounter-plane view (ellipse, hard-body circle, miss point) built against the mock data.
- **Gate G2:** the alert panel lists real conjunctions from `/api/conjunctions`.

### Phase 3: Uncertainty and collision probability (days 4–5)

- **M3.1** Covariance model versus TLE age in RIC (placeholders clearly marked until calibrated).
- **M3.2** Calibration script: older TLE propagated to newer TLE epoch for many objects; fit growth per regime; save parameters.
- **M3.3** Foster 2D Pc + Monte Carlo cross-check.
- **M3.4** Port NASA CARA 2D Pc test cases into pytest; all pass.
- **A3.1** Encounter view on live data; Pc also shown as "1 in N".
- **A3.2** `benchmarks/`: harness timing the screening and a table of Pc vs Monte Carlo agreement (via `engine.py`).
- **Gate G3:** every assessed alert shows Pc, and the CARA test cases pass.

### Phase 4: Risk ranking and maneuver planning (days 6–7)

- **M4.1** Risk score, levels, confidence formula (documented), briefing templates.
- **M4.2** Maneuver planner: burn-time × direction × Δv search with the delta method; smallest Δv reaching the target.
- **M4.3** Re-screen the post-burn trajectory; reject options that create new conjunctions; altitude-change check; return burn.
- **M4.4** `/api/conjunctions/{id}/maneuver` and `/api/scenarios` endpoints (serving `scenarios/output/`).
- **A4.1** Maneuver panel: recommended burn, before/after trajectory on the globe, fuel vs risk chart from `options`, "0 new conjunctions" badge.
- **A4.2** `scenarios/build_scenarios.py`: run the engine for the Iridium-Cosmos replay (asset = Iridium 33) and 2–3 current demo cases, including the "deceptive miss"; write `scenarios/output/`.
- **Gate G4:** one click produces a verified avoidance plan on screen.

### Phase 5: Winning extras (days 8–9)

- **M5.1** Robustness: degradation parameters (age offset, noise, drop fraction) work end to end; confidence falls; nothing crashes. Tests for each.
- **M5.2** Optional: ML risk model on the ESA Kelvins dataset, only once M5.1 is done.
- **M5.3** Performance tuning and caching of pipeline results.
- **A5.1** Iridium-Cosmos replay screen: timeline to the collision, showing when the alert appears.
- **A5.2** Robustness lab UI driving the degradation parameters.
- **A5.3** Deploy backend (Render) and frontend (Vercel/Netlify); test the live link from another network.
- **A5.4** Final benchmark numbers for the pitch slide.
- **Gate G5:** the replay runs end to end and the benchmark slide has real numbers.

### Phase 6: Freeze and pitch (day 10)

- **M6.1** Code freeze (bug fixes only), final validation numbers, README run instructions.
- **A6.1** Pitch deck: problem → solution → live demo → validation → impact → limitations → team.
- **A6.2** Demo script (5 minutes, who says what) and backup video recorded with OBS.
- **B6.1** Two full rehearsals; each person answers five judge questions about the other person's modules.
- **Gate G6:** two clean rehearsals from the live link, and the backup video works.

### 10.1 Hand-offs

| From | To | What | When |
| --- | --- | --- | --- |
| Mani | teammate | Stub endpoints (M0.3) | Day 1 |
| Mani | teammate | Live `/api/catalog` (M1.3) | Gate G1 |
| Mani | teammate | Live `/api/conjunctions` (M2.4) | Gate G2 |
| Mani | teammate | `engine.run_pipeline` usable (M3.3) | Gate G3 |
| teammate | Mani | `scenarios/output/*.json` (A4.2) | Phase 4 |
| Mani | teammate | Live maneuver endpoint (M4.4) | Gate G4 |

---

## 11. Communication and progress logs

- **Logs are how we talk asynchronously.** `progress/MANI_LOG.md` and `progress/TEAM_LOG.md` each have: a Current status block (overwritten each update), Requests for the other person (checkboxes), Notes for the other person, and log entries, newest first.
- **When to write:** at the end of every task (Claude Code does this; you check it) and at the end of every day.
- **Start of day:** read the other person's log first, then the 10-minute sync: what I finished, what I'm doing today, what blocks me, any contract changes.
- **Urgent or blocking:** message directly *and* write it in your log so the record stays complete.
- **Refer to work by task ID** (e.g. "M2.2 done, A2.1 can switch to live") and, for a Claude Code run, by prompt ID (e.g. "M-005").
- **Next 3 tasks:** each log's Current status lists the person's next 3 tasks, each with a one-line description of what it involves and anything it depends on.
- **Prompt history:** every Claude Code prompt is saved in `prompts/` with its result and listed in `prompts/INDEX.md` (Section 12.5); log entries mention their prompt ID.
- **Decisions** go in Section 14 through a `[shared]` PR, with a line in your log.

---

## 12. How we use Claude (chat) and Claude Code

### 12.1 The loop for each task

1. Start a new chat in your own Claude (chat). Upload `PROJECT_CONTEXT.md`, `MANI_LOG.md` and `TEAM_LOG.md`. Use the opener in 12.2.
2. Claude (chat) writes a Claude Code prompt using the template in 12.3.
3. On your own branch, paste the prompt into Claude Code in the repo.
4. Claude Code writes the code and tests and runs them. Read what it wrote and ask it to explain anything unclear; this is your preparation for judge questions.
5. Claude Code saves the prompt in `prompts/<name>/`, appends an entry to your log (with the prompt ID and your next 3 tasks), fills in the prompt's Result and updates its `prompts/INDEX.md` row. Check them.
6. Commit, open the PR, merge when tests pass (Section 9).

### 12.2 Claude (chat) session opener

```
I'm <Mani|teammate>. I've uploaded PROJECT_CONTEXT.md and both progress logs.
Read Section 0 first. Today I'm working on task <ID> (<short name>).
Check both logs for anything that affects this task, then write me a
Claude Code prompt using the template in Section 12.3. My next prompt ID is <M-###|A-###>
(see prompts/INDEX.md).
```

### 12.3 Claude Code prompt template

```
Prompt <ID> · <name>

I am <Mani|teammate>. Task <task ID>: <short name>. Branch: <name>/<task ID>-<short-name>.

Goal: <one or two sentences>

Context: read CLAUDE.md and PROJECT_CONTEXT.md sections <list>.

You may edit: <files/folders in my area only>
Do not edit: anything outside my area, shared files, the other person's log.

Requirements:
- <specific behaviour 1>
- <specific behaviour 2>
- Must match contract: <Section 8.x, if relevant>
- Use team defaults from config.py (Section 5.2).

Done when:
- <test or check 1>
- <test or check 2>
- All existing tests still pass.

When finished: run the tests, summarise what you changed and why, list any
assumptions or placeholders, and append an entry to progress/<NAME>_LOG.md
using the entry template in that file (mention the prompt ID; list my next 3 tasks in
Current status). Save this prompt in prompts/ and fill in its Result and INDEX.md row.
```

### 12.4 Good habits

- One task per prompt; ask for tests every time.
- Never paste passwords, tokens or `.env` contents into Claude (chat) or Claude Code prompts.
- If Claude Code wants to touch the other person's area, stop and write a request in your log instead.
- Check AICUXORA's rules on AI-generated code (Section 17) and be ready to explain every part yourselves.

### 12.5 Prompt IDs and history

- Every Claude Code prompt has an ID: `M-###` for Mani, `A-###` for teammate, numbered in order per person, plus a short name. Its first line is `Prompt <ID> · <name>`.
- Claude Code saves the exact prompt as `prompts/<mani|teammate>/<ID>_<YYYY-MM-DD>_<task-ID>_<short-name>.md`, adds a row to that person's section of `prompts/INDEX.md` (ID, date, task ID, name, status, PR link), and fills in the file's **Result** when the task is done. Without an ID, it takes the next number and says so.
- Claude Code works autonomously (CLAUDE.md Section 7): one verification at the end; it stops only for passwords/logins, deleting files or data, the other person's area, shared-contract changes, or a failure it can't fix.

---

## 13. Definition of done (every task)

- [ ] Code is on your own branch and touches only your own areas (or a `[shared]` PR was approved).
- [ ] Tests written and passing; the full test suite still passes.
- [ ] Output matches the contract (Section 8) where relevant.
- [ ] Placeholders and assumptions are marked in code and in the log.
- [ ] You can explain how it works in two sentences.
- [ ] Log entry written; Current status updated.
- [ ] PR merged into `main`.

---

## 14. Decisions log

| Date | Decision | Why |
| --- | --- | --- |
| 2026-12-14 | Build Problem Statement 1 (space debris collision prediction and avoidance) | Fully simulatable, free data, strong demo, clear validation path |
| 2026-12-14 | Working name: OrbitShield | Short, describes the product |
| 2026-12-14 | Split: Mani = engine and AI; teammate = product and demo | Clear ownership, few shared files |
| 2026-12-14 | Python + FastAPI backend; plain HTML/JS + CesiumJS + satellite.js frontend (no React) | Fastest for a two-person team |
| 2026-12-14 | Contract-first with mock JSON in `contracts/examples/` | Parallel work with no waiting and no conflicts |
| 2026-12-14 | Asset-centric screening (one protected satellite); all-vs-all is optional | Matches the demo story, far less compute |
| 2026-12-14 | Uncertainty modelled from TLE age and calibrated from TLE history | TLEs carry no covariance |
| 2026-12-14 | Pc by Foster 2D with Monte Carlo cross-check; validate against NASA CARA test cases | Standard method plus credible validation |
| 2026-12-14 | Impulsive burns, in-track first, delta method, mandatory re-screening | Fuel-efficient, simple, safe |
| 2026-12-14 | Manoeuvre trigger Pc ≥ 1e-4; target Pc ≤ 1e-6 | Common threshold plus a safety margin |
| 2026-12-14 | No paid LLM API: template briefings, optional local model via Ollama | Free, reliable, works offline |
| 2026-12-14 | Demo scenarios precomputed; backup video recorded | The stage demo cannot fail |
| 2026-12-14 | Protected asset: an ISRO Earth-observation satellite (Cartosat-3 preferred); ISS during development | Relevance to Indian judges |
| 2026-12-14 | No code copied from AGPL projects (e.g. KeepTrack); inspiration only | AGPL would force our project's licence |
| 2026-12-14 | Claude (chat) for planning and prompts; Claude Code for building | Team's chosen workflow |
| 2026-12-14 | Claude chat replaces ChatGPT as planning/prompting assistant; Claude Code still builds | One tool family for planning and building; agreed by Mani and teammate |
| 2026-12-14 | Each person edits only their own log; this file changes through `[shared]` PRs | No merge conflicts on shared context |
| 2026-12-14 | Every Claude Code prompt has an ID (M-###/A-###), is saved in prompts/ with its result and listed in prompts/INDEX.md | Traceable history of what was asked and what came out; agreed by Mani and teammate |
| 2026-12-14 | Default protected asset: Cartosat-3 (NORAD 44804); ISS (25544) kept for testing via `?asset_id=25544` | NORAD ID confirmed in the Space-Track catalog (M-007); the demo story is about an ISRO satellite. Pending teammate's B0.2 sign-off |
| 2026-12-14 | Output times always carry exactly 3 decimals (`...:52.456Z`); inputs may have 0 or 3 | TCAs are refined to 1 ms; a fixed width is simpler to parse and display. Pending teammate's B0.2 sign-off |
| 2026-12-15 | Adaptive Monte Carlo: N = clamp(100 / Pc, 1e5, 2e7) samples; `pc_mc` is `null` when Pc < 1e-6 (or for the re-screened secondary conjunctions of a plan) | A fixed 1e5 samples gave 0 hits for Pc ~1e-5; ~100 expected hits gives ~10% statistical error. Pending teammate's B0.2 sign-off |
| 2026-12-15 | Re-screen rule: a burn is rejected only if it creates a new conjunction with Pc ≥ 1e-4 (the manoeuvre trigger); lower new ones are listed in `secondary_conjunctions` | With TLE sigmas of 20–30 km days ahead, the 1e-6 target rejected every real burn (M-009). A dodge never creates an event that would itself need a burn. Confirmed by Mani (M-010); pending teammate's B0.2 sign-off |
| 2026-12-15 | Confidence = 1 / (1 + σ_in / σ½), σ_in the combined in-track sigma at TCA, σ½ = √2 × the in-track sigma of a 3-day-old TLE (≈ 9 km): 0.5 when both TLEs are 3 days old at TCA | One scale tied to TLE age that judges can understand; the old scale put almost every event near 0. Pending teammate's B0.2 sign-off |
| 2026-12-15 | Contract v2 (Section 8): 3-decimal example times, signed Δv, `miss_z_km` always 0 (CARA frame), documented sources, error codes, `as_of` and `make_synthetic_threat` | Matches what the backend has returned since M-009/M-010; no field added, renamed or removed. Proposed by Mani (M-010); pending teammate's B0.2 sign-off |

---

## 15. Glossary

**Orbits**
- **Orbit:** the path of an object around Earth; it keeps falling but moves sideways fast enough to miss.
- **LEO / MEO / GEO:** low (about 200–2,000 km, most crowded), medium (GPS), geostationary (about 35,786 km) Earth orbits.
- **Apogee / perigee:** highest / lowest point of an orbit.
- **Inclination:** tilt of the orbit relative to the equator.
- **Orbital elements:** six numbers describing an orbit's size, shape, orientation and the object's position on it.
- **State vector:** position (x, y, z) plus velocity at one moment.
- **Perturbations:** forces that slowly change an orbit: atmospheric drag, Earth's equatorial bulge (J2), Sun and Moon.
- **Kessler syndrome:** collisions creating debris that causes more collisions, in a chain reaction.

**Data**
- **TLE (Two-Line Element set):** standard two-line text format for an object's orbital elements.
- **NORAD catalog number:** an object's unique ID (ISS = 25544).
- **Epoch:** the time a TLE describes; accuracy degrades with time from the epoch.
- **Stale TLE:** an old TLE whose prediction has become inaccurate.
- **CelesTrak / Space-Track:** free sources of TLEs; Space-Track needs an account and has history.
- **CDM (Conjunction Data Message):** the standard close-approach warning format sent to operators.

**Prediction**
- **Propagation / propagator:** computing future positions from an orbit / the algorithm that does it.
- **SGP4:** the standard propagator designed for TLEs.
- **TEME / ECEF (ITRF):** the frame SGP4 outputs / the Earth-fixed frame used for display.

**Close approaches**
- **Conjunction:** a predicted close approach between two objects.
- **Primary / secondary:** our protected satellite / the other object.
- **TCA:** time of closest approach.
- **Miss distance:** separation at TCA.
- **Relative velocity:** how fast the two objects pass each other.
- **Screening:** fast filtering of candidate objects before detailed calculation.

**Uncertainty and probability**
- **Covariance:** the maths describing the size and shape of position uncertainty.
- **Error ellipsoid:** the 3D picture of that uncertainty; usually stretched along the direction of travel.
- **RIC frame:** radial, in-track, cross-track directions relative to the satellite.
- **Encounter plane (B-plane):** the 2D plane perpendicular to the relative velocity at TCA.
- **Hard-body radius (HBR):** both objects' sizes combined into one sphere.
- **Pc:** probability of collision, e.g. 1e-4 = 1 in 10,000.
- **Foster method:** the standard 2D integral for Pc over the hard-body circle.
- **Monte Carlo:** estimating Pc by sampling many random positions and counting hits.

**Manoeuvres**
- **Δv (delta-v):** change in velocity from a burn, in m/s; the measure of fuel cost.
- **In-track burn:** a push along the direction of travel; usually the most fuel-efficient dodge.
- **Secondary conjunction:** a new close approach caused by the dodge itself.
- **Station-keeping box:** the region a satellite must stay in to do its job.
- **Return burn:** a second burn back toward the original orbit.

---

## 16. Judge Q&A preparation

Both must be able to answer every question; the named person answers first.

| Likely question | Answers first |
| --- | --- |
| Why SGP4 and not a numerical propagator? | Mani |
| TLEs have no covariance. Where does your uncertainty come from? | Mani |
| Why can a 250 m miss have a lower Pc than a 420 m miss? | Mani |
| How did you validate the Pc calculation? | Mani |
| Why an in-track burn, and how do you choose its time and size? | Mani |
| What if the dodge causes a new close approach? | Mani |
| What happens with stale or missing data? | Mani |
| Would OrbitShield have caught Iridium-Cosmos in 2009? | teammate |
| How does it scale to the full catalog and mega-constellations? | teammate |
| Who would use this, and why does it matter for ISRO and India? | teammate |
| What exactly is the AI in this project? | teammate |
| What are the limitations, and what would you build next? | teammate |

---

## 17. Open questions

- [ ] Submission deadline and rounds (idea/PPT round vs prototype round). The build plan rescales once known.
- [ ] AICUXORA rules on AI-generated code and on using existing open-source libraries.
- [ ] Judging criteria and weights.
- [ ] Cartosat-3 NORAD ID (confirm on CelesTrak before coding it in).
- [ ] Space-Track account approval for Mani and teammate.
- [ ] Demo format: live on stage, video, or both? Is internet available at the venue?

---

## 18. Resources

- CelesTrak: https://celestrak.org
- Space-Track: https://www.space-track.org
- python-sgp4: https://github.com/brandon-rhodes/python-sgp4
- Skyfield: https://rhodesmill.org/skyfield/
- satellite.js: https://github.com/shashwatak/satellite-js
- CesiumJS: https://cesium.com/platform/cesiumjs/ (tokens at https://ion.cesium.com)
- NASA CARA analysis tools (Pc algorithms with test cases): https://github.com/nasa/CARA_Analysis_Tools
- NASA 3D Resources (free models): https://science.nasa.gov/3d-resources/ and https://github.com/nasa/NASA-3D-Resources
- ESA Kelvins collision avoidance challenge (dataset): https://kelvins.esa.int/collision-avoidance-challenge/
- KeepTrack (AGPL, design inspiration only, do not copy code): https://github.com/thkruz/keeptrack.space
- FastAPI: https://fastapi.tiangolo.com
