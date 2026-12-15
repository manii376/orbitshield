// The 3D globe: catalog as points (satellite.js SGP4 -> ECEF), the asset and its orbit, TCA markers,
// before/after manoeuvre trajectories. Positions from the API are ECEF km; Cesium wants metres.
import * as satellite from "https://cdn.jsdelivr.net/npm/satellite.js@6/+esm";

const C = window.Cesium;
const TYPE_COLOR = {
  PAYLOAD: C.Color.fromCssColorString("#5fd3ff"),
  ROCKET_BODY: C.Color.fromCssColorString("#ffb347"),
  DEBRIS: C.Color.fromCssColorString("#ff6b6b"),
  UNKNOWN: C.Color.fromCssColorString("#b0b0b0"),
};
const CHUNK = 3000; // objects propagated per frame: the full catalog refreshes over ~10 frames, no stutter

const km = (p) => new C.Cartesian3(p.x * 1000, p.y * 1000, p.z * 1000);

/** ECEF position (km) of a satrec at a JS Date, or null if SGP4 fails (decayed, bad TLE). */
export function ecefKm(satrec, date) {
  const pv = satellite.propagate(satrec, date);
  if (!pv || !pv.position || Number.isNaN(pv.position.x)) return null;
  return satellite.eciToEcf(pv.position, satellite.gstime(date));
}

export class Globe {
  constructor(container, token) {
    const options = {
      baseLayerPicker: false, geocoder: false, sceneModePicker: false, navigationHelpButton: false,
      infoBox: false, selectionIndicator: false, fullscreenButton: false, homeButton: true,
      animation: true, timeline: true,
    };
    if (token) C.Ion.defaultAccessToken = token;
    else {
      // No ion token: Cesium's bundled Natural Earth II imagery, no ion requests at all.
      options.baseLayer = C.ImageryLayer.fromProviderAsync(
        C.TileMapServiceImageryProvider.fromUrl(C.buildModuleUrl("Assets/Textures/NaturalEarthII")));
    }
    this.viewer = new C.Viewer(container, options);
    this.viewer.scene.globe.enableLighting = false;
    this.points = this.viewer.scene.primitives.add(new C.PointPrimitiveCollection());
    this.items = []; // {satrec, point}
    this.byId = new Map(); // norad_id -> satrec, for TCA lookups
    this.cursor = 0;
    this.asset = null; // {satrec, entity, orbit}
    this.overlays = []; // entities for TCA marker and trajectories
    this.lastOrbitTime = null;
    this.viewer.clock.onTick.addEventListener((clock) => this.tick(clock));
  }

  /** Draw the catalog (contract 8.3.1) as points; the asset (is_asset) as a labelled point with its orbit. */
  setCatalog(objects) {
    this.points.removeAll();
    this.items = [];
    this.byId = new Map();
    if (this.asset) this.viewer.entities.remove(this.asset.entity), this.viewer.entities.remove(this.asset.orbit);
    this.asset = null;
    for (const o of objects) {
      let satrec;
      try { satrec = satellite.twoline2satrec(o.tle_line1, o.tle_line2); } catch { continue; }
      this.byId.set(o.norad_id, satrec);
      if (o.is_asset) { this.setAsset(o, satrec); continue; }
      const point = this.points.add({ pixelSize: 2, color: TYPE_COLOR[o.object_type] || TYPE_COLOR.UNKNOWN, show: false });
      this.items.push({ satrec, point });
    }
    this.cursor = 0;
    this.updateChunk(C.JulianDate.toDate(this.viewer.clock.currentTime), this.items.length);
  }

  setAsset(o, satrec) {
    const pos = new C.CallbackProperty((time) => {
      const p = ecefKm(satrec, C.JulianDate.toDate(time));
      return p ? km(p) : undefined;
    }, false);
    const entity = this.viewer.entities.add({
      position: pos,
      point: { pixelSize: 10, color: C.Color.YELLOW, outlineColor: C.Color.BLACK, outlineWidth: 2 },
      label: { text: o.name, font: "13px sans-serif", fillColor: C.Color.YELLOW, pixelOffset: new C.Cartesian2(0, -18),
        style: C.LabelStyle.FILL_AND_OUTLINE, outlineWidth: 2 },
    });
    const orbit = this.viewer.entities.add({
      polyline: { positions: [], width: 1.5, material: C.Color.YELLOW.withAlpha(0.6) },
    });
    this.asset = { satrec, entity, orbit };
    this.lastOrbitTime = null;
  }

