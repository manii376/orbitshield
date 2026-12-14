# Iridium 33 – Cosmos 2251 replay (M5.4, prompt M-010)

**Event:** on 10 Feb 2009, Iridium 33 (NORAD 24946, operational) and the derelict Cosmos 2251 (NORAD 22675) collided at about 16:56 UTC, at ~790 km, 11.6 km/s. It was the first accidental collision between two intact satellites.
- **Sources for the time:** CelesTrak's event page gives "1656 UTC". It also gives SOCRATES' predicted time of closest approach as 16:55:59.806 UTC, from its last report before the collision (issued 15:02 UTC that day, predicted miss 584 m).
- **NORAD IDs:** 24946 is given on CelesTrak's page. Both IDs are confirmed by Space-Track's own records: the gp_history rows we downloaded are named "IRIDIUM 33" (24946) and "COSMOS 2251" (22675).
- **Reference time:** this replay uses 16:56:00 UTC as the collision time T. The exact second isn't published as an observation; CelesTrak's 16:55:59.806 is a prediction.

**Method:**
- Iridium 33 is the asset and Cosmos 2251 the only other object, using only the element sets with epoch ≤ as_of.
- Data: Space-Track gp_history via `engine.load_catalog("spacetrack_history", norad_ids=[24946, 22675], as_of=...)`, 55 element sets for 28 Jan–11 Feb 2009, downloaded once and cached.
- Each run: `run_pipeline` (screen from as_of to T + 6 h, Foster Pc with our calibrated TLE-age covariance, Monte Carlo cross-check), then the manoeuvre planner when Pc > 1e-6.
- Raw numbers: `iridium_replay.json`.

## Results

| as_of | TLE epochs used (Cosmos / Iridium) | Predicted TCA (vs 16:56:00) | Miss km | Pc (Foster) | pc_mc | Level | Confidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T−3 d | 7 Feb 02:55 / 7 Feb 11:34 | 16:55:59.893 (−0.11 s) | 0.688 | 6.6e-4 | 8.4e-4 | **HIGH** | 0.90 |
| T−2 d | 8 Feb 12:28 / 8 Feb 16:02 | 16:55:59.774 (−0.23 s) | 1.039 | 4.5e-5 | 4.8e-5 | MEDIUM | 0.95 |
| T−1 d | 9 Feb 11:57 / 9 Feb 08:46 | 16:55:59.806 (−0.19 s) | 0.584 | 1.2e-4 | 1.4e-4 | **HIGH** | 0.97 |
| T−12 h | 9 Feb 11:57 / 9 Feb 18:49 | 16:55:59.796 (−0.20 s) | 0.698 | 2.5e-6 | 2.6e-6 | MEDIUM | 0.97 |

Relative speed 11.65 km/s in every run, matching the reported 11.6 km/s.

**Manoeuvre plans** (Pc > 1e-6 in every run):

| as_of | Burn | Δv | Pc after | Miss after | Return burn | Total Δv | Planned in |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T−3 d | 8 Feb 17:46 UTC (47.2 h before) | −0.0062 m/s (retrograde in-track) | 6.9e-7 | 2.66 km | +0.0063 m/s, 10 Feb 17:46 | 0.0125 m/s | 1.5 s |
| T−2 d | 9 Feb 11:45 UTC (29.2 h before) | −0.0050 m/s | 2.5e-10 | 2.02 km | +0.0050 m/s | 0.0100 m/s | 1.0 s |
| T−1 d | 10 Feb 07:59 UTC (8.9 h before) | −0.0050 m/s | 5.6e-7 | 0.87 km | +0.0050 m/s | 0.0100 m/s | 0.5 s |
| T−12 h | 10 Feb 14:33 UTC (2.4 h before) | −0.0050 m/s | 3.8e-7 | 0.77 km | +0.0050 m/s | 0.0100 m/s | 0.3 s |

## What it shows, honestly

- **The geometry was predictable days ahead.** With only public TLEs, OrbitShield finds this exact encounter 3 days early: TCA within 0.25 s of the collision, miss 0.58–1.04 km. With the T−1 d data it reproduces SOCRATES' 16:55:59.806 predicted TCA to the millisecond.
- **It reaches HIGH twice (T−3 d and T−1 d), but not consistently.** The level swings HIGH → MEDIUM → HIGH → MEDIUM as new TLEs arrive. CelesTrak reported the same instability: SOCRATES' predicted miss ranged from 117 m to 1.8 km over that week, and the event never made SOCRATES' Top Ten.
- **The predicted miss was wrong by at least 0.6 km.** The objects actually collided (miss ≈ 0), while every TLE-based prediction said 0.58–1.04 km.
- **Why Pc fell as the TLEs got fresher (T−12 h: 2.5e-6):** our uncertainty model was calibrated on 2026 TLEs. At ~790 km, both TLEs < 1 day old, it gives an encounter-plane ellipse of only 0.17 × 0.08 km (1-sigma; 0.69 × 0.25 km at T−3 d), far smaller than the 0.7 km predicted miss. A small ellipse that doesn't reach the hard body gives a tiny Pc. This model is **overconfident for 2009 TLEs**: the real error was larger than its sigmas. The high confidence values (0.90–0.97) only reflect TLE age, not that the TLE accuracy itself was worse in 2009.
- **Pitch point:** TLEs alone could flag this pair days ahead (HIGH on two of four days, a cheap 1 cm/s burn each time), but they couldn't make the warning reliable. That needs either better tracking data (owner/operator ephemerides with real covariances) or a conservative covariance for old or unvalidated TLE sources.
- **The tiny burns are a caveat, not a result.** 5–6 mm/s looks enough only because the model's ellipse is small. With realistic 2009 errors, a planner should aim for a larger miss: a covariance-scaling or minimum-miss rule is a candidate for later work.
