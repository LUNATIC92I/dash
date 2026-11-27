'use strict';
/**
 * Connector unit tests: global fetch is mocked with payloads shaped like each provider's
 * documented response, so normalisation, auth headers and error handling are verified offline.
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const { api } = require('../server/connectors');
const { detectIocType } = require('../server/lib/util');

const byId = Object.fromEntries(api.map((c) => [c.id, c]));
const realFetch = global.fetch;
let calls = [];

function mockFetch(routes) {
  calls = [];
  global.fetch = async (url, opts = {}) => {
    calls.push({ url: String(url), opts });
    for (const [re, handler] of routes) {
      if (re.test(String(url))) {
        const r = typeof handler === 'function' ? handler(url, opts) : handler;
        const status = r.status || 200;
        return { ok: status < 400, status, statusText: 'X', json: async () => r.body, text: async () => JSON.stringify(r.body) };
      }
    }
    throw new Error('unmocked ' + url);
  };
}
test.afterEach(() => { global.fetch = realFetch; });

const NORMALIZED_KEYS = ['events', 'iocs', 'vulns', 'adversaries', 'meta'];
const assertShape = (d) => NORMALIZED_KEYS.forEach((k) => assert.ok(k in d, 'missing ' + k));

test('CISA KEV: normalises catalog, newest first, ransomware flag', async () => {
  mockFetch([[/cisa\.gov/, { body: { catalogVersion: '1', dateReleased: 'x', count: 2, vulnerabilities: [
    { cveID: 'CVE-2020-1', vendorProject: 'A', product: 'P', vulnerabilityName: 'old', dateAdded: '2021-01-01', shortDescription: 'd', requiredAction: 'patch', dueDate: '2021-02-01', knownRansomwareCampaignUse: 'Unknown' },
    { cveID: 'CVE-2026-2', vendorProject: 'B', product: 'Q', vulnerabilityName: 'new', dateAdded: '2026-11-20', shortDescription: 'd', requiredAction: 'patch', dueDate: '2026-12-11', knownRansomwareCampaignUse: 'Known', cwes: ['CWE-79'] }] } }]]);
  const d = await byId['cisa-kev'].fetch({});
  assertShape(d);
  assert.equal(d.vulns[0].cve, 'CVE-2026-2');
  assert.equal(d.vulns[0].ransomware, true);
  assert.equal(d.vulns[1].ransomware, false);
  assert.match(d.vulns[0].reference, /nvd\.nist\.gov/);
});

test('CISA KEV: rejects malformed payload', async () => {
  mockFetch([[/cisa\.gov/, { body: { nope: true } }]]);
  await assert.rejects(byId['cisa-kev'].fetch({}), /Unexpected KEV payload/);
});

test('ThreatFox: sends Auth-Key, maps ip:port, categories and confidence', async () => {
  mockFetch([[/threatfox/, { body: { query_status: 'ok', data: [
    { id: '1', ioc: '198.51.100.7:443', ioc_type: 'ip:port', threat_type: 'botnet_cc', threat_type_desc: 'C2', malware_printable: 'Cobalt Strike', confidence_level: 100, first_seen: '2026-11-27 08:00:00 UTC', tags: ['cs'] },
    { id: '2', ioc: 'bad.example', ioc_type: 'domain', threat_type: 'payload_delivery', malware_printable: 'LockBit Ransomware', confidence_level: 75, first_seen: '2026-11-27 07:00:00 UTC' },
    { id: '3', ioc: 'a'.repeat(64), ioc_type: 'sha256_hash', threat_type: 'payload', malware_printable: 'RedLine Stealer', confidence_level: 50, first_seen: null }] } }]]);
  const d = await byId.threatfox.fetch({ key: 'K' });
  assertShape(d);
  assert.equal(calls[0].opts.headers['Auth-Key'], 'K');
  assert.equal(JSON.parse(calls[0].opts.body).query, 'get_iocs');
  assert.deepEqual(d.iocs.map((i) => i.type), ['ip', 'domain', 'sha256']);
  assert.equal(d.iocs[0].value, '198.51.100.7');
  assert.equal(d.iocs[0].category, 'C2 Communication');
  assert.equal(d.iocs[1].category, 'Ransomware');
  assert.equal(d.iocs[2].category, 'Data Exfiltration');
  assert.equal(d.iocs[0].firstSeen, '2026-11-27T08:00:00Z');
  assert.equal(d.events.length, 0, 'no geo invented for IOCs without location');
});

test('ThreatFox: HTTP 401 surfaces as error', async () => {
  mockFetch([[/threatfox/, { status: 401, body: { error: 'Unauthorized' } }]]);
  await assert.rejects(byId.threatfox.fetch({ key: 'bad' }), /HTTP 401/);
});

test('URLhaus: recent URLs normalised, lookup routes by type', async () => {
  mockFetch([[/urls\/recent/, { body: { query_status: 'ok', urls: [{ id: '9', url: 'http://203.0.113.5/x.sh', host: '203.0.113.5', url_status: 'online', threat: 'malware_download', tags: ['mirai', 'elf'], date_added: '2026-11-27 06:00:00 UTC', urlhaus_reference: 'https://urlhaus.abuse.ch/url/9/' }] } }],
    [/\/host\//, { body: { query_status: 'ok', urls: [{ id: '10', url: 'http://h.example/a', host: 'h.example', url_status: 'offline', tags: [] }] } }]]);
  const d = await byId.urlhaus.fetch({ key: 'K' });
  assert.equal(d.iocs[0].category, 'Botnet');
  assert.equal(d.iocs[0].malware, 'mirai');
  assert.equal(calls[0].opts.headers['Auth-Key'], 'K');
  const l = await byId.urlhaus.lookup({ key: 'K' }, 'h.example', 'domain');
  assert.equal(l.length, 1);
  assert.match(calls[1].opts.body, /host=h\.example/);
});

test('AbuseIPDB: blacklist → IOCs + source-only geo events (no invented destination)', async () => {
  mockFetch([[/blacklist/, { body: { meta: { generatedAt: '2026-11-27T00:00:00Z' }, data: [{ ipAddress: '192.0.2.10', countryCode: 'NL', abuseConfidenceScore: 100, lastReportedAt: '2026-11-27T01:00:00Z' }, { ipAddress: '192.0.2.11', countryCode: null, abuseConfidenceScore: 95, lastReportedAt: '2026-11-27T01:00:00Z' }] } }]]);
  const d = await byId.abuseipdb.fetch({ key: 'K' });
  assert.equal(calls[0].opts.headers.Key, 'K');
  assert.equal(d.iocs.length, 2);
  assert.equal(d.events.length, 1);
  assert.equal(d.events[0].srcCountry, 'NL');
  assert.equal(d.events[0].dstCountry, null);
});

test('OTX: pulses → IOCs, adversaries and target-only events', async () => {
  mockFetch([[/pulses\/subscribed/, { body: { results: [{ id: 'p1', name: 'Campaign X ransomware', adversary: 'GroupY', author_name: 'a', modified: '2026-11-26T00:00:00', tags: ['ransomware'], targeted_countries: ['France', 'Japan'], industries: ['Finance'], malware_families: [{ display_name: 'FamZ' }],
    indicators: [{ id: 1, indicator: '198.51.100.1', type: 'IPv4', created: '2026-11-26T00:00:00' }, { id: 2, indicator: 'x.example', type: 'domain' }, { id: 3, indicator: 'ignored', type: 'Mutex' }] }] } }]]);
  const d = await byId.otx.fetch({ key: 'K' });
  assert.equal(calls[0].opts.headers['X-OTX-API-KEY'], 'K');
  assert.equal(d.iocs.length, 2);
  assert.equal(d.iocs[0].category, 'APT Activity');
  assert.equal(d.adversaries[0].name, 'GroupY');
  assert.deepEqual(d.events.map((e) => e.dstCountryName), ['France', 'Japan']);
  assert.ok(d.events.every((e) => e.srcCountry === null), 'no origin invented');
});

test('Cloudflare Radar: L7/L3 origin→target pairs, partial failure tolerated', async () => {
  mockFetch([[/layer7/, { body: { success: true, result: { top_0: [{ originCountryAlpha2: 'US', originCountryName: 'United States', targetCountryAlpha2: 'DE', targetCountryName: 'Germany', value: '12.5' }] } } }],
    [/layer3/, { status: 500, body: {} }]]);
  const d = await byId['cloudflare-radar'].fetch({ key: 'T' });
  assert.equal(calls[0].opts.headers.Authorization, 'Bearer T');
  assert.equal(d.events.length, 1);
  assert.equal(d.events[0].severity, 'critical');
  assert.equal(d.events[0].kind, 'aggregate');
  assert.match(d.meta.partialError, /HTTP 500/);
});

test('Cloudflare Radar: total failure rejects', async () => {
  mockFetch([[/radar/, { status: 403, body: {} }]]);
  await assert.rejects(byId['cloudflare-radar'].fetch({ key: 'T' }), /HTTP 403/);
});

test('httpRequest timeout is enforced', async () => {
  const { httpRequest } = require('../server/lib/util');
  global.fetch = (url, { signal }) => new Promise((_, rej) => signal.addEventListener('abort', () => { const e = new Error('aborted'); e.name = 'AbortError'; rej(e); }));
  await assert.rejects(httpRequest('https://x.invalid', { timeoutMs: 50 }), /Timeout after 50 ms/);
});

test('IOC type detection', () => {
  assert.equal(detectIocType('8.8.8.8'), 'ip');
  assert.notEqual(detectIocType('999.1.1.1'), 'ip');
  assert.equal(detectIocType('evil.example.com'), 'domain');
  assert.equal(detectIocType('https://a.b/c?d'), 'url');
  assert.equal(detectIocType('d41d8cd98f00b204e9800998ecf8427e'), 'md5');
  assert.equal(detectIocType('a'.repeat(64)), 'sha256');
  assert.equal(detectIocType('cve-2024-3400'), 'cve');
  assert.equal(detectIocType('not an ioc'), null);
});

test('every connector declares the contract', () => {
  for (const c of api) {
    assert.ok(c.id && c.name && c.homepage, c.id);
    assert.equal(typeof c.fetch, 'function');
    assert.ok(c.intervalMs >= 5 * 60 * 1000, `${c.id} polls too often`);
    if (c.requiresKey) assert.ok(c.envKey, `${c.id} needs envKey`);
  }
});
