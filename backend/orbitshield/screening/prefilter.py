"""M2.1 Altitude-band prefilter.

An object can only come close to the asset if their altitude ranges overlap: an object whose
lowest point (perigee) is above the asset's highest point (apogee), or whose apogee is below the
asset's perigee, can never meet it. SGP4's initialisation gives each TLE's mean perigee and apogee
(from mean motion and eccentricity), so this costs one Satrec per object and no propagation.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from sgp4.api import Satrec

from orbitshield import config
from orbitshield.models import CatalogObject


@dataclass
class Band:
    perigee_km: float  # altitude above the SGP4 (WGS-72) Earth radius
    apogee_km: float


def altitude_band(obj: CatalogObject) -> Band | None:
    """Mean perigee/apogee altitude from the TLE; None if SGP4 rejects it or it is below the surface."""
    try:
        sat = Satrec.twoline2rv(obj.tle_line1, obj.tle_line2)
    except Exception:
        return None
    perigee, apogee = sat.altp * sat.radiusearthkm, sat.alta * sat.radiusearthkm
    if sat.error or not np.isfinite([perigee, apogee]).all() or perigee < 0:
        return None
    return Band(perigee, apogee)


def prefilter(objects: Sequence[CatalogObject], asset: CatalogObject,
              margin_km: float = config.PREFILTER_MARGIN_KM) -> list[CatalogObject]:
    """Candidates whose [perigee, apogee] overlaps the asset's band widened by margin_km (asset excluded)."""
    band = altitude_band(asset)
    if band is None:
        raise ValueError(f"asset {asset.norad_id} has no usable TLE")
    lo, hi = band.perigee_km - margin_km, band.apogee_km + margin_km
    keep = []
    for o in objects:
        if o.norad_id == asset.norad_id:
            continue
        b = altitude_band(o)
        if b is not None and b.perigee_km <= hi and b.apogee_km >= lo:
            keep.append(o)
    return keep
