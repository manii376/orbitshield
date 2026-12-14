"""M4.1 confidence formula (re-scaled in M-010) and briefing templates. No network."""

import math
from datetime import datetime, timezone

import numpy as np
import pytest

from orbitshield.briefing.templates import burn_words, conjunction_briefing, fmt_pc, one_in_n
from orbitshield.risk.assess import confidence, half_confidence_sigma_km
from orbitshield.uncertainty.model import sigmas

TCA = datetime(2026, 12, 16, 4, 35, 12, tzinfo=timezone.utc)


def pair_conf(age1, age2, perigee=500.0):
    """Confidence for two TLEs of these ages at TCA, from the calibrated in-track sigmas."""
    return confidence(math.hypot(sigmas(age1, perigee)[0][1], sigmas(age2, perigee)[0][1]))


def test_confidence_bounded_and_perfect_data_is_one():
    assert confidence(0.0) == 1.0 and confidence(-1.0) == 1.0
    for s in np.random.default_rng(0).uniform(0, 1000, 500):
        assert 0 < confidence(s) <= 1


def test_confidence_falls_with_sigma_and_either_age():
    assert all(np.diff([confidence(s) for s in [0.1, 1, 5, 20, 80, 500]]) < 0)
    ages = [0, 0.5, 1, 3, 7, 14]
    for perigee in (500.0, 700.0):  # both calibration regimes
        assert all(np.diff([pair_conf(a, 1.0, perigee) for a in ages]) < 0)  # primary older
        assert all(np.diff([pair_conf(1.0, a, perigee) for a in ages]) < 0)  # secondary older
    assert confidence(half_confidence_sigma_km()) == pytest.approx(0.5)


def test_confidence_scale_targets():
    """M-010 targets (low regime, Cartosat-3's): < 1 day -> >= 0.7, ~3 days -> ~0.5, 7+ days -> <= 0.25."""
    assert pair_conf(0.5, 0.5) >= 0.7 and pair_conf(1.0, 1.0) >= 0.7
    assert pair_conf(3.0, 3.0) == pytest.approx(0.5, abs=0.01)
    assert pair_conf(7.0, 7.0) <= 0.25 and pair_conf(10.0, 10.0) <= 0.25
    assert pair_conf(7.0, 7.0, perigee=700.0) > pair_conf(7.0, 7.0)  # higher orbits keep accuracy longer


@pytest.mark.parametrize("pc,text", [
    (2.4e-4, "about 1 in 4,200"), (3.0e-6, "about 1 in 330,000"), (0.5, "about 1 in 2"),
    (1.2e-10, "about 1 in 8,300,000,000"), (9.9e-11, "below 1 in 10 billion"), (0.0, "below 1 in 10 billion"),
])
def test_one_in_n(pc, text):
    assert one_in_n(pc) == text


def test_fmt_pc_and_burn_words():
    assert fmt_pc(2.4e-4) == "2.4e-4" and fmt_pc(3.1e-7) == "3.1e-7" and fmt_pc(1e-12) == "1.0e-12"
    assert burn_words("in-track", 0.042) == "0.042 m/s prograde in-track burn"
    assert burn_words("radial", -0.1) == "0.1 m/s inward radial burn"


def brief(pc, conf=0.8, plan=None):
    return conjunction_briefing("HIGH", "COSMOS 2251 DEB", "CARTOSAT 3", 0.42, TCA, 40.6, pc, conf, plan)


def test_briefing_matches_contract_style():
    text = brief(2.4e-4, plan="0.042 m/s prograde in-track burn at 10:05 UTC on 15 Dec; probability falls to 3.1e-7")
    assert text == ("HIGH risk: COSMOS 2251 DEB passes 0.42 km from CARTOSAT 3 at 04:35 UTC on 16 Dec 2026, in 40.6 h. "
                    "Collision probability 2.4e-4 (about 1 in 4,200), above the 1.0e-4 threshold. Burn recommended: "
                    "0.042 m/s prograde in-track burn at 10:05 UTC on 15 Dec; probability falls to 3.1e-7.")


@pytest.mark.parametrize("pc,action", [
    (2e-4, "Burn recommended: open the manoeuvre planner."),
    (1e-4, "Burn recommended"),
    (3e-6, "Monitor; an optional burn is available."),
    (1e-6, "Monitor; an optional burn is available."),
    (9e-7, "No action needed."),
    (1e-12, "No action needed."),
])
def test_briefing_action_lines(pc, action):
    text = brief(pc)
    assert action in text and "Confidence is low" not in text
    assert ("below 1 in 10 billion" in text) == (pc < 1e-10)


def test_briefing_low_confidence():
    assert brief(3e-6, conf=0.31).endswith("Confidence is low (0.31): wait for fresher tracking data before deciding.")
    assert "Confidence is low" not in brief(3e-6, conf=0.4)
