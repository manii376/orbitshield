"""FastAPI app: the REST endpoints of PROJECT_CONTEXT.md Section 8.2.

Live: /api/catalog (M1.3), /api/conjunctions (M2.4, assessed with Pc since M3.3), the manoeuvre plan (M4.4).
Scenarios are read from scenarios/output/ (built by scenarios/build_scenarios.py), falling back to contracts/examples/ (source "mock")
while that folder has none. Every live endpoint keeps ?mock=true.
"""

import logging
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import cache

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from orbitshield import __version__, config, engine
from orbitshield.models import (
    Catalog,
    ConjunctionList,
    ErrorBody,
    ManeuverPlan,
    ScenarioDetail,
    ScenarioList,
)

from orbitshield.maneuver.planner import NoFeasibleManeuver
from orbitshield.risk.assess import assess_all
from orbitshield.screening import screen

log = logging.getLogger(__name__)
EXAMPLES_DIR = config.REPO_ROOT / "contracts" / "examples"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # A 7-day screen takes tens of seconds: start the default asset's screen at startup, in the background.
    threading.Thread(target=_warm_up, name="startup-screen", daemon=True).start()
    yield


app = FastAPI(title="OrbitShield API", version=__version__, lifespan=lifespan)
# PLACEHOLDER: all origins allowed during development; restrict to the frontend's URL before deployment.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# The live catalog is ~10 MB of JSON; level 5 keeps compression fast with most of the size gain.
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)

NOT_FOUND = {404: {"model": ErrorBody}}


