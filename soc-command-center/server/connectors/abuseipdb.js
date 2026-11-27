'use strict';
/**
 * AbuseIPDB — crowdsourced IP abuse reports.
 * API v2 docs: https://docs.abuseipdb.com/  (API key required)
 * Free tier: blacklist endpoint = 5 requests/day, check = 1000/day → blacklist polled every 6h.
 */
const { httpRequest } = require('../lib/util');

const API = 'https://api.abuseipdb.com/api/v2';

module.exports = {
  id: 'abuseipdb',
  name: 'AbuseIPDB',
  homepage: 'https://www.abuseipdb.com/',
  requiresKey: true,
  envKey: 'ABUSEIPDB_API_KEY',
  intervalMs: 6 * 60 * 60 * 1000,
  async fetch({ key }) {
    const d = await httpRequest(`${API}/blacklist?confidenceMinimum=90&limit=500`, { headers: { Key: key }, timeoutMs: 20000 });
    const rows = Array.isArray(d.data) ? d.data : [];
    const iocs = rows.map((r) => ({
      id: 'ab-' + r.ipAddress,
      type: 'ip',
      value: r.ipAddress,
      country: r.countryCode || null,
      malware: null,
      threatType: 'reported abuse',
      category: 'Reported Abuse',
      confidence: r.abuseConfidenceScore,
      firstSeen: r.lastReportedAt,
      tags: [],
      reference: `https://www.abuseipdb.com/check/${r.ipAddress}`,
      source: 'AbuseIPDB',
    }));
    // Geolocated map points: the reported IP's registered country only. No destination is known,
    // so none is drawn (we never invent a target).
    const events = iocs.filter((i) => i.country).slice(0, 150).map((i) => ({
      id: 'ev-' + i.id,
      ts: i.firstSeen,
      category: 'Reported Abuse',
      severity: i.confidence >= 100 ? 'high' : 'medium',
      srcCountry: i.country,
      dstCountry: null,
      srcIp: i.value,
      dstIp: null,
      source: 'AbuseIPDB',
      sourceUrl: i.reference,
      kind: 'ioc-geo',
      description: `IP ${i.value} listed on the AbuseIPDB blacklist with ${i.confidence}% abuse confidence (last report ${i.firstSeen}). ` +
        'Country = IP registration/geolocation per AbuseIPDB; it does not identify the actor.',
    }));
    return { events, iocs, vulns: [], adversaries: [], meta: { generatedAt: d.meta && d.meta.generatedAt } };
  },
  async lookup({ key }, value, type) {
    if (type !== 'ip') return [];
    const d = await httpRequest(`${API}/check?ipAddress=${encodeURIComponent(value)}&maxAgeInDays=90`, { headers: { Key: key }, timeoutMs: 15000 });
    const r = d.data;
    if (!r) return [];
    return [{
      id: 'ab-' + r.ipAddress, type: 'ip', value: r.ipAddress, country: r.countryCode, malware: null,
      threatType: `${r.totalReports} reports · ISP ${r.isp || 'n/a'} · usage ${r.usageType || 'n/a'}`,
      category: 'Reported Abuse', confidence: r.abuseConfidenceScore, firstSeen: r.lastReportedAt,
      tags: r.isTor ? ['tor'] : [], reference: `https://www.abuseipdb.com/check/${r.ipAddress}`, source: 'AbuseIPDB',
    }];
  },
};
