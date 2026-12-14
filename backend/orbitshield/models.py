"""Pydantic models: the code form of the interface contracts (PROJECT_CONTEXT.md Section 8, v2).

Every API response and every engine.py return value is one of these models.
Units follow Section 8.1: km, km/s, Δv in m/s, ISO 8601 UTC times with `Z` and exactly 3 decimals
(e.g. 2026-12-15T15:30:52.456Z; inputs may have 0 or 3), plain-float
probabilities. `None` (JSON `null`) means "not yet computed". Δv is signed along its direction
(+ prograde / outward / orbit-normal); totals are sums of magnitudes. miss_z_km is always 0 (CARA frame).
Unknown fields are rejected so that drift from the contract fails loudly in tests.
"""

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, PlainSerializer, PrivateAttr


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def utc_ms(dt: datetime) -> str:
    """ISO 8601 UTC with exactly 3 decimals and Z, e.g. 2026-12-15T15:30:52.456Z (sub-ms truncated)."""
    dt = dt.astimezone(timezone.utc)
    return f"{dt:%Y-%m-%dT%H:%M:%S}.{dt.microsecond // 1000:03d}Z"


# Every contract time: parsed as an aware datetime, serialised to JSON by utc_ms.
UtcTime = Annotated[AwareDatetime, PlainSerializer(utc_ms, return_type=str, when_used="json")]


# --- Enums (Section 8.1) ---


class ObjectType(StrEnum):
    PAYLOAD = "PAYLOAD"
    ROCKET_BODY = "ROCKET_BODY"
    DEBRIS = "DEBRIS"
    UNKNOWN = "UNKNOWN"