def error(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    """Error response in the Section 8.2 shape: {"error": {"code", "message"}}."""
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}}, headers=headers)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
    return error(exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"), str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    msg = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
    return error(422, "INVALID_REQUEST", msg)


@cache
def _mock(name: str, model: type):
    """Load contracts/examples/<name>.json once, validated against its model."""
    return model.model_validate_json((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))


def mock_catalog() -> Catalog:
    return _mock("catalog", Catalog)


def mock_conjunctions() -> ConjunctionList:
    return _mock("conjunctions", ConjunctionList)


def mock_maneuver() -> ManeuverPlan:
    return _mock("maneuver", ManeuverPlan)


def mock_scenarios() -> ScenarioList:
    return _mock("scenarios", ScenarioList)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


class _LiveCatalog:
    """The live catalog and its serialised JSON per asset, kept in memory until the data
    cache's refresh interval has passed (then engine.load_catalog reloads it)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.catalog: Catalog | None = None
        self.loaded_at = 0.0
        self.version = 0  # +1 at every (re)load; keys the conjunction cache
        self.json: dict[int, bytes] = {}

    def get_catalog(self) -> tuple[Catalog, int]:
        """The current catalog and its version, reloading it once the refresh interval has passed."""
        with self.lock:
            if self.catalog is None or _clock() - self.loaded_at >= config.DATA_REFRESH_HOURS * 3600:
                self.catalog, self.loaded_at, self.json = engine.load_catalog(), _clock(), {}
                self.version += 1
            return self.catalog, self.version

    def get_json(self, asset_id: int) -> bytes | None:
        """JSON of the catalog with asset_id flagged as the asset; None if asset_id is not in it."""
        catalog, _ = self.get_catalog()
        with self.lock:
            if asset_id not in self.json:
                if not any(o.norad_id == asset_id for o in catalog.objects):
                    return None
                objects = [o if o.is_asset == (o.norad_id == asset_id)
                           else o.model_copy(update={"is_asset": o.norad_id == asset_id})
                           for o in catalog.objects]
                self.json[asset_id] = catalog.model_copy(update={"objects": objects}).model_dump_json().encode()
            return self.json[asset_id]


_clock = time.monotonic
live_catalog = _LiveCatalog()


@app.get("/api/catalog", response_model=Catalog, responses={**NOT_FOUND, 503: {"model": ErrorBody}})
def catalog(asset_id: int = config.ASSET_NORAD_ID, mock: bool = False):
    if mock:
        return mock_catalog()
    try:
        body = live_catalog.get_json(asset_id)
    except RuntimeError as exc:  # no download and no cache, from any source
        return error(503, "CATALOG_UNAVAILABLE", str(exc))
    if body is None:
        return error(404, "ASSET_NOT_FOUND", f"No TLE for NORAD {asset_id}")
    return Response(content=body, media_type="application/json")


class ScreeningFailed(Exception):
    pass


# Conjunction id -> (conjunction, catalog it was screened with), from every finished screen (latest wins).
conjunction_index: dict = {}


def run_screen(catalog: Catalog, asset_id: int, days: float, report_km: float,
               degradation: tuple = (0.0, 0.0, 0.0)) -> ConjunctionList:
    """One full screen plus Pc assessment; the window starts when the catalog was loaded.
    degradation = (age_offset_days, noise_km, drop_fraction) for the robustness lab."""
    result, _, degraded = screen.conjunction_list(catalog, asset_id, catalog.generated_at, days, report_km,
                                                  *degradation)
    result = assess_all(result, degraded)
    if degradation == (0.0, 0.0, 0.0):  # plans are for the real data; a degraded id would shadow a clean one
        conjunction_index.update({c.id: (c, degraded) for c in result.conjunctions})
        preplan(result, degraded)
    return result


PREPLAN_TOP = 3  # after each clean screen, plan the highest-Pc events in the background (M5.3)


def preplan(result: ConjunctionList, catalog: Catalog) -> list[str]:
    """Queue manoeuvre plans (default pc_target) for the PREPLAN_TOP events with the highest Pc above the
    target, so the first /maneuver request for them is usually answered from the cache. Returns their ids."""
    target = config.PC_MANEUVER_TARGET
    top = sorted((c for c in result.conjunctions if c.pc is not None and c.pc > target), key=lambda c: -c.pc)
    for c in top[:PREPLAN_TOP]:
        plans.submit(c, catalog, target)
    return [c.id for c in top[:PREPLAN_TOP]]


class _Screens:
    """Conjunction screens, run one at a time in a background worker (a 7-day screen takes tens of
    seconds). Results are cached by (asset_id, days, report_km, catalog version). While a screen for
    a new catalog version runs, the previous result for the same parameters is served."""

    def __init__(self):
        self.lock = threading.RLock()  # re-entrant: a done-callback may run in the thread holding it
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="screen")
        self.jobs: dict[tuple, Future] = {}
        self.latest: dict[tuple, ConjunctionList] = {}

    def get(self, asset_id: int, days: float, report_km: float,
            degradation: tuple = (0.0, 0.0, 0.0)) -> ConjunctionList | None:
        """The result, or None while the first screen for these parameters is still running.
        degradation = (age_offset_days, noise_km, drop_fraction): each setting is its own screen.

        Raises ValueError for an unknown asset, RuntimeError if no catalog is available, and
        ScreeningFailed if the screen itself failed (the next request retries it).
        """
        catalog, version = live_catalog.get_catalog()
        screen.find_asset(catalog, asset_id)
        params = (asset_id, days, report_km, tuple(float(x) for x in degradation))
        key = (*params, version)
        with self.lock:
            job = self.jobs.get(key)
            if job is None:
                for old in [k for k in self.jobs if k[:-1] == params]:
                    del self.jobs[old]
                job = self.jobs[key] = self.pool.submit(run_screen, catalog, asset_id, days, report_km, params[3])
                job.add_done_callback(lambda f, params=params: self._store(params, f))
            if not job.done():
                return self.latest.get(params)
            if job.exception() is not None:
                del self.jobs[key]
                raise ScreeningFailed(str(job.exception())) from job.exception()
            return job.result()

    def _store(self, params: tuple, job: Future) -> None:
        """Keep each finished result as the one to serve while a newer screen runs."""
        if job.exception() is None:
            with self.lock:
                self.latest[params] = job.result()


screens = _Screens()


def _warm_up():
    try:
        screens.get(config.ASSET_NORAD_ID, config.PREDICTION_WINDOW_DAYS, config.REPORT_THRESHOLD_KM)
    except Exception:
        log.exception("startup screen could not be started")


@app.get("/api/conjunctions", response_model=ConjunctionList,
         responses={**NOT_FOUND, 500: {"model": ErrorBody}, 503: {"model": ErrorBody}})
def conjunctions(
    asset_id: int = config.ASSET_NORAD_ID,
    days: float = Query(config.PREDICTION_WINDOW_DAYS, gt=0),
    report_km: float = Query(config.REPORT_THRESHOLD_KM, gt=0),
    age_offset_days: float = Query(0.0, ge=0),
    noise_km: float = Query(0.0, ge=0),
    drop_fraction: float = Query(0.0, ge=0, le=1),
    mock: bool = False,
):
    if mock:
        return mock_conjunctions()
    try:
        result = screens.get(asset_id, days, report_km, (age_offset_days, noise_km, drop_fraction))
    except ValueError as exc:
        return error(404, "ASSET_NOT_FOUND", str(exc))
    except ScreeningFailed as exc:
        return error(500, "SCREENING_FAILED", str(exc))
    except RuntimeError as exc:  # no catalog download and no cache
        return error(503, "CATALOG_UNAVAILABLE", str(exc))
    if result is None:
        return error(503, "SCREENING_IN_PROGRESS",
                     f"Screening NORAD {asset_id} over {days:g} days is running; retry shortly.",
                     headers={"Retry-After": "10"})
    return result


class PlanningFailed(Exception):
    pass


PLAN_WAIT_S = 8.0  # answer directly if a plan finishes this fast; otherwise 503 and keep computing


def run_plan(conjunction, catalog: Catalog, pc_target: float) -> ManeuverPlan:
    return engine.plan_maneuver(conjunction, catalog, pc_target)


class _Plans:
    """Manoeuvre plans, computed one at a time in a background worker and cached by (id, pc_target)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="plan")
        self.jobs: dict[tuple, Future] = {}

    def submit(self, conjunction, catalog: Catalog, pc_target: float) -> Future:
        """Start planning (if not already started or done) and return the job."""
        key = (conjunction.id, pc_target)
        with self.lock:
            job = self.jobs.get(key)
            if job is None:
                job = self.jobs[key] = self.pool.submit(run_plan, conjunction, catalog, pc_target)
            return job

    def get(self, conjunction, catalog: Catalog, pc_target: float) -> ManeuverPlan | None:
        """The plan, or None while it is still being computed. Raises NoFeasibleManeuver (cached, it is
        deterministic) or PlanningFailed (not cached: the next request retries)."""
        key = (conjunction.id, pc_target)
        job = self.submit(conjunction, catalog, pc_target)
        try:
            return job.result(timeout=PLAN_WAIT_S)
        except TimeoutError:
            return None
        except NoFeasibleManeuver:
            raise
        except Exception as exc:
            with self.lock:
                self.jobs.pop(key, None)
            raise PlanningFailed(str(exc)) from exc


