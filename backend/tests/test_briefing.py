"""M4.1 confidence formula and briefing templates. No network."""

from datetime import datetime, timezone

import numpy as np
import pytest

from orbitshield.briefing.templates import burn_words, conjunction_briefing, fmt_pc, one_in_n
from orbitshield.risk.assess import confidence

TCA = datetime(2026, 12, 16, 4, 35, 12, tzinfo=timezone.utc)


def test_confidence_bounded_and_perfect_data_is_one():
    assert confidence(0, 0, 0.0, 1.0) == 1.0
    rng = np.random.default_rng(0)
    for a1, a2, s, m in rng.uniform([-2, -2, 0, 0], [30, 30, 500, 10], (500, 4)):
        assert 0 < confidence(a1, a2, s, m) <= 1


def test_confidence_falls_with_either_age_and_with_sigma():
    ages = [0, 0.5, 1, 3, 7, 14]
    assert all(np.diff([confidence(a, 1.0, 2.0, 1.0) for a in ages]) < 0)  # primary older
    assert all(np.diff([confidence(1.0, a, 2.0, 1.0) for a in ages]) < 0)  # secondary older
    assert all(np.diff([confidence(1, 1, s, 1.0) for s in [0.1, 1, 5, 20, 80]]) < 0)  # wider in-track sigma
    assert all(np.diff([confidence(1, 1, 5.0, m) for m in [5, 2, 1, 0.3]]) < 0)  # same sigma, smaller miss
    assert confidence(-3, 0, 1, 1) == confidence(0, 0, 1, 1)  # negative ages count as 0
    assert confidence(5, 5, 0, 1) == pytest.approx(0.5)  # ages summing to 10 d halve it
    assert confidence(0, 0, 20, 1) == pytest.approx(0.5)  # in-track sigma 20 × miss halves it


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
