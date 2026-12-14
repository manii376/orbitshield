import json
import re


def ms_times(obj):
    """Contract-example JSON with whole-second times rewritten to the 3-decimal output form (Section 8.1)."""
    return json.loads(re.sub(r'(T\d{2}:\d{2}:\d{2})Z"', r'\1.000Z"', json.dumps(obj)))


import pytest

from orbitshield import config


@pytest.fixture(autouse=True)
def iss_is_the_asset(monkeypatch):
    """The TLE fixtures are built around the ISS; keep tests independent of ASSET_NORAD_ID in the local .env."""
    monkeypatch.setattr(config, "ASSET_NORAD_ID", 25544)
