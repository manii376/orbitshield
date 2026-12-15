// App wiring: load the catalog and alerts, switch scenarios, react to alert clicks.
import { api, MODE, ApiError } from "./api.js";
import { Globe, ecefKm } from "./globe.js";
import { encounterPlot, timelinePlot, tradeoffPlot } from "./charts.js";
import { renderAlerts, renderDetail, renderPlan, setManeuverStatus } from "./panels.js";

const cfg = window.ORBITSHIELD_CONFIG || {};
const $ = (id) => document.getElementById(id);
const status = (text) => { $("status").textContent = text; };
const TRAJECTORY_WINDOW_S = 3000; // draw ±50 min (about half an LEO orbit each side) around TCA
const HISTORICAL_DAYS = 30; // a scenario this far from the catalog time hides today's catalog (wrong era)

const state = { catalog: null, historical: false, assetId: null, scenario: null, selected: null, scenarios: [],
  degraded: false, baseline: null, view: 0 }; // view: bumped per load, so a slow older load cannot overwrite a newer one

if (!cfg.CESIUM_ION_TOKEN) {
  const b = $("banner");
  b.hidden = false;
  b.textContent = "No Cesium ion token in frontend/config.js (copy config.example.js): showing the built-in offline imagery.";
}
$("mode").textContent = MODE;
$("mode").addEventListener("click", () => {
  const url = new URL(location.href);
  url.searchParams.set("mode", MODE === "MOCK" ? "LIVE" : "MOCK");
  location.href = url;
});

const globe = new Globe("globe", cfg.CESIUM_ION_TOKEN);

async function loadCatalog(assetId) {
  status("Loading catalog…");
  const cat = await api.catalog(assetId);
  state.catalog = cat;
  state.assetId = cat.objects.find((o) => o.is_asset)?.norad_id ?? assetId;
  globe.setCatalog(cat.objects);
  status(`${cat.count.toLocaleString("en-US")} objects (${cat.source}, ${cat.generated_at})`);
}

function showConjunctions(list) {
  state.selected = null;
  $("detail").hidden = true;
  $("maneuver").hidden = true;
  globe.clearOverlays();
  renderAlerts(list.conjunctions, selectAlert);
}

async function loadLive(degradation = {}) {
  const view = ++state.view;
  state.scenario = null;
  state.historical = false;
  $("timeline").hidden = true;
  $("lab").hidden = MODE === "MOCK"; // the examples have no degraded variants
  globe.showCatalog(true);
  globe.setClock(new Date(state.catalog.generated_at), 7);
  $("alerts").innerHTML = '<li class="muted">Screening…</li>';
  const list = await api.conjunctions(state.assetId, (msg) => view === state.view && status(`Screening: ${msg}`), degradation);
  if (view !== state.view) return;
  state.degraded = Object.values(list.degradation).some((v) => v > 0);
  if (!state.degraded) state.baseline = list;
  status(`${list.conjunctions.length} close approaches to ${list.asset.name} over ${list.window.days} days (${list.source})`);
  $("lab-result").textContent = labSummary(list);
  showConjunctions(list);
}

/** Compare a (degraded) screen with the clean one: events found, events with Pc >= 1e-6, mean confidence. */
function labSummary(list) {
  const stats = (l) => {
    const conf = l.conjunctions.map((c) => c.confidence).filter((v) => v != null);
    return { n: l.conjunctions.length, pcs: l.conjunctions.filter((c) => (c.pc ?? 0) >= 1e-6).length,
      conf: conf.length ? conf.reduce((a, b) => a + b, 0) / conf.length : null };
  };
  const now = stats(list);
  const fmt = (s) => `${s.n} events, ${s.pcs} with Pc ≥ 1e-6, mean confidence ${s.conf?.toFixed(2) ?? "n/a"}`;
  if (!state.degraded || !state.baseline) return `Clean data: ${fmt(now)}.`;
  const d = list.degradation;
  return `+${d.age_offset_days} d age, ${d.noise_km} km noise, ${Math.round(d.drop_fraction * 100)}% dropped: ${fmt(now)}`
    + ` (clean: ${fmt(stats(state.baseline))}). Manoeuvre plans need clean data.`;
}

async function loadScenario(name) {
  const view = ++state.view;
  status(`Loading scenario ${name}…`);
  const detail = await api.scenario(name);
  if (view !== state.view) return;
  const s = detail.scenario;
  const asOf = new Date(s.as_of_utc);
  const historical = Math.abs(asOf - new Date(state.catalog.generated_at)) > HISTORICAL_DAYS * 86400000;
  if (!historical && s.asset_norad_id !== state.assetId) await loadCatalog(s.asset_norad_id);
  state.scenario = detail;
  state.historical = historical;
  globe.showCatalog(!historical);
  globe.setClock(asOf, detail.conjunctions.window.days);
  status(`${s.title}: ${s.description}${historical ? " (today's catalog hidden: different era)" : ""}`);
  $("lab").hidden = true;
  showConjunctions(detail.conjunctions);
  showTimeline(s).catch((e) => console.warn("timeline unavailable:", e.message));
}

