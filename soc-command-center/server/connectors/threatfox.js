'use strict';
/**
 * abuse.ch ThreatFox — IOC sharing platform.
 * API docs: https://threatfox.abuse.ch/api/  (free Auth-Key required: https://auth.abuse.ch/)
 */
const { httpRequest } = require('../lib/util');

const API = 'https://threatfox-api.abuse.ch/api/v1/';

function mapCategory(i) {
  const fam = `${i.malware_printable || ''} ${(i.tags || []).join(' ')}`.toLowerCase();
  if (/ransom/.test(fam)) return 'Ransomware';
  if (i.threat_type === 'botnet_cc') return 'C2 Communication';
  if (/stealer|exfil/.test(fam)) return 'Data Exfiltration';
  if (/phish/.test(fam)) return 'Phishing';
  return 'Malware';
}
function iocType(t) {
  if (!t) return 'other';
  if (t.startsWith('ip')) return 'ip';
  if (t === 'sha256_hash') return 'sha256';
  if (t === 'md5_hash') return 'md5';
  if (t === 'sha1_hash') return 'sha1';
  return t; // domain, url
}
function normalize(i) {
  const type = iocType(i.ioc_type);
  return {
    id: 'tf-' + i.id,
    type,
    value: type === 'ip' ? String(i.ioc).split(':')[0] : i.ioc,
    raw: i.ioc,
    malware: i.malware_printable || i.malware || null,
    threatType: i.threat_type_desc || i.threat_type,
    category: mapCategory(i),
    confidence: Number(i.confidence_level ?? 0),
    firstSeen: i.first_seen ? i.first_seen.replace(' UTC', 'Z').replace(' ', 'T') : null,
    tags: i.tags || [],
    reference: `https://threatfox.abuse.ch/ioc/${i.id}/`,
    source: 'ThreatFox',
  };
}

async function query(key, body) {
  return httpRequest(API, {
    method: 'POST', body: JSON.stringify(body), timeoutMs: 20000,
    headers: { 'Auth-Key': key, 'Content-Type': 'application/json' },
  });
}

module.exports = {
  id: 'threatfox',
  name: 'abuse.ch ThreatFox',
  homepage: 'https://threatfox.abuse.ch/',
  requiresKey: true,
  envKey: 'ABUSECH_AUTH_KEY',
  intervalMs: 15 * 60 * 1000,
  async fetch({ key }) {
    const d = await query(key, { query: 'get_iocs', days: 1 });
    if (d.query_status !== 'ok' && d.query_status !== 'no_result') throw new Error('ThreatFox: ' + d.query_status);
    const iocs = (Array.isArray(d.data) ? d.data : []).slice(0, 1000).map(normalize);
    return { events: [], iocs, vulns: [], adversaries: [], meta: { window: '24h' } };
  },
  async lookup({ key }, value, type) {
    const body = ['sha256', 'md5', 'sha1'].includes(type) ? { query: 'search_hash', hash: value } : { query: 'search_ioc', search_term: value, exact_match: true };
    const d = await query(key, body);
    if (d.query_status !== 'ok') return [];
    return (d.data || []).map(normalize);
  },
  _normalize: normalize,
};
