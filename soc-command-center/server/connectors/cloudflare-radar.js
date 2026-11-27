'use strict';
/**
 * Cloudflare Radar — aggregate attack origin→target pairs (Layer 3 DDoS & Layer 7 mitigated traffic).
 * API docs: https://developers.cloudflare.com/api/resources/radar/  (API token with "Radar: Read")
 * Values are percentages of Cloudflare-observed attack traffic, NOT individual incidents.
 */
const { httpRequest } = require('../lib/util');

const API = 'https://api.cloudflare.com/client/v4/radar';

function rows(d) {
  const r = d && d.result;
  if (!r) return [];
  return r.top_0 || r.top || r.attacks || [];
}

function toEvents(list, layer, now) {
  return list.map((r, i) => {
    const src = r.originCountryAlpha2 || r.origin_country_alpha2;
    const dst = r.targetCountryAlpha2 || r.target_country_alpha2;
    const pct = Number(r.value);
    if (!src || !dst) return null;
    return {
      id: `ev-cf-${layer}-${src}-${dst}`,
      ts: now,
      category: 'DDoS',
      severity: pct >= 10 ? 'critical' : pct >= 3 ? 'high' : pct >= 1 ? 'medium' : 'low',
      srcCountry: src, dstCountry: dst, srcIp: null, dstIp: null,
      weight: pct,
      source: 'Cloudflare Radar', sourceUrl: 'https://radar.cloudflare.com/security',
      kind: 'aggregate',
      description: `Cloudflare Radar (${layer}, last 24h): ${pct.toFixed(2)}% of observed ${layer === 'L3' ? 'network-layer DDoS' : 'mitigated HTTP attack'} traffic ` +
        `came from IPs geolocated in ${r.originCountryName || src} towards ${r.targetCountryName || dst} (rank #${i + 1}). ` +
        'Origin = location of the source IPs (often botnets/proxies), not attribution of the attacker.',
    };
  }).filter(Boolean);
}

module.exports = {
  id: 'cloudflare-radar',
  name: 'Cloudflare Radar',
  homepage: 'https://radar.cloudflare.com/security',
  requiresKey: true,
  envKey: 'CLOUDFLARE_API_TOKEN',
  intervalMs: 30 * 60 * 1000, // Radar aggregates are hourly at best
  async fetch({ key }) {
    const headers = { Authorization: `Bearer ${key}` };
    const now = new Date().toISOString();
    const [l7, l3] = await Promise.allSettled([
      httpRequest(`${API}/attacks/layer7/top/attacks?limit=25&dateRange=1d&format=json`, { headers }),
      httpRequest(`${API}/attacks/layer3/top/attacks?limit=25&dateRange=1d&format=json`, { headers }),
    ]);
    if (l7.status === 'rejected' && l3.status === 'rejected') throw l7.reason;
    const events = [
      ...(l7.status === 'fulfilled' ? toEvents(rows(l7.value), 'L7', now) : []),
      ...(l3.status === 'fulfilled' ? toEvents(rows(l3.value), 'L3', now) : []),
    ];
    return {
      events, iocs: [], vulns: [], adversaries: [],
      meta: { l7: l7.status, l3: l3.status, partialError: [l7, l3].filter((x) => x.status === 'rejected').map((x) => x.reason.message).join('; ') || null },
    };
  },
};
