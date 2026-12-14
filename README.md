# OrbitShield

Space debris collision prediction and autonomous avoidance, built by Mani and teammate for AICUXORA 2027 (Space Technology track, Problem Statement 1).

OrbitShield protects a chosen satellite: it predicts close approaches days ahead, calculates collision probability including uncertainty, ranks threats, and recommends the cheapest safe avoidance burn, all shown on a 3D mission-control dashboard.

## Start here

- **`PROJECT_CONTEXT.md`:** everything about the project: plan, ownership, contracts, workflow, decisions. Upload it to Claude (chat) with both logs at the start of each new chat.
- **`CLAUDE.md`:** rules Claude Code follows in this repo.
- **`progress/MANI_LOG.md`, `progress/TEAM_LOG.md`:** what each person has done, current status, and requests for each other.
- **`contracts/examples/`:** example JSON for every API response.

## Run it

1. **Python environment** (Python 3.11+, once):

   ```bash
   python -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   pip install -e backend
   ```

2. **`.env` keys:** `cp .env.example .env`, then fill in your own values. Never commit `.env`.
   - `SPACETRACK_USER`, `SPACETRACK_PASSWORD`: your own free [Space-Track.org](https://www.space-track.org) account, for the full catalog. Without them the backend uses CelesTrak's groups.
   - `ASSET_NORAD_ID`: the protected satellite (default 44804, Cartosat-3; 25544 for the ISS).
   - Optional: `OFFLINE=1` (see step 5) and `SCREEN_WORKERS` (parallel screening processes; default: CPU count − 1, at most 6).

3. **Start the API server:**

   ```bash
   uvicorn orbitshield.api.main:app --port 8000
   ```

   The first catalog download and 7-day screen take about 20–60 s. Until then `/api/conjunctions` answers 503 `SCREENING_IN_PROGRESS`; retry after the `Retry-After` header.

4. **API docs:** open <http://localhost:8000/docs> (interactive) for every endpoint. The frontend: `python -m http.server 5500`, then <http://localhost:5500/frontend/>.

5. **Offline mode** (demo without network):

   ```bash
   python -m orbitshield.data.snapshot   # once, online: saves data/snapshot/catalog.json
   ```

   Then set `OFFLINE=1` in `.env` and restart the server. It uses the snapshot, never downloads, and screens from the snapshot's time.
   - `data/snapshot/` gets its own `.gitignore`. **Never commit or share it:** Space-Track's user agreement does not allow redistributing its data. Each person takes their own snapshot.

Tests: `pytest backend/tests`.

## Team

- **Mani:** engine and AI (backend)
- **teammate:** product and demo (frontend, scenarios, pitch)
