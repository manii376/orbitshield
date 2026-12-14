"""FastAPI app: the REST endpoints of PROJECT_CONTEXT.md Section 8.2.

Live: /api/catalog (M1.3). Still mock, serving contracts/examples/ (source "mock") until
their tasks: conjunctions (M2.4), maneuver and scenarios (M4.4).
"""

import threading
import time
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

EXAMPLES_DIR = config.REPO_ROOT / "contracts" / "examples"

app = FastAPI(title="OrbitShield API", version=__version__)
# PLACEHOLDER: all origins allowed during development; restrict to the frontend's URL before deployment.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# The live catalog is ~10 MB of JSON; level 5 keeps compression fast with most of the size gain.
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)

NOT_FOUND = {404: {"model": ErrorBody}}


def error(status: int, code: str, message: str) -> JSONResponse:
    """Error response in the Section 8.2 shape: {"error": {"code", "message"}}."""
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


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
        self.json: dict[int, bytes] = {}

    def get_json(self, asset_id: int) -> bytes | None:
        """JSON of the catalog with asset_id flagged as the asset; None if asset_id is not in it."""
        with self.lock:
            if self.catalog is None or _clock() - self.loaded_at >= config.DATA_REFRESH_HOURS * 3600:
                self.catalog, self.loaded_at, self.json = engine.load_catalog(), _clock(), {}
            if asset_id not in self.json:
                if not any(o.norad_id == asset_id for o in self.catalog.objects):
                    return None
                objects = [o if o.is_asset == (o.norad_id == asset_id)
                           else o.model_copy(update={"is_asset": o.norad_id == asset_id})
                           for o in self.catalog.objects]
                self.json[asset_id] = self.catalog.model_copy(update={"objects": objects}).model_dump_json().encode()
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


@app.get("/api/conjunctions", response_model=ConjunctionList)
def conjunctions(
    asset_id: int = config.ASSET_NORAD_ID,
    days: float = Query(config.PREDICTION_WINDOW_DAYS, gt=0),
    report_km: float = Query(config.REPORT_THRESHOLD_KM, gt=0),
    age_offset_days: float = Query(0.0, ge=0),
    noise_km: float = Query(0.0, ge=0),
    drop_fraction: float = Query(0.0, ge=0, le=1),
):
    return mock_conjunctions()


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
