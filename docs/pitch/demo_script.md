# OrbitShield demo script (5 minutes, A6.2)

Follows the demo story in PROJECT_CONTEXT.md Section 4.2. **M** = Mani drives the laptop and explains the engine; **A** = teammate presents. Swap roles if you prefer, but each person should be able to say the other's lines (B6.1).

## Before going on stage (10 minutes before)

1. `.env` has `OFFLINE=1` and the snapshot exists (`data/snapshot/catalog.json`; take one with `python -m orbitshield.data.snapshot` while online).
2. Start the backend: `cd backend` then `uvicorn orbitshield.api.main:app --port 8000`. Wait ~25 s for the first screen to finish (the start-up screen runs in the background).
3. From the repo root: `python -m http.server 5500`. Open http://localhost:5500/frontend/ and check that the alerts list is filled.
4. Click one alert so the first manoeuvre plan is cached, then reload the page.
5. **Internet:** Cesium, Plotly and satellite.js load from CDNs. If the venue has no internet, the page won't load: use the backup video.
6. Fallback inside the app: the **MOCK** button (contract examples) and the scenario picker (precomputed, served from `scenarios/output/`) both work without a fresh screen.

## Script

| Time | Who | Screen | Say |
| --- | --- | --- | --- |
| 0:00–0:30 | A | Deck slides 1–2 | "Over 32,000 tracked objects. Operators get many close-approach alerts; most are harmless. OrbitShield protects one satellite, here ISRO's Cartosat-3: it finds threats days ahead, says how likely a collision really is, and plans the cheapest safe dodge." |
| 0:30–1:00 | M | App, live view | "Every point is a real tracked object from today's catalogue, propagated in the browser. Yellow is Cartosat-3 and its orbit. The backend just screened Cartosat-3 against all of them for the next 7 days: 14 close approaches within 5 km, ranked by risk." |
| 1:00–2:00 | M | Scenario: *Synthetic HIGH threat on Cartosat-3*; click the HIGH alert | "To show a dangerous case, we planted a made-up debris object, labelled SYNTHETIC, on a crossing orbit. It passes 0.20 km away in 31 hours. Pc is 5.9e-4, about 1 in 1,700: HIGH. The globe flies to the closest-approach point. The encounter view shows why: the uncertainty ellipse covers the 20 m collision zone." |
| 2:00–2:40 | A | Scenario: *Small miss, low probability*; click SYNTHETIC DEBRIS | "Same object, same 0.20 km miss, but the tracking data is 7 days older. The ellipse is now 28 km long, so Pc drops to 6e-6 and confidence to 0.11. The briefing says: don't trust this low number, get fresher data. A small miss is not automatically high risk, and a low Pc from old data is not automatically safe." |
| 2:40–3:40 | M | Back to the synthetic HIGH scenario; scroll to the manoeuvre plan | "The planner searched burn times, directions and sizes. The cheapest burn that meets our 1e-6 target: 2.9 cm/s along-track, 28.6 h before. Pc falls to 7e-7 and the miss grows to 3.5 km. Fuel vs risk chart: each dot is an option. Then it re-screened the new orbit against the whole catalogue: 0 new high-risk conjunctions. Cyan on the globe is the new orbit." |
| 3:40–4:30 | A | Scenario: *Iridium 33 / Cosmos 2251 replay (T-3 days)*; show the timeline; click T-1 day | "Does it work on a real collision? In 2009 Iridium 33 and Cosmos 2251 collided. Using only the public TLEs available 3 days before, OrbitShield predicts the closest approach within a quarter of a second of the real collision and rates it HIGH. The timeline shows each day's analysis: HIGH, MEDIUM, HIGH, MEDIUM. It would have flagged it, and we are honest that TLEs alone make the warning unstable." |
| 4:30–5:00 | A | Deck slides 7–9 | "23 seconds for a full 7-day screen, all 12 NASA CARA test cases pass, our formula agrees with Monte Carlo. Limits and next steps are on the slide. Thank you." |

## If something goes wrong

- **Alerts say "Screening…" for long:** the first screen takes ~25 s after start-up. Talk through the deck slide 3 pipeline meanwhile, or switch to a scenario (they are precomputed).
- **"Planning…" on an alert:** the first plan takes 5–15 s; it retries automatically.
- **Backend down:** press **MOCK** (top right) to show the contract examples, then go to the deck.
- **No internet:** play the backup video (A6.2, to be recorded with OBS).

## Robustness lab (Q&A only)

If a judge asks "what about bad data?": live view → Robustness lab → extra TLE age 7 d → *Screen again* (~25 s). Confidence falls from 0.47 to 0.08 on average, and plans are disabled on degraded data. Numbers: `notebooks/mani/robustness_results.md`.

## Rebuilding the deck

`docs/pitch/OrbitShield_pitch.pptx` is generated from the repo's numbers by `docs/pitch/build_deck.js` (needs `pptxgenjs`: `npm install pptxgenjs` in any folder, then `NODE_PATH=<that folder>/node_modules node docs/pitch/build_deck.js`). Set `PPTX_SKILL` to a folder holding `scripts/apply_theme.js` (Claude's pptx skill) so the theme colours are written; without it the deck falls back to Office's default colours. Re-run it after `python benchmarks/run_benchmarks.py` or `python scenarios/build_scenarios.py`.
