'use strict';
/**
 * AlienVault OTX (LevelBlue Open Threat Exchange) — community pulses & indicators.
 * API docs: https://otx.alienvault.com/api  (X-OTX-API-KEY required)
 */
const { httpRequest } = require('../lib/util');

const API = 'https://otx.alienvault.com/api/v1';

const TYPE_MAP = { IPv4: 'ip', domain: 'domain', hostname: 'domain', URL: 'url', 'FileHash-SHA256': 'sha256', 'FileHash-MD5': 'md5', 'FileHash-SHA1': 'sha1', CVE: 'cve' };

function classify(p) {
  const s = `${p.name} ${(p.tags || []).join(' ')} ${(p.malware_families || []).map((m) => m.display_name || m).join(' ')}`.toLowerCase();
  if (p.adversary) return 'APT Activity';
  if (/ransom/.test(s)) return 'Ransomware';
  if (/phish/.test(s)) return 'Phishing';
  if (/ddos/.test(s)) return 'DDoS';
  if (/botnet|mirai/.test(s)) return 'Botnet';
  if (/\bc2\b|c&c|command and control|cobalt ?strike/.test(s)) return 'C2 Communication';
  if (/exfil|stealer/.test(s)) return 'Data Exfiltration';
  if (/brute|credential stuffing/.test(s)) return 'Brute Force';
  if (/exploit|cve-\d{4}/.test(s)) return 'Exploit';
  return 'Malware';
}

module.exports = {
  id: 'otx',
  name: 'AlienVault OTX Pulses',
  homepage: 'https://otx.alienvault.com/',
  requiresKey: true,
  envKey: 'OTX_API_KEY',
  intervalMs: 15 * 60 * 1000,
  async fetch({ key }) {
    const since = new Date(Date.now() - 7 * 86400e3).toISOString();
    const d = await httpRequest(`${API}/pulses/subscribed?limit=50&modified_since=${encodeURIComponent(since)}`, {
      headers: { 'X-OTX-API-KEY': key }, timeoutMs: 30000,
    });
    const pulses = Array.isArray(d.results) ? d.results : [];
    const iocs = [], events = [], adversaries = new Map();
    for (const p of pulses) {
      const category = classify(p);
      const fam = (p.malware_families || []).map((m) => m.display_name || m).filter(Boolean);
      for (const ind of (p.indicators || []).slice(0, 40)) {
        const type = TYPE_MAP[ind.type];
        if (!type) continue;
        iocs.push({
          id: 'otx-' + ind.id, type, value: ind.indicator, malware: fam[0] || null, threatType: p.name,
          category, confidence: 75, firstSeen: ind.created, tags: (p.tags || []).slice(0, 5),
          reference: `https://otx.alienvault.com/pulse/${p.id}`, source: 'OTX', adversary: p.adversary || null,
        });
      }
      if (p.adversary) {
        const a = adversaries.get(p.adversary) || { name: p.adversary, pulses: 0, lastSeen: p.modified, reference: `https://otx.alienvault.com/pulse/${p.id}`, source: 'OTX', industries: new Set(), countries: new Set() };
        a.pulses++; (p.industries || []).forEach((x) => a.industries.add(x)); (p.targeted_countries || []).forEach((x) => a.countries.add(x));
        adversaries.set(p.adversary, a);
      }
      // A documented targeted country is drawn as a target marker only (no invented origin).
      for (const c of (p.targeted_countries || []).slice(0, 8)) {
        events.push({
          id: `ev-otx-${p.id}-${c}`, ts: p.modified || p.created, category, severity: p.adversary ? 'critical' : 'high',
          srcCountry: null, dstCountry: null, dstCountryName: c, srcIp: null, dstIp: null,
          source: 'AlienVault OTX', sourceUrl: `https://otx.alienvault.com/pulse/${p.id}`, kind: 'report-target',
          description: `OTX pulse "${p.name}" lists ${c} as a targeted country.` + (p.adversary ? ` Adversary named by the pulse author: ${p.adversary}.` : '') +
            ` Author: ${p.author_name || 'n/a'}. Attribution, if any, is the pulse author's, not this dashboard's.`,
        });
      }
    }
    return {
      events, iocs, vulns: [],
      adversaries: [...adversaries.values()].map((a) => ({ ...a, industries: [...a.industries], countries: [...a.countries] })),
      meta: { pulses: pulses.length, window: '7d' },
    };
  },
  async lookup({ key }, value, type) {
    const section = { ip: 'IPv4', domain: 'domain', url: 'url', sha256: 'file', md5: 'file', sha1: 'file', cve: 'cve' }[type];
    if (!section) return [];
    const d = await httpRequest(`${API}/indicators/${section}/${encodeURIComponent(value)}/general`, { headers: { 'X-OTX-API-KEY': key }, timeoutMs: 15000 });
    const pi = d.pulse_info || {};
    if (!pi.count) return [];
    return [{
      id: 'otxl-' + value, type, value, malware: ((pi.related || {}).alienvault || {}).malware_families?.[0] || null,
      threatType: `${pi.count} OTX pulse(s): ${(pi.pulses || []).slice(0, 3).map((p) => p.name).join(' | ')}`,
      category: 'Malware', confidence: Math.min(95, 50 + pi.count * 5), firstSeen: (pi.pulses || [])[0]?.created || null,
      tags: [], reference: `https://otx.alienvault.com/indicator/${section === 'IPv4' ? 'ip' : section}/${encodeURIComponent(value)}`, source: 'OTX',
    }];
  },
};
