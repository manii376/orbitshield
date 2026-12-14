# OrbitShield

Space debris collision prediction and autonomous avoidance, built by Mani and teammate for AICUXORA 2027 (Space Technology track, Problem Statement 1).

OrbitShield protects a chosen satellite: it predicts close approaches days ahead, calculates collision probability including uncertainty, ranks threats, and recommends the cheapest safe avoidance burn, all shown on a 3D mission-control dashboard.

## Start here

- **`PROJECT_CONTEXT.md`:** everything about the project: plan, ownership, contracts, workflow, decisions. Upload it to Claude (chat) with both logs at the start of each new chat.
- **`CLAUDE.md`:** rules Claude Code follows in this repo.
- **`progress/MANI_LOG.md`, `progress/TEAM_LOG.md`:** what each person has done, current status, and requests for each other.
- **`contracts/examples/`:** example JSON for every API response.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e backend
cp .env.example .env               # then fill in your own values
uvicorn orbitshield.api.main:app --reload --port 8000
python -m http.server 5500         # then open http://localhost:5500/frontend/
```

## Team

- **Mani:** engine and AI (backend)
- **teammate:** product and demo (frontend, scenarios, pitch)
