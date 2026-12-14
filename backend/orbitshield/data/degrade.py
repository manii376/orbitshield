"""M5.1 Robustness lab: degrade a catalog on purpose to see how the results hold up.

- age_offset_days: added to every object's TLE age (asset included) for the uncertainty model, as if
  all tracking data were that much older. Positions are unchanged; sigmas, Pc and confidence change.
- noise_km: each secondary gets a Gaussian position error (1-sigma noise_km per TEME axis), held
  constant over the window, and its covariance is inflated by noise_km² on every axis to match.
  The asset is never perturbed.
- drop_fraction: that fraction of catalog objects is removed at random (never the asset).

Random draws are seeded and indexed by NORAD ID, so each object always gets the same noise vector
and the same drop draw: results are reproducible, and the objects dropped at 0.1 are also dropped
at 0.3. The degradation travels with the catalog (private model attributes, never serialised), so
screening, assessment and manoeuvre planning all see the same degraded data.
"""

import numpy as np

from orbitshield import config
from orbitshield.models import Catalog, CatalogObject


def offset_km(obj: CatalogObject) -> np.ndarray:
    return np.asarray(obj._offset_km, dtype=float)


def degrade(catalog: Catalog, asset_id: int, age_offset_days: float = 0.0, noise_km: float = 0.0,
            drop_fraction: float = 0.0, seed: int = config.DEGRADATION_SEED) -> Catalog:
    """A degraded copy of the catalog (the catalog itself when nothing is degraded)."""
    if age_offset_days < 0 or noise_km < 0 or not 0 <= drop_fraction <= 1:
        raise ValueError("degradation needs age_offset_days >= 0, noise_km >= 0 and 0 <= drop_fraction <= 1")
    if age_offset_days == noise_km == drop_fraction == 0:
        return catalog
    ids = np.array([o.norad_id for o in catalog.objects], dtype=np.int64)
    top = int(ids.max()) + 1 if len(ids) else 1
    rng = np.random.default_rng(seed)
    u = rng.random(top)[ids]  # one uniform draw per NORAD ID
    noise = rng.standard_normal((top, 3))[ids] * noise_km
    objects = []
    for obj, ui, ni in zip(catalog.objects, u, noise):
        is_asset = obj.norad_id == asset_id
        if ui < drop_fraction and not is_asset:
            continue
        o = obj.model_copy()
        o._age_offset_days = obj._age_offset_days + age_offset_days
        if not is_asset and noise_km > 0:
            o._offset_km = tuple(float(x) for x in offset_km(obj) + ni)
            o._noise_km = float(np.hypot(obj._noise_km, noise_km))
        objects.append(o)
    dropped = len(catalog.objects) - len(objects)
    notes = (f"{catalog.notes or ''} Degraded for the robustness lab (seed {seed}): TLE ages +{age_offset_days:g} d, "
             f"position noise {noise_km:g} km (1-sigma per axis) on secondaries, {dropped} of "
             f"{len(catalog.objects)} objects dropped ({drop_fraction:g}).").strip()
    out = catalog.model_copy(update={"objects": objects, "count": len(objects), "notes": notes})
    a, n, d = catalog._degradation
    out._degradation = (a + age_offset_days, float(np.hypot(n, noise_km)), d + drop_fraction - d * drop_fraction)
    return out
