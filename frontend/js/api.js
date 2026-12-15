// Every network call goes through here (CLAUDE.md Section 4).
// MOCK reads contracts/examples/; LIVE calls the FastAPI backend at API_BASE_URL.

const cfg = window.ORBITSHIELD_CONFIG || {};
export const API_BASE_URL = (cfg.API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");
export const MODE = (new URLSearchParams(location.search).get("mode") || cfg.MODE || "LIVE").toUpperCase();
const EXAMPLES = "../contracts/examples/";

export class ApiError extends Error {
  constructor(status, code, message) { super(message); this.status = status; this.code = code; }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// 503 *_IN_PROGRESS means the backend is still screening/planning: wait Retry-After and try again.
async function getJSON(url, onWait = () => {}, tries = 30) {
  for (let i = 0; ; i++) {
    let res;
    try {
      res = await fetch(url);
    } catch (e) {
      throw new ApiError(0, "NETWORK", `Cannot reach ${url} (is the backend running?)`);
    }
    if (res.ok) return res.json();
    const body = await res.json().catch(() => ({}));
    const code = body.error?.code || `HTTP_${res.status}`;
    const message = body.error?.message || res.statusText;
    if (res.status === 503 && code.endsWith("_IN_PROGRESS") && i < tries) {
      const wait = Number(res.headers.get("Retry-After")) || 10;
      onWait(message, wait);
      await sleep(Math.min(wait, 5) * 1000);
      continue;
    }
    throw new ApiError(res.status, code, message);
  }
}

const live = (path, params = {}) => {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null)).toString();
  return `${API_BASE_URL}${path}${q ? "?" + q : ""}`;
};

export const api = {
  catalog: (assetId) =>
    MODE === "MOCK" ? getJSON(EXAMPLES + "catalog.json") : getJSON(live("/api/catalog", { asset_id: assetId })),

  // degradation: {age_offset_days, noise_km, drop_fraction} for the robustness lab (all 0 = clean data).
  conjunctions: (assetId, onWait, degradation = {}) =>
    MODE === "MOCK" ? getJSON(EXAMPLES + "conjunctions.json")
      : getJSON(live("/api/conjunctions", { asset_id: assetId, ...degradation }), onWait),

  async maneuver(id, onWait) {
    if (MODE !== "MOCK") return getJSON(live(`/api/conjunctions/${encodeURIComponent(id)}/maneuver`), onWait);
    const plan = await getJSON(EXAMPLES + "maneuver.json");
    if (plan.conjunction_id !== id) throw new ApiError(404, "CONJUNCTION_NOT_FOUND", `No mock plan for ${id}`);
    return plan;
  },

  scenarios: () => MODE === "MOCK" ? getJSON(EXAMPLES + "scenarios.json") : getJSON(live("/api/scenarios")),

  async scenario(name) {
    if (MODE !== "MOCK") return getJSON(live(`/api/scenarios/${encodeURIComponent(name)}`));
    // Same shape the backend builds from the examples while scenarios/output/ is empty.
    const [list, conjunctions, plan] = await Promise.all(
      ["scenarios", "conjunctions", "maneuver"].map((n) => getJSON(EXAMPLES + n + ".json")));
    const scenario = list.scenarios.find((s) => s.name === name);
    if (!scenario) throw new ApiError(404, "SCENARIO_NOT_FOUND", `No scenario named ${name}`);
    return { scenario, conjunctions, maneuvers: { [plan.conjunction_id]: plan } };
  },
};
