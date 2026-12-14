"""M4.1 Template briefings: plain-English sentences filled from the numbers (PROJECT_CONTEXT.md 5.3).

Style follows the contract examples (Section 8.3.2 and 8.3.3). No language model: the template is
the whole briefing.
"""

from datetime import datetime

from orbitshield import config

DIRECTION_WORDS = {  # (direction, sign of Δv) -> how an operator says it
    ("in-track", 1): "prograde in-track", ("in-track", -1): "retrograde in-track",
    ("radial", 1): "outward radial", ("radial", -1): "inward radial",
    ("cross-track", 1): "cross-track (orbit-normal)", ("cross-track", -1): "cross-track (anti-normal)",
}


def fmt_pc(pc: float) -> str:
    """2.4e-4 style (no zero-padded exponent), as in the contract examples."""
    return f"{pc:.1e}".replace("e-0", "e-").replace("e+0", "e+")


def one_in_n(pc: float) -> str:
    """'about 1 in 4,200' (2 significant figures); 'below 1 in 10 billion' under 1e-10."""
    if pc < 1e-10:
        return "below 1 in 10 billion"
    n = 1.0 / pc
    n = float(f"{n:.2g}") if n >= 10 else round(n, 1)
    return f"about 1 in {n:,.0f}" if n >= 10 else f"about 1 in {n:g}"


def fmt_time(t: datetime, year: bool = False) -> str:
    """'04:35 UTC on 16 Dec 2026' (year optional)."""
    return f"{t:%H:%M} UTC on {t.day} {t:%b}" + (f" {t.year}" if year else "")


def burn_words(direction: str, delta_v_ms: float) -> str:
    return f"{abs(delta_v_ms):.3g} m/s {DIRECTION_WORDS[(direction, 1 if delta_v_ms >= 0 else -1)]} burn"


def conjunction_briefing(level: str, secondary: str, primary: str, miss_km: float, tca: datetime,
                         hours_to_tca: float, pc: float, confidence: float, plan_summary: str | None = None) -> str:
    """Risk line, probability as '1 in N', one action line, and a low-confidence warning when needed."""
    text = (f"{level} risk: {secondary} passes {miss_km:.2f} km from {primary} at {fmt_time(tca, year=True)}, "
            f"in {hours_to_tca:.1f} h. ")
    if pc < 1e-10:
        text += "Collision probability is below 1 in 10 billion."
    else:
        text += f"Collision probability {fmt_pc(pc)} ({one_in_n(pc)})"
        text += f", above the {fmt_pc(config.PC_MANEUVER_TRIGGER)} threshold." if pc >= config.PC_MANEUVER_TRIGGER else "."
    if pc >= config.PC_MANEUVER_TRIGGER:
        text += f" Burn recommended: {plan_summary}." if plan_summary else " Burn recommended: open the manoeuvre planner."
    elif pc >= config.RISK_MEDIUM_PC:
        text += " Monitor; an optional burn is available."
    else:
        text += " No action needed."
    if confidence < config.CONFIDENCE_LOW:
        text += f" Confidence is low ({confidence:.2f}): wait for fresher tracking data before deciding."
    return text
