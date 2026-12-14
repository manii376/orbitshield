"""M5.5 synthetic threat generator: screening finds it where asked. No network (ISS fixture catalog)."""

from datetime import timedelta

import pytest

from orbitshield import engine
from orbitshield.data.synthetic import NAME
from orbitshield.models import Catalog, ObjectType, RiskLevel
from test_screening import mix  # noqa: F401 (fixture)


def catalog_of(mix):  # noqa: F811
    objs = list(mix.values())
    return Catalog(source="scenario", generated_at=mix[25544].epoch_utc + timedelta(hours=2), count=len(objs),
                   objects=objs)


@pytest.mark.parametrize("approach,miss_km,speed", [("crossing", 0.2, 14.0), ("crossing", 1.5, 3.0),
                                                     ("crossing", 0.05, 0.8), ("head-on", 0.3, 15.2)])
def test_screening_finds_the_synthetic_threat_where_asked(mix, approach, miss_km, speed):  # noqa: F811
    cat = catalog_of(mix)
    tca = cat.generated_at + timedelta(hours=20, seconds=12.345)
    threat = engine.make_synthetic_threat(25544, tca, miss_km, speed, approach, catalog=cat)
    assert threat.name == NAME and threat.object_type == ObjectType.DEBRIS and 90000 <= threat.norad_id <= 90999
    assert threat.epoch_utc == mix[25544].epoch_utc  # as if tracked together with the asset
    with_threat = cat.model_copy(update={"objects": [*cat.objects, threat], "count": cat.count + 1})
    found = [c for c in engine.screen_asset(with_threat, 25544, cat.generated_at, days=1.0)
             if c.secondary.norad_id == threat.norad_id]
    hit = min(found, key=lambda c: abs((c.tca_utc - tca).total_seconds()))
    assert abs((hit.tca_utc - tca).total_seconds()) < 1.0
    assert abs(hit.miss_distance_km - miss_km) < 0.050
    assert abs(hit.relative_speed_kms - speed) < 0.05


def test_synthetic_threat_is_high_risk_and_ids_do_not_clash(mix):  # noqa: F811
    cat = catalog_of(mix)
    tca = cat.generated_at + timedelta(hours=20)
    first = engine.make_synthetic_threat(25544, tca, 0.2, 14.0, catalog=cat)
    cat2 = cat.model_copy(update={"objects": [*cat.objects, first], "count": cat.count + 1})
    second = engine.make_synthetic_threat(25544, tca + timedelta(hours=1), 0.2, 14.0, catalog=cat2)
    assert second.norad_id == first.norad_id + 1  # lowest free mock ID
    res = engine.run_pipeline(25544, cat.generated_at, days=1.0, catalog=cat2)
    c = min((c for c in res.conjunctions if c.secondary.norad_id == first.norad_id),  # it may pass more than once
            key=lambda c: abs((c.tca_utc - tca).total_seconds()))
    assert abs((c.tca_utc - tca).total_seconds()) < 1.0
    assert c.pc > 1e-4 and c.risk_level == RiskLevel.CRITICAL  # Pc above 1e-4 and TCA within 24 h


@pytest.mark.parametrize("approach,speed", [("crossing", 20.0), ("head-on", 3.0), ("sideways", 5.0)])
def test_impossible_geometry_raises(mix, approach, speed):  # noqa: F811
    cat = catalog_of(mix)
    with pytest.raises(ValueError):
        engine.make_synthetic_threat(25544, cat.generated_at + timedelta(hours=5), 0.2, speed, approach, catalog=cat)


def test_unknown_asset_raises(mix):  # noqa: F811
    cat = catalog_of(mix)
    with pytest.raises(ValueError, match="No TLE for NORAD 1"):
        engine.make_synthetic_threat(1, cat.generated_at + timedelta(hours=5), 0.2, 10.0, catalog=cat)
