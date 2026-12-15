// App wiring: load the catalog and alerts, switch scenarios, react to alert clicks.
import { api, MODE, ApiError } from "./api.js";
import { Globe, ecefKm } from "./globe.js";
import { encounterPlot, tradeoffPlot } from "./charts.js";
import { renderAlerts, renderDetail, renderPlan, setManeuverStatus } from "./panels.js";

const cfg = window.ORBITSHIELD_CONFIG || {};
const $ = (id) => document.getElementById(id);
const status = (text) => { $("status").textContent = text; };
const TRAJECTORY_WINDOW_S = 3000; // draw ±50 min (about half an LEO orbit each side) around TCA
const HISTORICAL_DAYS = 30; // a scenario this far from the catalog time hides today's catalog (wrong era)

const state = { catalog: null, historical: false, assetId: null, scenario: null, selected: null };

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

async function loadLive() {
  state.scenario = null;
  state.historical = false;
  globe.showCatalog(true);
  globe.setClock(new Date(state.catalog.generated_at), 7);
  $("alerts").innerHTML = '<li class="muted">Screening…</li>';
  const list = await api.conjunctions(state.assetId, (msg) => status(`Screening: ${msg}`));
  status(`${list.conjunctions.length} close approaches to ${list.asset.name} over ${list.window.days} days (${list.source})`);
  showConjunctions(list);
}

async function loadScenario(name) {
  status(`Loading scenario ${name}…`);
  const detail = await api.scenario(name);
  const s = detail.scenario;
  const asOf = new Date(s.as_of_utc);
  const historical = Math.abs(asOf - new Date(state.catalog.generated_at)) > HISTORICAL_DAYS * 86400000;
  if (!historical && s.asset_norad_id !== state.assetId) await loadCatalog(s.asset_norad_id);
  state.scenario = detail;
  state.historical = historical;
  globe.showCatalog(!historical);
  globe.setClock(asOf, detail.conjunctions.window.days);
  status(`${s.title}: ${s.description}${historical ? " (today's catalog hidden: different era)" : ""}`);
  showConjunctions(detail.conjunctions);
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
    else setManeuverStatus("No burn needed: Pc is already at or below the target (no plan in this scenario).");
    return;
  }
  fly();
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
    for (const s of list.scenarios) $("scenario").add(new Option(s.title, s.name));
  } catch (e) {
    console.warn("scenario list unavailable:", e.message);
  }
}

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