  showCatalog(show) {
    this.points.show = show;
    if (this.asset) this.asset.entity.show = this.asset.orbit.show = show;
  }

  /** One orbit of the asset around the current time, in the Earth-fixed frame (redrawn as time moves). */
  updateOrbit(date) {
    const { satrec } = this.asset;
    const periodMin = (2 * Math.PI) / satrec.no; // satrec.no: mean motion in rad/min
    const pts = [];
    for (let i = 0; i <= 180; i++) {
      const p = ecefKm(satrec, new Date(date.getTime() + ((i / 180 - 0.5) * periodMin) * 60000));
      if (p) pts.push(km(p));
    }
    this.asset.orbit.polyline.positions = pts;
    this.lastOrbitTime = date.getTime();
  }

  updateChunk(date, n) {
    for (let k = 0; k < n && this.items.length; k++) {
      const it = this.items[this.cursor];
      this.cursor = (this.cursor + 1) % this.items.length;
      const p = ecefKm(it.satrec, date);
      it.point.show = !!p;
      if (p) it.point.position = km(p);
    }
  }

  tick(clock) {
    const date = C.JulianDate.toDate(clock.currentTime);
    this.updateChunk(date, CHUNK);
    if (this.asset && (this.lastOrbitTime === null || Math.abs(date - this.lastOrbitTime) > 120000)) this.updateOrbit(date);
  }

  /** Clock covering [start, start + days], set to `current`. */
  setClock(start, days, current = start) {
    const clock = this.viewer.clock;
    clock.startTime = C.JulianDate.fromDate(start);
    clock.stopTime = C.JulianDate.fromDate(new Date(start.getTime() + days * 86400000));
    clock.currentTime = C.JulianDate.fromDate(current);
    clock.clockRange = C.ClockRange.CLAMPED;
    clock.multiplier = 30;
    clock.shouldAnimate = true;
    this.viewer.timeline.zoomTo(clock.startTime, clock.stopTime);
  }

  setTime(date) {
    this.viewer.clock.currentTime = C.JulianDate.fromDate(date);
    this.viewer.clock.multiplier = 1;
  }

  clearOverlays() {
    for (const e of this.overlays) this.viewer.entities.remove(e);
    this.overlays = [];
  }

  /** Mark the closest-approach point (ECEF km) and fly the camera there. */
  flyToTca(pointKm, label) {
    const p = km(pointKm);
    this.overlays.push(this.viewer.entities.add({
      position: p,
      point: { pixelSize: 14, color: C.Color.RED.withAlpha(0.8), outlineColor: C.Color.WHITE, outlineWidth: 2 },
      label: { text: label, font: "13px sans-serif", pixelOffset: new C.Cartesian2(0, 24), // below: asset label is above
        style: C.LabelStyle.FILL_AND_OUTLINE, outlineWidth: 2, disableDepthTestDistance: Number.POSITIVE_INFINITY },
    }));
    this.viewer.camera.flyToBoundingSphere(new C.BoundingSphere(p, 50000), {
      offset: new C.HeadingPitchRange(0, -0.6, 2500000), duration: 2,
    });
  }

  /** Before (white, dashed) and after (cyan) trajectories of a manoeuvre plan: lists of {x_km, y_km, z_km}. */
  showTrajectories(before, after) {
    const line = (pts, material, width) => this.overlays.push(this.viewer.entities.add({
      polyline: { positions: pts.map((q) => new C.Cartesian3(q.x_km * 1000, q.y_km * 1000, q.z_km * 1000)), width, material },
    }));
    line(before, new C.PolylineDashMaterialProperty({ color: C.Color.WHITE.withAlpha(0.7) }), 1.5);
    line(after, C.Color.CYAN, 2.5);
  }
}