plans = _Plans()


@app.get("/api/conjunctions/{conjunction_id}/maneuver", response_model=ManeuverPlan,
         responses={**NOT_FOUND, 422: {"model": ErrorBody}, 500: {"model": ErrorBody}, 503: {"model": ErrorBody}})
def maneuver(conjunction_id: str, pc_target: float = Query(config.PC_MANEUVER_TARGET, gt=0, lt=1),
             mock: bool = False):
    if mock:
        plan = mock_maneuver()
        if conjunction_id != plan.conjunction_id:
            return error(404, "CONJUNCTION_NOT_FOUND", f"No conjunction with id {conjunction_id}")
        return plan
    found = conjunction_index.get(conjunction_id)
    if found is None:
        return error(404, "CONJUNCTION_NOT_FOUND", f"No conjunction with id {conjunction_id} in the current screens")
    conjunction, catalog = found
    if conjunction.pc is not None and conjunction.pc <= pc_target:
        return error(422, "NO_MANEUVER_NEEDED",
                     f"Pc {conjunction.pc:.2e} is already at or below the target {pc_target:g}")
    try:
        plan = plans.get(conjunction, catalog, pc_target)
    except NoFeasibleManeuver as exc:
        return error(422, "NO_FEASIBLE_MANEUVER", str(exc))
    except PlanningFailed as exc:
        return error(500, "PLANNING_FAILED", str(exc))
    if plan is None:
        return error(503, "PLANNING_IN_PROGRESS", f"Planning a manoeuvre for {conjunction_id}; retry shortly.",
                     headers={"Retry-After": "10"})
    return plan


SCENARIOS_DIR = config.REPO_ROOT / "scenarios" / "output"
_SCENARIO_NAME = re.compile(r"^[A-Za-z0-9_-]+$")  # file names only: no paths from the URL


def _scenario_files() -> list:
    return sorted(SCENARIOS_DIR.glob("*.json")) if SCENARIOS_DIR.is_dir() else []


@app.get("/api/scenarios", response_model=ScenarioList)
def scenarios():
    """Scenarios from scenarios/output/*.json (each a {scenario, conjunctions, maneuvers} file); the contract
    example while there are none."""
    found = []
    for path in _scenario_files():
        try:
            found.append(ScenarioDetail.model_validate_json(path.read_text(encoding="utf-8")).scenario)
        except (OSError, ValueError) as exc:
            log.warning("skipping invalid scenario file %s: %s", path.name, exc)
    if not found:
        return mock_scenarios()
    return ScenarioList(source="scenario", generated_at=datetime.now(timezone.utc).replace(microsecond=0),
                        notes=f"Read from scenarios/output/ ({len(found)} scenarios).", scenarios=found)


@app.get("/api/scenarios/{name}", response_model=ScenarioDetail,
         responses={**NOT_FOUND, 500: {"model": ErrorBody}})
def scenario(name: str):
    if not _scenario_files():
        match = next((s for s in mock_scenarios().scenarios if s.name == name), None)
        if match is None:
            return error(404, "SCENARIO_NOT_FOUND", f"No scenario named {name}")
        plan = mock_maneuver()  # the mock scenarios share the example conjunctions and plan
        return ScenarioDetail(scenario=match, conjunctions=mock_conjunctions(), maneuvers={plan.conjunction_id: plan})
    path = SCENARIOS_DIR / f"{name}.json"
    if not _SCENARIO_NAME.match(name) or not path.is_file():
        return error(404, "SCENARIO_NOT_FOUND", f"No scenario named {name}")
    try:
        return ScenarioDetail.model_validate_json(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return error(500, "SCENARIO_INVALID", f"scenarios/output/{name}.json does not match the contract: {exc}")
