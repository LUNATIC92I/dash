'use strict';
/**
 * Connector registry. To add a source: create a module exporting
 * { id, name, homepage, requiresKey, envKey, intervalMs, fetch(ctx), lookup?(ctx, value, type) }
 * where fetch() resolves to { events, iocs, vulns, adversaries, meta } and add it below.
 *
 * "link" sources have no documented public data API for their live map: we never scrape them,
 * the dashboard only offers an outbound link.
 */
const api = [
  require('./cisa-kev'),
  require('./threatfox'),
  require('./urlhaus'),
  require('./abuseipdb'),
  require('./otx'),
  require('./cloudflare-radar'),
];

const links = [
  { id: 'fortiguard-map', name: 'Fortinet FortiGuard Threat Map', homepage: 'https://threatmap.fortiguard.com/',
    note: 'No documented public API for the live map data. External link only (no scraping).' },
  { id: 'checkpoint-map', name: 'Check Point Live Cyber Threat Map', homepage: 'https://threatmap.checkpoint.com/',
    note: 'No documented public API for the live map data. External link only (no scraping).' },
  { id: 'kaspersky-map', name: 'Kaspersky Cyberthreat Real-Time Map', homepage: 'https://cybermap.kaspersky.com/',
    note: 'Map statistics are not offered through a documented public API. External link only (no scraping).' },
];

module.exports = { api, links };