class RiskLevel(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNASSESSED = "UNASSESSED"


class Source(StrEnum):
    LIVE = "live"
    MOCK = "mock"
    SCENARIO = "scenario"


class Direction(StrEnum):
    IN_TRACK = "in-track"
    RADIAL = "radial"
    CROSS_TRACK = "cross-track"


# --- Catalog (Section 8.3.1) ---


class CatalogObject(ContractModel):
    norad_id: int
    name: str
    object_type: ObjectType
    is_asset: bool
    epoch_utc: UtcTime
    tle_age_days: float
    tle_line1: str
    tle_line2: str
    # Robustness-lab degradation (M5.1, data/degrade.py): private, never serialised, not part of the contract.
    _offset_km: tuple[float, float, float] = PrivateAttr(default=(0.0, 0.0, 0.0))  # TEME position noise
    _noise_km: float = PrivateAttr(default=0.0)  # its 1-sigma per axis, added to the covariance
    _age_offset_days: float = PrivateAttr(default=0.0)  # added to the TLE age for the uncertainty model


class Catalog(ContractModel):
    source: Source
    generated_at: UtcTime
    notes: str | None = None
    count: int
    objects: list[CatalogObject]
    _degradation: tuple[float, float, float] = PrivateAttr(default=(0.0, 0.0, 0.0))  # (age, noise, drop) applied


# --- Conjunctions (Section 8.3.2) ---


class AssetRef(ContractModel):
    norad_id: int
    name: str


class Window(ContractModel):
    start_utc: UtcTime
    days: float


class Degradation(ContractModel):
    """Robustness-lab settings applied to the input data (all 0 = clean data)."""

    age_offset_days: float
    noise_km: float
    drop_fraction: float


class ConjunctionObject(ContractModel):
    norad_id: int
    name: str
    object_type: ObjectType
    tle_age_days: float


class EncounterPlane(ContractModel):
    """Miss vector and combined position uncertainty projected onto the plane
    perpendicular to the relative velocity at TCA (used for 2D Pc)."""

    miss_x_km: float
    miss_z_km: float
    sigma_major_km: float
    sigma_minor_km: float
    angle_deg: float
    hbr_km: float


class Conjunction(ContractModel):
    id: str  # <primary>-<secondary>-<TCA as YYYYMMDDTHHMMSSZ>
    primary: ConjunctionObject
    secondary: ConjunctionObject
    tca_utc: UtcTime
    hours_to_tca: float
    miss_distance_km: float
    relative_speed_kms: float
    pc: float | None
    pc_method: str  # e.g. "foster2d", "pending"
    pc_mc: float | None
    risk_score: int | None  # 0-100
    risk_level: RiskLevel
    confidence: float | None
    encounter_plane: EncounterPlane | None
    briefing: str | None


class ConjunctionList(ContractModel):
    source: Source
    generated_at: UtcTime
    notes: str | None = None
    asset: AssetRef
    window: Window
    degradation: Degradation
    conjunctions: list[Conjunction]


# --- Maneuver plan (Section 8.3.3) ---


class RecommendedBurn(ContractModel):
    burn_time_utc: UtcTime
    hours_before_tca: float
    direction: Direction
    delta_v_ms: float
    pc_after: float
    miss_distance_after_km: float


class ManeuverOption(ContractModel):
    burn_time_utc: UtcTime
    direction: Direction
    delta_v_ms: float
    pc_after: float
    miss_distance_after_km: float
    meets_target: bool


class ReturnBurn(ContractModel):
    burn_time_utc: UtcTime
    delta_v_ms: float


class ManeuverConstraints(ContractModel):
    max_altitude_change_km: float
    altitude_change_km: float
    within_station_keeping: bool


class TrajectoryPoint(ContractModel):
    t: UtcTime
    x_km: float  # ECEF
    y_km: float
    z_km: float


class ManeuverPlan(ContractModel):
    source: Source
    generated_at: UtcTime
    notes: str | None = None
    conjunction_id: str
    pc_before: float
    pc_target: float
    recommended: RecommendedBurn
    options: list[ManeuverOption]
    return_burn: ReturnBurn
    total_delta_v_ms: float
    # ASSUMPTION: the contract example is an empty list; items are taken to be conjunctions
    # created by the burn, in the Section 8.3.2 shape.
    secondary_conjunctions: list[Conjunction]
    constraints: ManeuverConstraints
    trajectory_before: list[TrajectoryPoint]
    trajectory_after: list[TrajectoryPoint]
    briefing: str


# --- Scenarios (Section 8.3.4 and GET /api/scenarios/{name}) ---


class Scenario(ContractModel):
    name: str
    title: str
    description: str
    asset_norad_id: int
    as_of_utc: UtcTime


class ScenarioList(ContractModel):
    source: Source
    generated_at: UtcTime
    notes: str | None = None
    scenarios: list[Scenario]


class ScenarioDetail(ContractModel):
    scenario: Scenario
    conjunctions: ConjunctionList
    maneuvers: dict[str, ManeuverPlan]  # keyed by conjunction id


# --- Errors (Section 8.2) ---


class ErrorCode(StrEnum):
    ASSET_NOT_FOUND = "ASSET_NOT_FOUND"
    CONJUNCTION_NOT_FOUND = "CONJUNCTION_NOT_FOUND"
    SCENARIO_NOT_FOUND = "SCENARIO_NOT_FOUND"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    HTTP_ERROR = "HTTP_ERROR"  # any other HTTP status raised by the framework
    INVALID_REQUEST = "INVALID_REQUEST"
    NO_MANEUVER_NEEDED = "NO_MANEUVER_NEEDED"
    NO_FEASIBLE_MANEUVER = "NO_FEASIBLE_MANEUVER"
    SCREENING_IN_PROGRESS = "SCREENING_IN_PROGRESS"  # 503 + Retry-After: poll
    PLANNING_IN_PROGRESS = "PLANNING_IN_PROGRESS"  # 503 + Retry-After: poll
    CATALOG_UNAVAILABLE = "CATALOG_UNAVAILABLE"
    SCREENING_FAILED = "SCREENING_FAILED"
    PLANNING_FAILED = "PLANNING_FAILED"
    SCENARIO_INVALID = "SCENARIO_INVALID"


class ErrorInfo(ContractModel):
    code: ErrorCode
    message: str


class ErrorBody(ContractModel):
    error: ErrorInfo
