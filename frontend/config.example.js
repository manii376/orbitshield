// Copy to frontend/config.js (gitignored) and fill in. Every field is optional.
window.ORBITSHIELD_CONFIG = {
  CESIUM_ION_TOKEN: "",                    // from https://ion.cesium.com/tokens; empty = offline Natural Earth imagery
  API_BASE_URL: "http://localhost:8000",   // the FastAPI backend (LIVE mode)
  MODE: "LIVE",                            // "LIVE" or "MOCK" (contracts/examples/); ?mode=MOCK in the URL overrides
};
