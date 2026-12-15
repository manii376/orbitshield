// Plotly charts: the encounter plane and the fuel-vs-risk trade-off.
const Plotly = window.Plotly;
const DARK = {
  paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "#0d1420", font: { color: "#dfe6f2", size: 11 },
  margin: { l: 52, r: 10, t: 10, b: 40 }, legend: { orientation: "h", y: -0.25 },
};
const CONFIG = { displayModeBar: false, responsive: true };

/** Points of an ellipse with semi-axes a, b (km), major axis rotated by angleDeg from x toward z. */
function ellipse(a, b, angleDeg, cx = 0, cz = 0, n = 120) {
  const t = (angleDeg * Math.PI) / 180, x = [], z = [];
  for (let i = 0; i <= n; i++) {
    const u = (2 * Math.PI * i) / n;
    const ex = a * Math.cos(u), ez = b * Math.sin(u);
    x.push(cx + ex * Math.cos(t) - ez * Math.sin(t));
    z.push(cz + ex * Math.sin(t) + ez * Math.cos(t));
  }
  return { x, z };
}

/**
 * Encounter plane (contract 8.3.2): combined uncertainty ellipse (1 and 3 sigma) centred on the asset at the
 * origin, the hard-body circle around the secondary at (miss_x, miss_z). v2 has miss_z = 0 (x along the miss),
 * v1 examples may not: both are drawn as given.
 */
export function encounterPlot(el, ep) {
  const one = ellipse(ep.sigma_major_km, ep.sigma_minor_km, ep.angle_deg);
  const three = ellipse(3 * ep.sigma_major_km, 3 * ep.sigma_minor_km, ep.angle_deg);
  const hb = ellipse(ep.hbr_km, ep.hbr_km, 0, ep.miss_x_km, ep.miss_z_km, 60);
  // Zoom to whichever is larger: the 3-sigma ellipse or the miss, so neither is off-screen.
  const r = Math.max(3 * ep.sigma_major_km, Math.hypot(ep.miss_x_km, ep.miss_z_km) * 1.3, ep.hbr_km * 4);
  const traces = [
    { x: three.x, y: three.z, mode: "lines", name: "3σ uncertainty", line: { color: "#46c8ff", dash: "dot", width: 1 } },
    { x: one.x, y: one.z, mode: "lines", name: "1σ uncertainty", fill: "toself", fillcolor: "rgba(70,200,255,0.15)",
      line: { color: "#46c8ff", width: 1.5 } },
    { x: hb.x, y: hb.z, mode: "lines", name: `hard body (${(ep.hbr_km * 1000).toFixed(0)} m)`, fill: "toself",
      fillcolor: "rgba(255,59,92,0.5)", line: { color: "#ff3b5c", width: 1.5 } },
    { x: [0], y: [0], mode: "markers", name: "asset", marker: { color: "#fff200", size: 7, symbol: "cross" } },
    { x: [ep.miss_x_km], y: [ep.miss_z_km], mode: "markers", name: "miss point", marker: { color: "#ff3b5c", size: 7 } },
  ];
  Plotly.react(el, traces, {
    ...DARK,
    xaxis: { title: "x along miss (km)", range: [-r, r], zeroline: false, gridcolor: "#223049" },
    yaxis: { title: "z (km)", range: [-r, r], scaleanchor: "x", zeroline: false, gridcolor: "#223049" },
  }, CONFIG);
}

/** Fuel vs risk: every option's |Δv| against Pc after the burn, with the target and the recommended burn. */
export function tradeoffPlot(el, plan) {
  const opts = plan.options;
  const dv = (o) => Math.abs(o.delta_v_ms); // signed along direction in contract v2; fuel is the magnitude
  const label = (o) => `${o.direction}, ${o.delta_v_ms >= 0 ? "+" : ""}${o.delta_v_ms} m/s at ${o.burn_time_utc}<br>miss after ${o.miss_distance_after_km.toFixed(2)} km`;
  const pcFloor = 1e-12; // log axis: show Pc 0 (or tiny) on the floor
  const traces = [
    { x: opts.map(dv), y: opts.map((o) => Math.max(o.pc_after, pcFloor)), text: opts.map(label), mode: "markers",
      name: "options", hovertemplate: "Δv %{x:.4f} m/s, Pc %{y:.1e}<br>%{text}<extra></extra>",
      marker: { size: 7, color: opts.map((o) => (o.meets_target ? "#4cc38a" : "#8b97ab")) } },
    { x: [Math.abs(plan.recommended.delta_v_ms)], y: [Math.max(plan.recommended.pc_after, pcFloor)], mode: "markers",
      name: "recommended", marker: { size: 14, color: "rgba(0,0,0,0)", line: { color: "#fff200", width: 2 } },
      hovertemplate: "recommended: %{x:.4f} m/s, Pc %{y:.1e}<extra></extra>" },
  ];
  const hline = (y, color, text) => ({ type: "line", xref: "paper", x0: 0, x1: 1, y0: y, y1: y,
    line: { color, dash: "dash", width: 1 }, label: { text, font: { size: 10, color }, textposition: "end" } });
  Plotly.react(el, traces, {
    ...DARK,
    xaxis: { title: "|Δv| (m/s)", type: "log", gridcolor: "#223049" },
    yaxis: { title: "Pc after burn", type: "log", exponentformat: "power", gridcolor: "#223049" },
    shapes: [hline(plan.pc_before, "#ff8a3d", `before ${plan.pc_before.toExponential(1)}`),
      hline(plan.pc_target, "#4cc38a", `target ${plan.pc_target.toExponential(0)}`)],
  }, CONFIG);
}
