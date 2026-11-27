'use strict';
/**
 * abuse.ch URLhaus — malware distribution URLs.
 * API docs: https://urlhaus-api.abuse.ch/  (free Auth-Key required: https://auth.abuse.ch/)
 */
const { httpRequest } = require('../lib/util');

const API = 'https://urlhaus-api.abuse.ch/v1';

function normalize(u) {
  const tags = u.tags || [];
  const t = tags.join(' ').toLowerCase();
  return {
    id: 'uh-' + u.id,
    type: 'url',
    value: u.url,
    host: u.host,
    malware: tags.filter((x) => !/^(elf|exe|zip|dll|32-bit|64-bit|arm|mips|sh|x86)$/i.test(x)).slice(0, 2).join(', ') || null,
    threatType: u.threat || 'malware_download',
    category: /ransom/.test(t) ? 'Ransomware' : /phish/.test(t) ? 'Phishing' : /mirai|mozi|gafgyt|bot/.test(t) ? 'Botnet' : 'Malware',
    status: u.url_status,
    confidence: u.url_status === 'online' ? 90 : 70,
    firstSeen: u.date_added ? u.date_added.replace(' UTC', 'Z').replace(' ', 'T') : null,
    tags,
    reference: u.urlhaus_reference || `https://urlhaus.abuse.ch/url/${u.id}/`,
    source: 'URLhaus',
  };
}

module.exports = {
  id: 'urlhaus',
  name: 'abuse.ch URLhaus',
  homepage: 'https://urlhaus.abuse.ch/',
  requiresKey: true,
  envKey: 'ABUSECH_AUTH_KEY',
  intervalMs: 10 * 60 * 1000, // URLhaus asks clients not to poll recent URLs more than every 5 min
  async fetch({ key }) {
    const d = await httpRequest(`${API}/urls/recent/limit/500/`, { headers: { 'Auth-Key': key }, timeoutMs: 20000 });
    if (d.query_status !== 'ok') throw new Error('URLhaus: ' + d.query_status);
    const iocs = (d.urls || []).map(normalize);
    return { events: [], iocs, vulns: [], adversaries: [], meta: { window: 'latest 500' } };
  },
  async lookup({ key }, value, type) {
    let ep, form;
    if (type === 'url') { ep = 'url'; form = { url: value }; }
    else if (type === 'sha256') { ep = 'payload'; form = { sha256_hash: value }; }
    else if (type === 'md5') { ep = 'payload'; form = { md5_hash: value }; }
    else if (type === 'ip' || type === 'domain') { ep = 'host'; form = { host: value }; }
    else return [];
    const d = await httpRequest(`${API}/${ep}/`, {
      method: 'POST', body: new URLSearchParams(form).toString(), timeoutMs: 15000,
      headers: { 'Auth-Key': key, 'Content-Type': 'application/x-www-form-urlencoded' },
    });
    if (d.query_status !== 'ok') return [];
    if (ep === 'url') return [normalize({ ...d, url: d.url, id: d.id })];
    if (ep === 'host') return (d.urls || []).slice(0, 25).map(normalize);
    return [{
      id: 'uhp-' + (d.sha256_hash || value), type, value, malware: d.signature || null, threatType: 'payload',
      category: 'Malware', confidence: 90, firstSeen: d.firstseen, tags: [], source: 'URLhaus',
      reference: `https://urlhaus.abuse.ch/browse.php?search=${encodeURIComponent(value)}`,
    }];
  },
};
