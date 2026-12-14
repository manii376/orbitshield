# Robustness results (M5.1, prompt M-010)

Event: **CZ-4C DEB (NORAD 37567) vs Cartosat-3 (44804)**, TCA 2026-12-18 03:50:26Z, 80.4 h after the window start.
Catalog: Space-Track GP, 32,674 objects, loaded 2026-12-14 19:29:09Z; 7-day screen, 5 km report distance.
Degradations are seeded (data/degrade.py, seed 0): the same noise and drops every run.

## Older tracking data (age_offset_days added to every TLE age)

| Extra age | Miss km | Pc | Confidence | Level | Ellipse σ major × minor (km) |
| --- | --- | --- | --- | --- | --- |
| +0 d | 3.58 | 1.29e-05 | 0.38 | MEDIUM | 6.0 × 0.42 |
| +1 d | 3.58 | 1.37e-05 | 0.28 | MEDIUM | 9.5 × 0.56 |
| +3 d | 3.58 | 8.14e-06 | 0.16 | MEDIUM | 18.8 × 0.87 |
| +7 d | 3.58 | 2.33e-06 | 0.07 | MEDIUM | 46.9 × 1.63 |

## Position noise on every secondary (1-sigma per axis; covariance inflated to match)

| Noise | Miss km | Pc | Confidence | Level |
| --- | --- | --- | --- | --- |
| 0 km | 3.58 | 1.29e-05 | 0.38 | MEDIUM |
| 0.5 km | 3.79 | 1.64e-05 | 0.38 | MEDIUM |
| 1.0 km | 4.01 | 1.57e-05 | 0.38 | MEDIUM |
| 2.0 km | 4.45 | 1.01e-05 | 0.38 | MEDIUM |

## Missing objects (drop_fraction of the catalog removed, never the asset)

| Dropped | Events found (≤ 5 km) | Events with Pc ≥ 1e-6 | CZ-4C still found |
| --- | --- | --- | --- |
| 0% | 14 | 4 | yes |
| 10% | 14 | 4 | yes |
| 30% | 10 | 3 | no |

## Reading it

- **Older data does not raise the alarm, it blurs it.** With every TLE 7 days older, the uncertainty ellipse grows from 6.0 to 46.9 km and Pc *falls* from 1.3e-5 to 2.3e-6. The conjunction is not safer: the probability is just spread over a larger ellipse (the "dilution region"). Confidence falls from 0.38 to 0.07, so the briefing says "low confidence: wait for fresher tracking data" instead of trusting the lower number. Pc alone would mislead here; Pc with confidence doesn't.
- **Position noise makes false alarms, not missed events.** 2 km of noise moves CZ-4C's miss from 3.58 to 4.45 km, but Pc stays at the same order (1.0–1.6e-5). Across the window, events with Pc ≥ 1e-6 go from 4 to 17: noisy data and the matching inflated covariance put many more objects in the "maybe" zone. Confidence barely moves (0.38) because the 6 km in-track TLE error already dominates a 0.5–2 km noise.
- **Missing objects are missed threats.** Dropping 10% of the catalog happened to keep all 14 events; dropping 30% loses 4 of 14, including CZ-4C. A screen can only warn about objects it tracks: completeness of the catalog matters as much as accuracy.
- Method: the age rows re-assess the same screened event (ages change the covariance, not the geometry); each noise and drop row is a full 7-day screen of the degraded catalog. Runs: 6 screens, 382 s in total.
