"""Vectorised SGP4 propagation (PROJECT_CONTEXT.md Section 5.3, Propagation).

SGP4 turns a TLE into position and velocity at any time, in the TEME frame (an Earth-centred
inertial frame tied to the "true equator, mean equinox" of date). The frontend and screening
need Earth-fixed coordinates (ITRF/ECEF), so each time step is rotated with Skyfield's TEME
and ITRS frames. The rotation depends only on time, so it is computed once per time step and
applied to every object.

Memory: 25k objects x 10,080 steps (7 days at 60 s) x 3 x 8 bytes is about 6 GB per array, so
the full catalog is processed chunk by chunk (`iter_chunks`); `propagate` returns one array
and is meant for subsets (e.g. screening candidates).
"""

import logging
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import cache

import numpy as np
from sgp4.api import SGP4_ERRORS, Satrec, SatrecArray
from skyfield.api import load
from skyfield.constants import ANGVEL
from skyfield.framelib import itrs
from skyfield.functions import T, mxm
from skyfield.sgp4lib import TEME

from orbitshield import config
from orbitshield.models import CatalogObject

log = logging.getLogger(__name__)

INIT_ERROR = -1  # our code for a TLE that sgp4 could not even initialise
ERROR_MESSAGES = {INIT_ERROR: "TLE could not be initialised", **SGP4_ERRORS}

_UNIX_EPOCH_JD = 2440587.5


@dataclass
class Ephemeris:
    """Positions (km) and velocities (km/s) of N objects at T times; NaN where SGP4 failed."""

    norad_ids: np.ndarray  # (N,)
    times: np.ndarray  # (T,) datetime64[ms], UTC
    r_teme: np.ndarray  # (N, T, 3)
    v_teme: np.ndarray
    r_ecef: np.ndarray  # Earth-fixed ITRF
    v_ecef: np.ndarray
    error: np.ndarray  # (N, T) int8 SGP4 error code, 0 = ok

    @property
    def ok(self) -> np.ndarray:
        return self.error == 0

    def error_counts(self) -> dict[str, int]:
        """Objects with at least one failed step, by their first error message."""
        failed = ~self.ok.all(axis=1)
        first = self.error[failed][np.arange(failed.sum()), np.argmax(self.error[failed] != 0, axis=1)]
        return {ERROR_MESSAGES.get(int(code), str(code)): n for code, n in Counter(first.tolist()).items()}


def time_grid(start: datetime, days: float = config.PREDICTION_WINDOW_DAYS,
              step_s: float = config.COARSE_STEP_S) -> np.ndarray:
    """UTC times from start (inclusive) to start + days (inclusive) every step_s seconds."""
    t0 = np.datetime64(start.replace(tzinfo=None), "ms")
    n = int(round(days * 86400 / step_s)) + 1
    return t0 + (np.arange(n) * step_s * 1000).astype("timedelta64[ms]")


@cache
def _timescale():
    return load.timescale()  # uses Skyfield's built-in UT1/leap-second tables, no download


