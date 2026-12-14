"""Team defaults (PROJECT_CONTEXT.md Section 5.2).

Change these only by agreement between Mani and teammate, and record the change in
PROJECT_CONTEXT.md Section 14. Never hard-code these values anywhere else.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# .env lives at the repo root (two levels above this package).
REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

# --- Screening ---
PREDICTION_WINDOW_DAYS: float = 7.0
COARSE_STEP_S: float = 60.0  # time step for finding approach minima
REPORT_THRESHOLD_KM: float = 5.0  # report conjunctions with miss distance <= this
HARD_BODY_RADIUS_KM: float = 0.02  # combined, 20 m; configurable per object later
PREFILTER_MARGIN_KM: float = 50.0  # widen the asset's perigee-apogee band by this before the overlap test
SCREEN_CHUNK_OBJECTS: int = 100  # candidates per chunk (7 days at 60 s: ~25 MB per array, ~150 MB peak per worker)
# Worker processes for screening (screening/workers.py); 1 = no subprocesses. Memory: ~250 MB each.
SCREEN_WORKERS: int = int(os.getenv("SCREEN_WORKERS", str(max(1, min(6, (os.cpu_count() or 2) - 1)))))

# --- Collision probability and maneuver triggers ---
PC_MANEUVER_TRIGGER: float = 1e-4  # plan a burn when Pc >= this
PC_MANEUVER_TARGET: float = 1e-6  # a burn must bring Pc_after <= this (100x margin)
MONTE_CARLO_SAMPLES: int = 100_000  # minimum; adaptive N = clamp(TARGET_HITS / Pc, MIN, MAX) (M-009)
MONTE_CARLO_MAX_SAMPLES: int = 20_000_000
MONTE_CARLO_TARGET_HITS: float = 100.0  # expected hits aimed for: ~10% statistical error
MONTE_CARLO_BATCH: int = 1_000_000  # samples drawn per batch (memory)
MONTE_CARLO_MIN_PC: float = 1e-6  # below this, even 20 million samples expect < 20 hits: pc_mc stays null

# --- Confidence (formula in risk/assess.py; re-scaled in M-010) ---
# confidence = 1 / (1 + σ_in / σ½): σ_in is the combined calibrated in-track sigma at TCA, and σ½ is that sigma
# for two low-regime TLEs both this many days old, so confidence is 0.5 there (~0.9 at 1 day, ~0.16 at 7 days).
CONFIDENCE_HALF_AGE_DAYS: float = 3.0
CONFIDENCE_LOW: float = 0.4  # below this, briefings advise waiting for fresher tracking data

# --- Risk levels ---
# HIGH: Pc >= 1e-4 · MEDIUM: 1e-6 <= Pc < 1e-4 · LOW: Pc < 1e-6
# CRITICAL: HIGH and TCA < 24 h · UNASSESSED: Pc not yet computed
RISK_HIGH_PC: float = 1e-4
RISK_MEDIUM_PC: float = 1e-6
RISK_CRITICAL_HOURS: float = 24.0

# --- Risk score (0-100), null when Pc is null ---
# 100 × (0.7 × clamp((log10(Pc) + 8) / 6) + 0.3 × clamp(1 − hours_to_tca / 168))
RISK_SCORE_PC_WEIGHT: float = 0.7
RISK_SCORE_TIME_WEIGHT: float = 0.3
RISK_SCORE_LOG10_PC_OFFSET: float = 8.0
RISK_SCORE_LOG10_PC_SPAN: float = 6.0
RISK_SCORE_HORIZON_HOURS: float = 168.0

# --- Maneuver search ---
DELTA_V_MIN_MS: float = 0.005
DELTA_V_MAX_MS: float = 1.0
BURN_SEARCH_START_HOURS_BEFORE_TCA: float = 48.0
BURN_SEARCH_END_ORBITS_BEFORE_TCA: float = 1.0
BURN_SEARCH_STEP_ORBITS: float = 0.25
MAX_ALTITUDE_CHANGE_KM: float = 1.0  # proxy for staying in the station-keeping box
DELTA_V_GRID_POINTS: int = 25  # log-spaced Δv values from DELTA_V_MIN_MS to DELTA_V_MAX_MS
RESCREEN_RADIUS_KM: float = 300.0  # screening keeps candidate samples this close to the asset for re-screens
# A burn is rejected if its re-screen finds a NEW conjunction with Pc >= this. The manoeuvre trigger, not the
# target: days ahead, TLE in-track sigmas of 20-30 km give ~1e-6..1e-5 to ANY pass within 5 km, so the target
# (1e-6) rejected every burn for real events (M-009). Lower new events are listed in secondary_conjunctions.
# DECISION (confirmed by Mani, M-010): 1e-4, the manoeuvre trigger, so a dodge never creates a conflict that would
# itself need a burn. Setting it to PC_MANEUVER_TARGET restores the stricter rule (then real burns rarely pass).
RESCREEN_REJECT_PC: float = PC_MANEUVER_TRIGGER

# --- Data ---
DATA_REFRESH_HOURS: float = 2.0  # refresh CelesTrak at most this often; be polite
DATA_CACHE_DIR: Path = REPO_ROOT / os.getenv("DATA_CACHE_DIR", "data/cache")
DEGRADATION_SEED: int = 0  # robustness lab (data/degrade.py): same noise and drops every run
# OFFLINE=1: engine.load_catalog() (source "auto", used by the API) reads data/snapshot/ and never downloads (M6.1)
OFFLINE: bool = os.getenv("OFFLINE", "0").strip().lower() in ("1", "true", "yes")
SNAPSHOT_DIR: Path = REPO_ROOT / "data" / "snapshot"
STALE_TLE_DAYS: float = 30.0  # TLEs older than this are kept but counted as stale (decayed/lost objects)

# --- Protected asset ---
# Cartosat-3 (catalog name "CARTOSAT 3", NORAD 44804, confirmed in the Space-Track catalog, M-007).
# ISS (25544) stays available for testing via ?asset_id=25544.
ASSET_NORAD_ID: int = int(os.getenv("ASSET_NORAD_ID", "44804"))
