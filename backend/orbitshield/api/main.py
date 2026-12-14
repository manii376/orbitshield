"""FastAPI app: the REST endpoints of PROJECT_CONTEXT.md Section 8.2.

Live: /api/catalog (M1.3), /api/conjunctions (M2.4, assessed with Pc since M3.3). Still mock, serving contracts/examples/
(source "mock") until M4.4: maneuver and scenarios. Every live endpoint keeps ?mock=true.
"""

import logging
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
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
    Degradation,
    ErrorBody,
    ManeuverPlan,
    ScenarioDetail,
    ScenarioList,
)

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


def run_screen(catalog: Catalog, asset_id: int, days: float, report_km: float) -> ConjunctionList:
    """One full screen plus Pc assessment; the window starts when the catalog was loaded."""
    return assess_all(screen.conjunction_list(catalog, asset_id, catalog.generated_at, days, report_km)[0], catalog)


class _Screens:
    """Conjunction screens, run one at a time in a background worker (a 7-day screen takes tens of
    seconds). Results are cached by (asset_id, days, report_km, catalog version). While a screen for
    a new catalog version runs, the previous result for the same parameters is served."""

    def __init__(self):
        self.lock = threading.RLock()  # re-entrant: a done-callback may run in the thread holding it
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="screen")
        self.jobs: dict[tuple, Future] = {}
        self.latest: dict[tuple, ConjunctionList] = {}

    def get(self, asset_id: int, days: float, report_km: float) -> ConjunctionList | None:
        """The result, or None while the first screen for these parameters is still running.

        Raises ValueError for an unknown asset, RuntimeError if no catalog is available, and
        ScreeningFailed if the screen itself failed (the next request retries it).
        """
        catalog, version = live_catalog.get_catalog()
        screen.find_asset(catalog, asset_id)
        params = (asset_id, days, report_km)
        key = (*params, version)
        with self.lock:
            job = self.jobs.get(key)
            if job is None:
                for old in [k for k in self.jobs if k[:3] == params]:
                    del self.jobs[old]
                job = self.jobs[key] = self.pool.submit(run_screen, catalog, asset_id, days, report_km)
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
        result = screens.get(asset_id, days, report_km)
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
    # PLACEHOLDER: degradation is echoed but does not change results until M5.1.
    return result.model_copy(update={"degradation": Degradation(
        age_offset_days=age_offset_days, noise_km=noise_km, drop_fraction=drop_fraction)})


@app.get("/api/conjunctions/{conjunction_id}/maneuver", response_model=ManeuverPlan, responses=NOT_FOUND)
def maneuver(conjunction_id: str, pc_target: float = Query(config.PC_MANEUVER_TARGET, gt=0, lt=1)):
    plan = mock_maneuver()
    # shortcut: the mock has one plan, so only its conjunction is "known"; real lookup in M4.4.
    if conjunction_id != plan.conjunction_id:
        return error(404, "CONJUNCTION_NOT_FOUND", f"No conjunction with id {conjunction_id}")
    return plan


@app.get("/api/scenarios", response_model=ScenarioList)
def scenarios():
    return mock_scenarios()


@app.get("/api/scenarios/{name}", response_model=ScenarioDetail, responses=NOT_FOUND)
def scenario(name: str):
    match = next((s for s in mock_scenarios().scenarios if s.name == name), None)
    if match is None:
        return error(404, "SCENARIO_NOT_FOUND", f"No scenario named {name}")
    # shortcut: every mock scenario reuses the example conjunctions and plan; M4.4 reads scenarios/output/<name>.json.
    plan = mock_maneuver()
    return ScenarioDetail(scenario=match, conjunctions=mock_conjunctions(),
                          maneuvers={plan.conjunction_id: plan})