def julian(times: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """UTC Julian date split into whole and fraction, as sgp4 expects."""
    days = times.astype("datetime64[D]")
    fr = (times - days) / np.timedelta64(1, "D")
    return _UNIX_EPOCH_JD + days.astype(np.int64), fr


def teme_to_ecef_matrices(times: np.ndarray) -> np.ndarray:
    """(3, 3, T) rotations TEME -> ITRS: ITRS rotation times the inverse TEME rotation (both from GCRS)."""
    days = times.astype("datetime64[D]")
    secs = (times - days) / np.timedelta64(1, "s")
    ymd = days.astype(object)
    t = _timescale().utc([d.year for d in ymd], [d.month for d in ymd], [d.day for d in ymd], 0, 0, secs)
    return mxm(itrs.rotation_at(t), T(TEME.rotation_at(t)))


def satrecs(objects: Sequence[CatalogObject]) -> tuple[list[Satrec | None], np.ndarray]:
    """Satrec per object (None where it could not be built) and a mask of those failures."""
    sats, bad = [], np.zeros(len(objects), dtype=bool)
    for i, o in enumerate(objects):
        try:
            sats.append(Satrec.twoline2rv(o.tle_line1, o.tle_line2))
        except Exception:  # sgp4 flags bad TLEs via error codes; this guard only keeps one odd TLE from stopping the batch
            bad[i] = True
            sats.append(None)
    return sats, bad


def teme_states(sats: list, bad: np.ndarray, times: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """SGP4 in TEME only: r (N, T, 3) km, v (N, T, 3) km/s, error (N, T); NaN where SGP4 failed."""
    good = [s for s, b in zip(sats, bad) if not b]
    n, nt = len(sats), len(times)
    r = np.full((n, nt, 3), np.nan)
    v = np.full((n, nt, 3), np.nan)
    err = np.full((n, nt), INIT_ERROR, dtype=np.int8)
    if good:
        jd, fr = julian(times)
        e, rg, vg = SatrecArray(good).sgp4(jd, fr)
        r[~bad], v[~bad], err[~bad] = rg, vg, e
    failed = err != 0
    r[failed] = np.nan
    v[failed] = np.nan
    return r, v, err


def _propagate_block(sats: list, bad: np.ndarray, times: np.ndarray, rot: np.ndarray):
    """One chunk: SGP4 in TEME, then rotate to ECEF. Velocity adds the Earth-rotation term -ω × r."""
    r, v, err = teme_states(sats, bad, times)
    r_ecef = np.einsum("ijt,ntj->nti", rot, r)
    v_ecef = np.einsum("ijt,ntj->nti", rot, v)
    v_ecef[..., 0] += ANGVEL * r_ecef[..., 1]  # -ω × r with ω = (0, 0, ANGVEL) rad/s
    v_ecef[..., 1] -= ANGVEL * r_ecef[..., 0]
    return r, v, r_ecef, v_ecef, err


def iter_chunks(objects: Sequence[CatalogObject], times: np.ndarray,
                chunk_objects: int = 2000, chunk_times: int = 1440) -> Iterator[tuple[slice, slice, Ephemeris]]:
    """Yield (object slice, time slice, Ephemeris) blocks so memory stays bounded.

    Default block: 2000 objects x 1440 steps (1 day at 60 s), about 0.3 GB for all four arrays.
    """
    if not len(objects):
        return
    sats, bad = satrecs(objects)
    ids = np.array([o.norad_id for o in objects])
    for t0 in range(0, len(times), chunk_times):
        ts = slice(t0, t0 + chunk_times)
        rot = teme_to_ecef_matrices(times[ts])
        for o0 in range(0, len(objects), chunk_objects):
            os_ = slice(o0, o0 + chunk_objects)
            r, v, re, ve, err = _propagate_block(sats[os_], bad[os_], times[ts], rot)
            yield os_, ts, Ephemeris(ids[os_], times[ts], r, v, re, ve, err)


def propagate(objects: Sequence[CatalogObject], times: np.ndarray,
              chunk_objects: int = 2000, chunk_times: int = 1440) -> Ephemeris:
    """Propagate a subset of objects over times into one Ephemeris (computed in chunks).

    Size check: N x T x 4 arrays x 24 bytes; 1,000 objects x 1 day at 60 s is about 140 MB.
    """
    n, nt = len(objects), len(times)
    out = Ephemeris(np.array([o.norad_id for o in objects], dtype=np.int64), times,
                    *(np.empty((n, nt, 3)) for _ in range(4)), np.empty((n, nt), dtype=np.int8))
    for os_, ts, eph in iter_chunks(objects, times, chunk_objects, chunk_times):
        out.r_teme[os_, ts], out.v_teme[os_, ts] = eph.r_teme, eph.v_teme
        out.r_ecef[os_, ts], out.v_ecef[os_, ts] = eph.r_ecef, eph.v_ecef
        out.error[os_, ts] = eph.error
    counts = out.error_counts()
    if counts:
        log.warning("SGP4 failed for %d of %d objects: %s", sum(counts.values()), n, counts)
    return out
