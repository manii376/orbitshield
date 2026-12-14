# Synthetic threat demo (M5.5, prompt M-010)

A made-up debris object placed on a collision course with Cartosat-3, for a HIGH/CRITICAL demo. It is never presented as real: it is named "SYNTHETIC DEBRIS (DEMO)", has a NORAD ID in the 90000–90999 mock range and type DEBRIS.

```python
threat = engine.make_synthetic_threat(44804, tca=now + 30 h, miss_km=0.2, relative_speed_kms=14.0, approach="crossing", catalog=cat)
demo = cat.model_copy(update={"objects": [*cat.objects, threat], "count": cat.count + 1})
result = engine.run_pipeline(44804, cat.generated_at, 7.0, catalog=demo)
plan = engine.plan_maneuver(conjunction, demo)
```

- **Catalog:** real Space-Track GP catalog loaded 2026-12-14 20:18:29Z, plus the threat (NORAD 90000).
- **Threat TLE:** built with `sgp4init`, epoch = Cartosat-3's TLE epoch (14 Dec 14:57:09Z), 55.5° inclination, crossing at 14.0 km/s:
  `1 90000U          26348.62302455  .00000000  00000-0  00000+0 0    01`
  `2 90000  55.5194 194.4491 0010106 297.7877 346.1575 15.19108348    08`

## The conjunction (full 7-day pipeline, 20.9 s, 17 events)

| Field | Requested | Found |
| --- | --- | --- |
| TCA | 2026-12-16 02:18:29.000Z | 02:18:29.002Z (in 30.0 h) |
| Miss distance | 0.200 km | 0.2022 km |
| Relative speed | 14.0 km/s | 14.0 km/s |
| Pc (Foster 2D) | | **6.1e-4** (about 1 in 1,600); Monte Carlo 6.2e-4 |
| Risk level / score | HIGH or CRITICAL | **HIGH** / 80 (CRITICAL only once TCA is < 24 h away) |
| Confidence | | 0.80 (both TLEs ~1.5 days old at TCA) |
| Encounter ellipse | | 0.89 × 0.15 km (1-sigma), hard body 20 m |

Briefing: "HIGH risk: SYNTHETIC DEBRIS (DEMO) passes 0.20 km from CARTOSAT 3 at 02:18 UTC on 16 Dec 2026, in 30.0 h. Collision probability 6.1e-4 (about 1 in 1,600), above the 1.0e-4 threshold. Burn recommended: open the manoeuvre planner."

## The manoeuvre plan (planned in 4.3 s)

| Field | Value |
| --- | --- |
| Burn | 2026-12-15 01:50:13.778Z, 24.5 h before TCA |
| Direction, Δv | in-track, **−0.0292 m/s** (retrograde) |
| Pc before → after | 6.1e-4 → **6.4e-7** (target 1e-6) |
| Miss after | 0.20 → **3.04 km** |
| Return burn | +0.0293 m/s at 2026-12-16 03:05:52.542Z (half an orbit after TCA) |
| Total Δv | **0.0585 m/s** |
| Altitude change | 0.106 km (limit 1 km, within station-keeping) |
| Trajectories | 1,564 ECEF points each (60 s), burn to TCA + 1 orbit |

Options at the chosen time and direction (Δv → Pc after, miss after):

| Δv | Pc after | Miss after |
| --- | --- | --- |
| 0.0050 | 4.4e-4 | 0.56 km |
| 0.0121 | 1.5e-4 | 1.27 km |
| 0.0188 | 3.0e-5 | 1.96 km |
| 0.0234 | 6.8e-6 | 2.44 km |
| **0.0292** | **6.4e-7** | **3.04 km**: first to meet the target |
| 0.0365 | 2.2e-8 | 3.78 km |
| 0.0455 | 1.1e-10 | 4.71 km |

Plan briefing: "Recommended: 0.0292 m/s retrograde in-track burn at 01:50 UTC on 15 Dec, 24.5 h before closest approach. Collision probability falls from 6.1e-4 to 6.4e-7 and the miss distance grows to 3.0 km. 17 other close approaches within 5 km after the burn, the highest at Pc 3.5e-5, below the 1.0e-4 manoeuvre trigger. Altitude changes by up to 0.11 km (within the 1 km station-keeping limit). Return burn of 0.0293 m/s at 03:05 UTC on 16 Dec; total 0.0585 m/s."

Notes:
- The 17 secondary conjunctions after the burn are the real catalog's passes, slightly moved, plus three other passes of the synthetic object itself. An orbit crossing at 55° meets the asset's orbit near the same points again later (Pc 3.9e-122, 4.8e-10 and 2.2e-7 here). The highest, OBJECT B at 3.5e-5, was already a 3.8e-5 event before the burn.
- For a CRITICAL demo, put the TCA less than 24 h ahead (e.g. now + 20 h); the plan then has less time to burn.
- Raw output in the M5.5 log entry; regenerate with the code above (the threat depends on the current Cartosat-3 TLE).
