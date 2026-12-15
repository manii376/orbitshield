// Side-panel rendering: alert list, encounter facts, manoeuvre plan. Pure DOM, no network.

const LEVEL_ORDER = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3, UNASSESSED: 4 };
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** Pc as "2.4e-4 (1 in 4,200)"; null = not assessed; below 1e-10 shown as a floor. */
export function fmtPc(pc) {
  if (pc == null) return "not assessed";
  if (pc === 0) return "0";
  if (pc < 1e-10) return "< 1e-10 (below 1 in 10 billion)";
  const n = 1 / pc;
  const round = Number(n.toPrecision(2));
  return `${pc.toExponential(1)} (1 in ${round.toLocaleString("en-US")})`;
}

export const fmtTime = (iso) => new Date(iso).toISOString().replace("T", " ").replace(/\.\d+Z$/, " UTC");
const fmtDv = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(4)} m/s`;

/** Highest risk first: level, then risk_score, then Pc, then soonest TCA. null values sort last. */
export function sortByRisk(list) {
  return [...list].sort((a, b) =>
    (LEVEL_ORDER[a.risk_level] ?? 9) - (LEVEL_ORDER[b.risk_level] ?? 9)
    || (b.risk_score ?? -1) - (a.risk_score ?? -1)
    || (b.pc ?? -1) - (a.pc ?? -1)
    || a.hours_to_tca - b.hours_to_tca);
}

export function renderAlerts(list, onSelect) {
  const ol = $("alerts");
  ol.innerHTML = "";
  $("alert-count").textContent = `(${list.length})`;
  if (!list.length) ol.innerHTML = '<li class="muted">No close approaches in this window.</li>';
  for (const c of sortByRisk(list)) {
    const li = document.createElement("li");
    li.className = `alert ${c.risk_level}`;
    li.tabIndex = 0;
    li.dataset.id = c.id;
    li.innerHTML = `
      <div class="row"><span class="name">${esc(c.secondary.name)} <span class="muted">#${c.secondary.norad_id}</span></span>
        <span class="level ${c.risk_level}">${c.risk_level}</span></div>
      <div class="row small"><span>TCA ${fmtTime(c.tca_utc)} (${c.hours_to_tca.toFixed(1)} h)</span>
        <span>${c.miss_distance_km.toFixed(2)} km</span></div>
      <div class="small muted">Pc ${fmtPc(c.pc)}${c.confidence == null ? "" : ` · confidence ${c.confidence.toFixed(2)}`}</div>`;
    const select = () => {
      ol.querySelectorAll(".selected").forEach((e) => e.classList.remove("selected"));
      li.classList.add("selected");
      onSelect(c);
    };
    li.addEventListener("click", select);
    li.addEventListener("keydown", (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), select()));
    ol.appendChild(li);
  }
}

const facts = (el, rows) => { el.innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join(""); };

export function renderDetail(c) {
  $("detail").hidden = false;
  $("briefing").textContent = c.briefing || "No briefing yet.";
  facts($("facts"), [
    ["Objects", `${esc(c.primary.name)} vs ${esc(c.secondary.name)} (${c.secondary.object_type})`],
    ["TCA", `${fmtTime(c.tca_utc)}, in ${c.hours_to_tca.toFixed(1)} h`],
    ["Miss distance", `${c.miss_distance_km.toFixed(3)} km at ${c.relative_speed_kms.toFixed(1)} km/s`],
    ["Pc", `${fmtPc(c.pc)}${c.pc_mc == null ? "" : `, Monte Carlo ${c.pc_mc.toExponential(1)}`}`],
    ["Risk", `${c.risk_level}${c.risk_score == null ? "" : ` (score ${c.risk_score})`}`],
    ["Confidence", c.confidence == null ? "n/a" : c.confidence.toFixed(2)],
    ["TLE ages", `${c.primary.tle_age_days.toFixed(1)} d / ${c.secondary.tle_age_days.toFixed(1)} d`],
  ]);
}

export function setManeuverStatus(text) {
  $("maneuver").hidden = false;
  $("maneuver-status").textContent = text;
  $("maneuver-body").hidden = true;
}

/** The plan: recommended burn, return burn, and the re-screen badge. */
export function renderPlan(plan, conjunction) {
  $("maneuver").hidden = false;
  $("maneuver-status").textContent = "";
  $("maneuver-body").hidden = false;
  const r = plan.recommended;
  // The planner rejects burns that create new HIGH-risk events; after the burn, secondary_conjunctions lists every
  // close approach. "New" = a HIGH/CRITICAL one other than the event being avoided.
  const risky = plan.secondary_conjunctions.filter((s) =>
    (s.risk_level === "HIGH" || s.risk_level === "CRITICAL") && s.secondary.norad_id !== conjunction.secondary.norad_id);
  const badge = $("badge");
  badge.className = `badge ${risky.length ? "warn" : "ok"}`;
  badge.textContent = `${risky.length ? "⚠" : "✓"} ${risky.length} new high-risk conjunctions after the burn`
    + ` (${plan.secondary_conjunctions.length} close approaches re-screened)`;
  facts($("burn"), [
    ["Burn", `${fmtTime(r.burn_time_utc)}, ${r.hours_before_tca.toFixed(1)} h before TCA`],
    ["Direction, Δv", `${r.direction}, ${fmtDv(r.delta_v_ms)}`],
    ["Pc", `${fmtPc(plan.pc_before)} → <b>${fmtPc(r.pc_after)}</b>`],
    ["Miss", `${conjunction.miss_distance_km.toFixed(2)} → <b>${r.miss_distance_after_km.toFixed(2)} km</b>`],
    ["Return burn", `${fmtDv(plan.return_burn.delta_v_ms)} at ${fmtTime(plan.return_burn.burn_time_utc)}`],
    ["Total Δv", `${plan.total_delta_v_ms.toFixed(4)} m/s`],
    ["Altitude change", `${plan.constraints.altitude_change_km.toFixed(2)} km (limit ${plan.constraints.max_altitude_change_km} km)`],
  ]);
  $("plan-briefing").textContent = plan.briefing;
}