const series = (title) => title.split(" (")[0]; // "Iridium 33 / Cosmos 2251 replay (T-1 day)" -> its series

/** Replay timeline (A5.1): every scenario of the same series, by analysis time, with its top event's Pc. */
async function showTimeline(s) {
  const runs = state.scenarios.filter((o) => o.asset_norad_id === s.asset_norad_id && series(o.title) === series(s.title));
  $("timeline").hidden = runs.length < 2;
  if (runs.length < 2) return;
  const details = await Promise.all(runs.map((o) => api.scenario(o.name)));
  const points = details.map((d) => ({
    name: d.scenario.name, asOf: new Date(d.scenario.as_of_utc),
    conjunction: [...d.conjunctions.conjunctions].sort((a, b) => (b.pc ?? -1) - (a.pc ?? -1))[0],
  })).sort((a, b) => a.asOf - b.asOf);
  timelinePlot($("timeline-plot"), points, s.name, (name) => {
    $("scenario").value = name;
    loadScenario(name).catch((err) => status(`Error: ${err.message}`));
  });
}

/** Closest-approach point (ECEF km): from the plan's pre-burn trajectory if there is one, else SGP4 of the asset. */
function tcaPoint(c, plan) {
  const t = new Date(c.tca_utc).getTime();
  if (plan?.trajectory_before?.length) {
    const best = plan.trajectory_before.reduce((a, b) =>
      Math.abs(new Date(b.t) - t) < Math.abs(new Date(a.t) - t) ? b : a);
    return { x: best.x_km, y: best.y_km, z: best.z_km };
  }
  const satrec = state.historical ? null : globe.byId.get(c.primary.norad_id); // today's TLEs say nothing about 2009
  return satrec ? ecefKm(satrec, new Date(t)) : null;
}

async function selectAlert(c) {
  state.selected = c.id;
  renderDetail(c);
  if (c.encounter_plane) encounterPlot($("encounter-plot"), c.encounter_plane);
  else $("encounter-plot").innerHTML = '<p class="muted">Encounter plane not computed yet (Pc pending).</p>';
  globe.clearOverlays();
  globe.setTime(new Date(c.tca_utc));

  let plan = null;
  const fly = () => {
    const p = tcaPoint(c, plan);
    if (p) globe.flyToTca(p, `TCA ${c.secondary.name}`);
  };
  if (state.scenario) {
    plan = state.scenario.maneuvers[c.id] || null;
    fly();
    if (plan) showPlan(plan, c);
    else setManeuverStatus("No manoeuvre plan in this scenario: Pc is at or below the target, or no feasible burn was found.");
    return;
  }
  fly();
  if (state.degraded) return setManeuverStatus("Manoeuvre plans are only computed for clean (undegraded) data.");
  setManeuverStatus("Planning manoeuvre…");
  try {
    plan = await api.maneuver(c.id, (msg) => state.selected === c.id && setManeuverStatus(`Planning: ${msg}`));
    if (state.selected === c.id) showPlan(plan, c);
  } catch (e) {
    if (state.selected !== c.id) return;
    if (e instanceof ApiError && e.code === "NO_MANEUVER_NEEDED") setManeuverStatus(`No burn needed. ${e.message}.`);
    else setManeuverStatus(`No plan: ${e.message}${e.code ? ` (${e.code})` : ""}`);
  }
}

function showPlan(plan, c) {
  renderPlan(plan, c);
  tradeoffPlot($("tradeoff-plot"), plan);
  // The trajectories run from the burn to TCA + 1 orbit (days of loops); the change only shows near TCA.
  const tca = new Date(c.tca_utc).getTime();
  const near = (pts) => pts.filter((q) => Math.abs(new Date(q.t) - tca) <= TRAJECTORY_WINDOW_S * 1000);
  globe.showTrajectories(near(plan.trajectory_before), near(plan.trajectory_after));
}

async function loadScenarioList() {
  try {
    const list = await api.scenarios();
    state.scenarios = list.scenarios;
    for (const s of list.scenarios) $("scenario").add(new Option(s.title, s.name));
  } catch (e) {
    console.warn("scenario list unavailable:", e.message);
  }
}

// Robustness lab (A5.2): sliders drive the degradation parameters of /api/conjunctions.
for (const id of ["age", "noise", "drop"]) $(id).addEventListener("input", () => { $(`${id}-out`).textContent = $(id).value; });
$("rescreen").addEventListener("click", () => {
  $("scenario").value = "";
  loadLive({ age_offset_days: $("age").value, noise_km: $("noise").value, drop_fraction: $("drop").value / 100 })
    .catch((err) => status(`Error: ${err.message}`));
});

$("scenario").addEventListener("change", (e) =>
  (e.target.value ? loadScenario(e.target.value) : loadLive()).catch((err) => status(`Error: ${err.message}`)));

(async () => {
  try {
    await loadCatalog(cfg.ASSET_NORAD_ID);
    loadScenarioList();
    await loadLive();
  } catch (e) {
    status(`Error: ${e.message}`);
    console.error(e);
  }
})();
