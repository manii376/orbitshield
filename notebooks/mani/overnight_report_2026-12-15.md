# Overnight report: prompt M-010 (2026-12-15)

All 7 tasks are finished:
- Six PRs are merged (#11–#15, #17).
- Contract v2 (PR #16) is open and **not merged**, waiting for teammate's sign-off, as the prompt asked.
- Nothing was blocked, and GitHub/Space-Track logins worked throughout.
- Final test count on main: **218 passed** (215 on the contract-v2 branch).

## Per task

| # | Task | Status | PR | Key numbers |
| --- | --- | --- | --- | --- |
| 1 | M5.0 confirm the re-screen rule; re-scale confidence | merged | [#11](https://github.com/manii376/orbitshield/pull/11) | Confidence 0.5 at 3 days of TLE age; real events 0.11–0.95; 9 of 14 below 0.4 |
| 2 | M5.1 robustness | merged | [#12](https://github.com/manii376/orbitshield/pull/12) | Degradation now real; source fallback chain; SGP4 failures kept as UNASSESSED |
| 3 | M5.3 performance | merged | [#13](https://github.com/manii376/orbitshield/pull/13) | 7-day screen 60.8 → 18.5 s; plans 4–8 s (were 12–14 s) |
| 4 | M5.4 Iridium–Cosmos replay | merged | [#14](https://github.com/manii376/orbitshield/pull/14) | TCA within 0.23 s, 3 days ahead; HIGH at T−3 d and T−1 d, MEDIUM at T−2 d and T−12 h |
| 5 | M5.5 synthetic threat | merged | [#15](https://github.com/manii376/orbitshield/pull/15) | TCA within 1 ms, miss within 0.3 m; demo Pc 6.1e-4, HIGH; burn 0.0292 m/s |
| 6 | Contract v2 proposal | **open, not merged** | [#16](https://github.com/manii376/orbitshield/pull/16) | Section 8 v2, examples, 4 rows in Section 14, error codes |
| 7 | M6.1 prep (offline) | merged | [#17](https://github.com/manii376/orbitshield/pull/17) | Snapshot of 32,674 objects (10.1 MB) loads offline in 2.3 s |

## Robustness (CZ-4C DEB vs Cartosat-3, `notebooks/mani/robustness_results.md`)

| Degradation | Miss km | Pc | Confidence | Events (≤ 5 km / Pc ≥ 1e-6) |
| --- | --- | --- | --- | --- |
| none | 3.58 | 1.29e-5 | 0.38 | 14 / 4 |
| TLE age +1 d | 3.58 | 1.37e-5 | 0.28 | |
| TLE age +3 d | 3.58 | 8.14e-6 | 0.16 | |
| TLE age +7 d | 3.58 | 2.33e-6 | 0.07 | (ellipse 6.0 → 46.9 km) |
| noise 0.5 km | 3.79 | 1.64e-5 | 0.38 | 16 / 6 |
| noise 1 km | 4.01 | 1.57e-5 | 0.38 | 16 / 9 |
| noise 2 km | 4.45 | 1.01e-5 | 0.38 | 18 / 17 |
| drop 10% | 3.58 | 1.29e-5 | 0.38 | 14 / 4 |
| drop 30% | not found | | | 10 / 3 (CZ-4C lost) |

What it shows:
- Older data blurs the risk: Pc falls while confidence falls.
- Noise creates false alarms.
- Missing objects are missed threats.

## Timings (Cartosat-3, 32,674-object catalog, 14 events)

| | Before | After |
| --- | --- | --- |
| 7-day screen | 60.8 s | 18.5 s with 6 workers (16.7 s once they are running) |
| `run_pipeline` (screen + assessment) | ~67 s | 18.2 s |
| Plan OBJECT B / OBJECT D / CZ-4C | 12.5 / n/a / 13.6 s | 4.2 / 6.5 / 8.1 s |

- The top 3 events are pre-planned in the background after each screen, so the first manoeuvre request usually hits the cache.
- Serial and parallel screens give identical results.

## Iridium 33 / Cosmos 2251 (`notebooks/mani/iridium_replay.md`)

The collision was at about 16:56:00 UTC, 10 Feb 2009. NORAD IDs 24946 and 22675 were checked on CelesTrak and in Space-Track's records.

| as_of | TCA error | Miss km | Pc | Level | Confidence | Plan |
| --- | --- | --- | --- | --- | --- | --- |
| T−3 d | −0.11 s | 0.688 | 6.6e-4 | HIGH | 0.90 | −0.0062 m/s, Pc after 6.9e-7 |
| T−2 d | −0.23 s | 1.039 | 4.5e-5 | MEDIUM | 0.95 | −0.0050 m/s, 2.5e-10 |
| T−1 d | −0.19 s | 0.584 | 1.2e-4 | HIGH | 0.97 | −0.0050 m/s, 5.6e-7 |
| T−12 h | −0.20 s | 0.698 | 2.5e-6 | MEDIUM | 0.97 | −0.0050 m/s, 3.8e-7 |

- **What worked:** the collision is found 3 days ahead, and the T−1 d run reproduces SOCRATES' predicted TCA (16:55:59.806) and its 584 m miss exactly.
- **What didn't (said honestly):**
  - It reaches HIGH on only 2 of the 4 runs.
  - The actual miss was ~0, but the TLEs said 0.58–1.04 km.
  - Our 2026-calibrated covariance is overconfident for 2009 TLEs: only 0.17 × 0.08 km at T−12 h.
- This makes a good pitch point: TLEs alone give an early warning, but not a reliable one.
- Space-Track use: 12 requests, all cached for good (the gp_history "1 / lifetime" policy).

## Synthetic threat (`notebooks/mani/synthetic_demo.md`)

- **Setup:** Cartosat-3, a threat at now + 30 h, 0.2 km miss, 14 km/s crossing. NORAD 90000 "SYNTHETIC DEBRIS (DEMO)", type DEBRIS.
- **Found:**
  - TCA +0.002 s, miss 0.2022 km.
  - Pc **6.1e-4** (Monte Carlo 6.2e-4), **HIGH**, score 80, confidence 0.80. It is HIGH, not CRITICAL, because the TCA is more than 24 h away.
- **Plan:**
  - **−0.0292 m/s in-track (retrograde)** at 15 Dec 01:50 UTC, 24.5 h before TCA. Pc falls to 6.4e-7 and the miss grows to 3.04 km.
  - Return burn +0.0293 m/s; total 0.0585 m/s; altitude change 0.106 km.
  - 17 other approaches after the burn; the worst is Pc 3.5e-5, below the trigger.
  - Planned in 4.3 s; the full pipeline took 20.9 s.

## Every decision made overnight

1. **Re-screen rule** confirmed at 1e-4 (the manoeuvre trigger), with the reason in config.py and Section 14 (PR #16).
2. **Confidence** = 1/(1 + σ_in/σ½), with σ½ = √2 × the in-track sigma of a 3-day-old TLE (8.96 km). It measures data quality only.
3. **Degradation:**
   - Noise is a constant inertial offset per secondary.
   - The age offset changes only the uncertainty model, not the reported `tle_age_days`.
   - Fixed seed 0.
   - Degraded screens are not used for manoeuvre planning.
4. **Source fallback order:** Space-Track → CelesTrak → stale Space-Track cache → stale CelesTrak cache, as the prompt ordered.
5. **Parallel screening:** subprocess workers over pipes (no main guard needed for engine users). Up to 6 workers, limited by memory; `SCREEN_WORKERS` overrides. No numba.
6. **Secondary conjunctions** in a plan get Foster Pc only (`pc_mc` null).
7. **Pre-planning:** the top 3 events (`PREPLAN_TOP = 3`).
8. **Historical replay:**
   - A TLE counts as available if its epoch ≤ as_of; CREATION_DATE is downloaded but not used.
   - 10-day look-back.
   - T = 16:56:00 UTC.
9. **Synthetic threat:**
   - Relative speed 14 km/s for the demo (the prompt gave none).
   - TLE epoch = the asset's; no drag (B* = 0).
   - "head-on" means a crossing angle ≥ 150° (v_rel ≥ ~14.7 km/s), so no orbit dips into the Earth.
   - `catalog` is an extra optional argument.
10. **Contract v2:**
    - Its log entry sits on main, not on the PR branch, to avoid conflicts.
    - The example 1 ellipse angle changed 5.0° → 20.4° to keep Pc 2.4e-4 with `miss_z_km` 0.
    - Added a `models.ErrorCode` enum.
11. **Offline mode:**
    - The script writes `data/snapshot/.gitignore`; the shared root `.gitignore` is untouched.
    - Offline ignores `as_of` for "auto".
    - `OFFLINE` is documented in the README but not added to `.env.example` (a shared file).
    - Space-Track data is never redistributed.

## Needs Mani

- **Check the Iridium covariance finding.** Do we add a conservative covariance scale for old or unvalidated TLE sources, or a minimum-miss rule in the planner? The 5 mm/s Iridium burns are only "enough" under a too-small ellipse. Candidate for M6.2.
- **Take your own offline snapshot** before demo day (`python -m orbitshield.data.snapshot`), then rehearse with `OFFLINE=1`.
- **Review PR #16** with teammate.

## Needs teammate

- **Sign off contract v2 (B0.2) on PR #16**, then merge it. It changes his MOCK data:
  - The return burn is now negative.
  - `miss_z_km` is 0.
  - Example times have 3 decimals.
- **A4.2 / A2.2:** he can build the Iridium scenario on `engine.load_catalog("spacetrack_history", norad_ids=[24946, 22675], as_of=...)` (cached gp_history) instead of his own fetcher; his choice.
- **Demo scenario:** `engine.make_synthetic_threat` gives a guaranteed HIGH (TCA > 24 h) or CRITICAL (< 24 h) event.
- **B0.1** (Space-Track registration), if still open.
