/**
 * SOC Command Center — front-end configuration.
 * No secrets here: API keys live only on the proxy server (.env). See README.md.
 */
window.SOC_CONFIG = Object.freeze({
  appName: 'SOC COMMAND CENTER',
  organisation: 'Global Cyber Defense Operations',

  /** Proxy base URL. '' = same origin (recommended: `npm start` serves UI + API).
   *  When the page is opened from file://, set e.g. 'http://127.0.0.1:8080'. */
  apiBase: '',
  websocketPath: '/ws',
  requestTimeoutMs: 12000,
  /** Front-end polling of the proxy (the proxy itself polls providers at provider-safe rates). */
  refreshOptionsSec: [15, 30, 60, 120, 300],
  defaultRefreshSec: 60,
  /** Local response cache (ms) used when the proxy is unreachable. */
  cacheTtlMs: 6 * 60 * 60 * 1000,

  clocks: [
    { label: 'ABIDJAN', tz: 'Africa/Abidjan' },
    { label: 'UTC', tz: 'UTC' },
    { label: 'NEW YORK', tz: 'America/New_York' },
    { label: 'LONDON', tz: 'Europe/London' },
    { label: 'TOKYO', tz: 'Asia/Tokyo' },
  ],

  map: {
    center: [18, 10],
    zoom: 2,
    minZoom: 1.5,
    maxZoom: 7,
    /** Optional dark raster basemap (needs Internet). Vector world outline is always available offline. */
    basemapUrl: 'https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png',
    basemapAttribution: '&copy; OpenStreetMap contributors &copy; CARTO',
    basemapEnabled: false,
    maxArcs: 60,
    maxMarkers: 600,
  },

  demo: {
    /** Start in DEMONSTRATION mode (simulated activity, always badged SIMULATED). */
    enabledAtStartup: true,
    /** Ambient simulated events per minute in demo mode (scenarios add bursts). */
    ambientPerMinute: 20,
    /** Simulated "protected sites" of the fictional institution used as simulated targets. */
    protectedSites: [
      { name: 'HQ Abidjan', cc: 'CI' }, { name: 'DC Paris', cc: 'FR' }, { name: 'Trading London', cc: 'GB' },
      { name: 'Branch New York', cc: 'US' }, { name: 'Hub Johannesburg', cc: 'ZA' }, { name: 'DC Singapore', cc: 'SG' },
      { name: 'Branch Dubai', cc: 'AE' }, { name: 'Branch Frankfurt', cc: 'DE' },
    ],
  },

  feed: { maxEntries: 2500, maxRendered: 300 },
});
