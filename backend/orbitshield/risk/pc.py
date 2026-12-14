"""M3.3 Collision probability: encounter plane, Foster 2D Pc and a Monte Carlo cross-check.

Short encounters (two objects pass each other in a fraction of a second at km/s) are treated
as straight-line relative motion. Then only the relative position perpendicular to the relative
velocity matters: project it, and the combined position covariance of both objects, onto that
2D "encounter plane". The collision probability is the 2D Gaussian's mass inside the hard-body
circle (radius HBR) around the origin (Foster's method).

Encounter frame (same as NASA CARA's Pc2D_Foster): y along the relative velocity, z along
r × v (relative), x = y × z, which points along the miss vector. So the miss lies on x and
miss_z is 0.
"""

from dataclasses import dataclass

import numpy as np
from scipy.integrate import quad
from scipy.special import log_ndtr
from scipy.stats import beta

from orbitshield import config


@dataclass
class Plane:
    miss: np.ndarray  # (2,) relative position in the plane (x, z), km
    cov: np.ndarray  # (2, 2) combined covariance in the plane, km²
    frame: np.ndarray  # (3, 3) rows x, y, z in the input frame


def encounter_plane(r1, v1, cov1, r2, v2, cov2) -> Plane:
    """Project the relative position r2 - r1 and the summed 3×3 position covariances onto the plane ⟂ v2 - v1."""
    r = np.asarray(r2, float) - np.asarray(r1, float)
    v = np.asarray(v2, float) - np.asarray(v1, float)
    y = v / np.linalg.norm(v)
    z = np.cross(r, v)
    z /= np.linalg.norm(z)
    frame = np.array([np.cross(y, z), y, z])
    xz = frame[[0, 2]]
    cov = np.asarray(cov1, float)[:3, :3] + np.asarray(cov2, float)[:3, :3]
    return Plane(xz @ r, xz @ cov @ xz.T, frame)


def ellipse(cov2: np.ndarray) -> tuple[float, float, float]:
    """1-sigma ellipse of a 2×2 covariance: (sigma_major, sigma_minor, angle of the major axis from x toward z, deg)."""
    vals, vecs = np.linalg.eigh(cov2)
    major = vecs[:, 1]
    angle = np.degrees(np.arctan2(major[1], major[0]))
    angle = (angle + 90.0) % 180.0 - 90.0  # an axis, not a direction: keep it in [-90, 90)
    return float(np.sqrt(max(vals[1], 0.0))), float(np.sqrt(max(vals[0], 0.0))), float(angle)


def _band_prob(lo: np.ndarray | float, hi: np.ndarray | float) -> float:
    """P(lo < N(0,1) < hi) without cancellation in the far tail (computed on the negative side)."""
    a, b = (-hi, -lo) if lo + hi > 0 else (lo, hi)
    la, lb = log_ndtr(a), log_ndtr(b)
    return float(np.exp(lb) * -np.expm1(la - lb))


def foster_pc(miss: np.ndarray, cov2: np.ndarray, hbr: float) -> float:
    """Mass of the 2D Gaussian N(miss, cov2) inside the circle of radius hbr at the origin.

    In the covariance's principal axes, the integral over the narrow axis is an exact normal
    probability, so only a 1D integral over the wide axis is left: x = hbr·sin θ (smooth at the
    circle's edges), half-chord hbr·cos θ. Eigenvalues are clipped at (1e-4·hbr)², as CARA does,
    so a near-singular covariance still gives a finite answer.
    """
    vals, vecs = np.linalg.eigh(np.asarray(cov2, float))
    vals = np.maximum(vals, (1e-4 * hbr) ** 2)
    m = vecs.T @ np.asarray(miss, float)
    s_in, s_out = np.sqrt(vals)  # eigh sorts ascending: inner (narrow) axis first
    m_in, m_out = m

    def integrand(theta: float) -> float:
        x, half = hbr * np.sin(theta), hbr * np.cos(theta)
        density = np.exp(-0.5 * ((x - m_out) / s_out) ** 2) / (np.sqrt(2 * np.pi) * s_out)
        return density * _band_prob((-half - m_in) / s_in, (half - m_in) / s_in) * hbr * np.cos(theta)

    points = [float(np.arcsin(m_out / hbr))] if abs(m_out) < hbr else None
    pc, _ = quad(integrand, -np.pi / 2, np.pi / 2, points=points, epsabs=0.0, epsrel=1e-10, limit=200)
    return float(min(max(pc, 0.0), 1.0))


def pc2d_foster(r1, v1, cov1, r2, v2, cov2, hbr: float) -> float:
    """Foster 2D Pc from both objects' states and 3×3 position covariances at TCA (any consistent units)."""
    plane = encounter_plane(r1, v1, cov1, r2, v2, cov2)
    return foster_pc(plane.miss, plane.cov, hbr)


@dataclass
class MonteCarlo:
    pc: float  # hits / samples
    hits: int
    samples: int
    ci95: tuple[float, float]  # Clopper-Pearson (exact binomial) 95% interval


def mc_samples(pc: float) -> int:
    """N = clamp(TARGET_HITS / Pc, MIN, MAX): about 100 expected hits, so ~10% statistical error."""
    n = config.MONTE_CARLO_TARGET_HITS / pc if pc > 0 else np.inf
    return int(min(max(n, config.MONTE_CARLO_SAMPLES), config.MONTE_CARLO_MAX_SAMPLES))


def pc_monte_carlo(miss: np.ndarray, cov2: np.ndarray, hbr: float, samples: int, seed: int = 0,
                   batch: int = config.MONTE_CARLO_BATCH) -> MonteCarlo:
    """Cross-check of Foster: draw relative positions in the encounter plane from N(miss, cov2), in
    batches, and count those inside the hard-body circle. Same straight-line assumption as Foster,
    but no numerical integration, so it checks the integral and the plane geometry."""
    vals, vecs = np.linalg.eigh(np.asarray(cov2, float))
    scale = vecs * np.sqrt(np.maximum(vals, (1e-4 * hbr) ** 2))  # x = miss + scale @ z, z ~ N(0, I)
    rng, hits, done = np.random.default_rng(seed), 0, 0
    while done < samples:
        n = min(batch, samples - done)
        p = rng.standard_normal((n, 2)) @ scale.T + np.asarray(miss, float)
        hits += int(np.count_nonzero(np.einsum("ij,ij->i", p, p) <= hbr * hbr))
        done += n
    lo = float(beta.ppf(0.025, hits, samples - hits + 1)) if hits else 0.0
    hi = float(beta.ppf(0.975, hits + 1, samples - hits)) if hits < samples else 1.0
    return MonteCarlo(hits / samples, hits, samples, (lo, hi))
