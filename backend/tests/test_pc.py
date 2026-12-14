"""M3.3-M3.4 collision probability: NASA CARA Foster test cases, Monte Carlo, encounter plane, score, level.

The CARA cases in fixtures/cara_pc2d_foster.json are ported from NASA's CARA_Analysis_Tools
(github.com/nasa/CARA_Analysis_Tools, Pc2D_Foster_UnitTest.m: testCircularHBR and the 11 Alfano 2009
cases of testAlfano), released by NASA under the NASA Open Source Agreement. Tolerance is CARA's RelTol.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from orbitshield.models import RiskLevel
from orbitshield.risk.assess import risk_level, risk_score
from orbitshield.risk.pc import ellipse, encounter_plane, foster_pc, mc_samples, pc2d_foster, pc_monte_carlo

CARA = json.loads((Path(__file__).parent / "fixtures" / "cara_pc2d_foster.json").read_text(encoding="utf-8"))


def _args(c):
    return c["r1"], c["v1"], c["cov1"], c["r2"], c["v2"], c["cov2"], c["hbr"]


@pytest.mark.parametrize("case", CARA["cases"], ids=lambda c: c["name"][:24])
def test_cara_foster_cases(case):
    assert pc2d_foster(*_args(case)) == pytest.approx(case["expected_pc"], rel=case["rel_tol"])


def test_cara_case_count():
    assert len(CARA["cases"]) == 12


@pytest.mark.parametrize("case", CARA["cases"], ids=lambda c: c["name"][:24])
def test_monte_carlo_agrees_with_foster(case):
    plane = encounter_plane(*_args(case)[:6])
    pc = foster_pc(plane.miss, plane.cov, case["hbr"])
    n = mc_samples(pc)
    mc = pc_monte_carlo(plane.miss, plane.cov, case["hbr"], n, seed=7)
    assert mc.samples == n and mc.hits == round(mc.pc * n)
    assert abs(mc.pc - pc) < 5 * np.sqrt(pc * (1 - pc) / n)  # 5 binomial standard errors
    assert mc.ci95[0] < mc.pc < mc.ci95[1]


def test_mc_samples_adapt_to_pc():
    assert mc_samples(0.1) == 100_000  # floor
    assert mc_samples(1e-5) == 10_000_000  # 100 / Pc: about 100 expected hits
    assert mc_samples(1e-8) == 20_000_000 and mc_samples(0.0) == 20_000_000  # cap


def test_mc_batches_and_interval():
    miss, cov = np.array([0.0, 0.0]), np.eye(2)
    one = pc_monte_carlo(miss, cov, 0.5, 300_000, seed=1, batch=300_000)
    split = pc_monte_carlo(miss, cov, 0.5, 300_000, seed=1, batch=70_000)
    exact = 1 - np.exp(-0.125)
    assert one.samples == split.samples == 300_000
    for mc in (one, split):
        assert mc.ci95[0] < exact < mc.ci95[1]
    none = pc_monte_carlo(np.array([50.0, 0.0]), cov * 0.01, 0.02, 100_000)
    assert none.hits == 0 and none.ci95[0] == 0.0 and 0 < none.ci95[1] < 4e-5  # 3.7 / N "rule of three"


def rotated(sig_major, sig_minor, angle_deg):
    t = np.radians(angle_deg)
    rot = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    return rot @ np.diag([sig_major ** 2, sig_minor ** 2]) @ rot.T


def test_contract_example_planes_are_consistent():
    # contracts/examples/conjunctions.json: Pc 2.4e-4 and 3.0e-6 from the listed encounter planes
    # (contract v2: miss along x, miss_z 0)
    assert foster_pc([0.42, 0.0], rotated(1.2, 0.068, 20.4), 0.02) == pytest.approx(2.4e-4, rel=0.05)
    assert foster_pc([0.25, 0.0], rotated(20.0, 3.3, 20.0), 0.02) == pytest.approx(3.0e-6, rel=0.05)


def test_ellipse_round_trip():
    assert ellipse(rotated(1.2, 0.068, 5.0)) == pytest.approx((1.2, 0.068, 5.0))
    assert ellipse(rotated(2.0, 1.0, -60.0)) == pytest.approx((2.0, 1.0, -60.0))
    assert ellipse(rotated(2.0, 1.0, 120.0)) == pytest.approx((2.0, 1.0, -60.0))  # an axis: 120° == -60°


def test_encounter_plane_puts_miss_on_x():
    r1, v1 = np.array([7000.0, 0, 0]), np.array([0, 7.5, 0])
    r2, v2 = r1 + [0.3, 0.4, 0.4], np.array([0, 0, 7.5])  # offset ⟂ relative velocity (0, -7.5, 7.5)
    p = encounter_plane(r1, v1, np.eye(3), r2, v2, np.eye(3))
    assert p.miss == pytest.approx([np.sqrt(0.09 + 0.32), 0.0], abs=1e-12)
    assert np.allclose(p.frame @ p.frame.T, np.eye(3))
    assert np.allclose(p.cov, 2 * np.eye(2))


def test_foster_limits():
    assert foster_pc([0.0, 0.0], np.eye(2) * 1e-6, 0.02) == pytest.approx(1.0)  # tiny cloud inside the body
    assert foster_pc([50.0, 0.0], np.eye(2) * 0.01, 0.02) == 0.0
    # centred circular Gaussian: Pc = 1 - exp(-R²/2σ²)
    assert foster_pc([0.0, 0.0], np.eye(2), 0.5) == pytest.approx(1 - np.exp(-0.125), rel=1e-9)
    # far tail stays accurate in relative terms (no cancellation)
    far = foster_pc([0.0, 8.0], np.eye(2), 0.02)
    assert far == pytest.approx(np.pi * 0.02 ** 2 * np.exp(-32) / (2 * np.pi), rel=1e-3)


def test_risk_score_matches_contract_examples():
    assert risk_score(2.4e-4, 40.6) == 74
    assert risk_score(3.0e-6, 95.0) == 42
    assert risk_score(0.0, 200.0) == 0 and risk_score(1.0, 0.0) == 100


@pytest.mark.parametrize("pc,hours,level", [
    (None, 5, RiskLevel.UNASSESSED), (1e-4, 23.9, RiskLevel.CRITICAL), (1e-4, 24, RiskLevel.HIGH),
    (9.9e-5, 1, RiskLevel.MEDIUM), (1e-6, 1, RiskLevel.MEDIUM), (9.9e-7, 1, RiskLevel.LOW), (0.0, 1, RiskLevel.LOW),
])
def test_risk_levels(pc, hours, level):
    assert risk_level(pc, hours) == level
