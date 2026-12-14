"""M4.2 Delta method: the effect of an impulsive burn on an SGP4 trajectory (PROJECT_CONTEXT.md 5.3).

SGP4 cannot take a Δv. So the asset's state at burn time is propagated numerically (two-body + J2,
scipy solve_ivp) twice, with and without the Δv, and the difference δ(t) is added to the SGP4
trajectory: x_burned(t) = x_sgp4(t) + δ(t). Both runs are integrated together as one system, so
they take the same steps and the difference carries almost no integration noise.

For the burn search, δ is linear in Δv for these small burns: δ(t) = Φ(t, t_b) · [0; Δv], with Φ
the state-transition matrix. Φ(t, t0) is computed once by central finite differences (13 trajectories
in one integration) and Φ(t, t_b) = Φ(t, t0) · Φ(t_b, t0)^-1 serves every burn time. The chosen
burn is always re-checked with the full non-linear delta method.
"""

import numpy as np
from scipy.integrate import solve_ivp

MU = 398600.4418  # km³/s², Earth (WGS-84 / EGM96 value)
RE = 6378.137  # km
J2 = 1.08262668e-3
RTOL, ATOL = 1e-11, 1e-10  # km, km/s


def accel(r: np.ndarray) -> np.ndarray:
    """Two-body + J2 acceleration (km/s²) for positions r (..., 3) km in an Earth-centred equatorial frame."""
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    r2 = x * x + y * y + z * z
    rn = np.sqrt(r2)
    k = 1.5 * J2 * MU * RE * RE / (r2 * r2 * rn)
    zz = 5.0 * z * z / r2
    return np.stack([-MU * x / (r2 * rn) + k * x * (zz - 1.0),
                     -MU * y / (r2 * rn) + k * y * (zz - 1.0),
                     -MU * z / (r2 * rn) + k * z * (zz - 3.0)], axis=-1)


def _rhs(_t, y):
    """d/dt of the stacked states: same maths as accel(), with few temporaries (M5.3: the integrator calls
    this ~10^5 times per plan, so numpy call overhead dominated). a_x,y = r_x,y · f, a_z = r_z · (f - 2k)
    with f = -MU / r³ + k (5 z² / r² - 1)."""
    s = y.reshape(-1, 6)
    out = np.empty_like(s)
    out[:, :3] = s[:, 3:]
    x, yy, z = s[:, 0], s[:, 1], s[:, 2]
    r2 = x * x + yy * yy + z * z
    r3 = r2 * np.sqrt(r2)
    k = (1.5 * J2 * MU * RE * RE) / (r2 * r3)
    f = k * (5.0 * z * z / r2 - 1.0) - MU / r3
    out[:, 3] = x * f
    out[:, 4] = yy * f
    out[:, 5] = z * (f - 2.0 * k)
    return out.ravel()


def propagate(states0: np.ndarray, t_eval: np.ndarray) -> np.ndarray:
    """Propagate states (n, 6) [km, km/s] together; returns (len(t_eval), n, 6) at t_eval (s, >= 0, sorted)."""
    states0 = np.atleast_2d(np.asarray(states0, float))
    t_eval = np.asarray(t_eval, float)
    if t_eval[-1] <= 0:
        return np.repeat(states0[None], len(t_eval), axis=0)
    sol = solve_ivp(_rhs, (0.0, t_eval[-1]), states0.ravel(), method="DOP853", t_eval=t_eval, rtol=RTOL, atol=ATOL)
    if not sol.success:
        raise RuntimeError(f"orbit propagation failed: {sol.message}")
    return sol.y.T.reshape(len(t_eval), -1, 6)


def delta(r0, v0, dv, t_eval) -> np.ndarray:
    """δ(t) (len(t_eval), 6) of the state caused by adding dv (km/s, same frame) at t = 0."""
    x0 = np.concatenate([r0, v0])
    x1 = x0 + np.concatenate([np.zeros(3), dv])
    out = propagate(np.stack([x0, x1]), t_eval)
    return out[:, 1] - out[:, 0]


def stm(r0, v0, t_eval, eps_r: float = 1e-3, eps_v: float = 1e-6) -> tuple[np.ndarray, np.ndarray]:
    """Nominal states (T, 6) and Φ(t, 0) (T, 6, 6) by central differences around the nominal trajectory."""
    x0 = np.concatenate([r0, v0])
    eps = np.array([eps_r] * 3 + [eps_v] * 3)
    pert = np.concatenate([x0[None], x0 + np.diag(eps), x0 - np.diag(eps)])
    out = propagate(pert, t_eval)
    phi = (out[:, 1:7] - out[:, 7:13]) / (2 * eps)[None, :, None]  # (T, column j, state)
    return out[:, 0], np.transpose(phi, (0, 2, 1))
