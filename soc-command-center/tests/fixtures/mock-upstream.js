'use strict';
/**
 * Test preload (node -r tests/fixtures/mock-upstream.js server/server.js):
 * replaces global fetch with provider-shaped fixtures so the full pipeline
 * (collector → proxy → browser) can be exercised offline with fake keys.
 * MOCK_FAIL=<connector-substring> makes that provider return HTTP 503.
 * NEVER used in production.
 */
const now = Date.now();
const iso = (msAgo) => new Date(now - msAgo).toISOString();
const abuseTs = (msAgo) => iso(msAgo).replace('T', ' ').slice(0, 19) + ' UTC';

const FIX = [
  [/cisa\.gov/, () => ({ catalogVersion: 'test', dateReleased: iso(0), count: 2, vulnerabilities: [
    { cveID: 'CVE-2026-0001', vendorProject: 'TestVendor', product: 'Gateway', vulnerabilityName: 'TestVendor Gateway RCE', dateAdded: iso(86400e3).slice(0, 10), shortDescription: 'Fixture vulnerability.', requiredAction: 'Apply updates.', dueDate: '2026-12-31', knownRansomwareCampaignUse: 'Known', cwes: ['CWE-78'] },
    { cveID: 'CVE-2025-0002', vendorProject: 'Other', product: 'App', vulnerabilityName: 'Other App SQLi', dateAdded: '2025-01-01', shortDescription: 'Old fixture.', requiredAction: 'Patch.', dueDate: '2025-02-01', knownRansomwareCampaignUse: 'Unknown', cwes: [] }] })],
  [/threatfox/, (url, opts) => {
    const b = JSON.parse(opts.body || '{}');
    if (b.query === 'search_ioc' || b.query === 'search_hash') return { query_status: 'ok', data: [{ id: '77', ioc: (b.search_term || b.hash) + (b.search_term && /^\d/.test(b.search_term) ? ':443' : ''), ioc_type: b.hash ? 'sha256_hash' : 'ip:port', threat_type: 'botnet_cc', threat_type_desc: 'Botnet C&C', malware_printable: 'FixtureBot', confidence_level: 100, first_seen: abuseTs(3600e3) }] };
    return { query_status: 'ok', data: [
      { id: '1001', ioc: '198.51.100.77:8443', ioc_type: 'ip:port', threat_type: 'botnet_cc', threat_type_desc: 'Botnet C&C', malware_printable: 'Cobalt Strike', confidence_level: 100, first_seen: abuseTs(1800e3), tags: ['c2'] },
      { id: '1002', ioc: 'fixture-payload.example', ioc_type: 'domain', threat_type: 'payload_delivery', malware_printable: 'LockBit', confidence_level: 80, first_seen: abuseTs(3600e3), tags: ['ransomware'] },
      { id: '1003', ioc: 'b'.repeat(64), ioc_type: 'sha256_hash', threat_type: 'payload', malware_printable: 'AgentTesla', confidence_level: 90, first_seen: abuseTs(7200e3), tags: [] }] };
  }],
  [/urlhaus-api.*urls\/recent/, () => ({ query_status: 'ok', urls: [{ id: '501', url: 'http://203.0.113.9/bins/x86', host: '203.0.113.9', url_status: 'online', threat: 'malware_download', tags: ['mirai', 'elf'], date_added: abuseTs(900e3), urlhaus_reference: 'https://urlhaus.abuse.ch/url/501/' }] })],
  [/urlhaus-api/, () => ({ query_status: 'no_results' })],
  [/abuseipdb.*blacklist/, () => ({ meta: { generatedAt: iso(0) }, data: [
    { ipAddress: '192.0.2.50', countryCode: 'NL', abuseConfidenceScore: 100, lastReportedAt: iso(600e3) },
    { ipAddress: '192.0.2.51', countryCode: 'BR', abuseConfidenceScore: 96, lastReportedAt: iso(900e3) }] })],
  [/abuseipdb.*check/, (url) => ({ data: { ipAddress: new URL(url).searchParams.get('ipAddress'), countryCode: 'NL', abuseConfidenceScore: 100, totalReports: 42, isp: 'Fixture ISP', usageType: 'Data Center', lastReportedAt: iso(600e3), isTor: false } })],
  [/otx.*pulses\/subscribed/, () => ({ results: [{ id: 'pulse1', name: 'Fixture phishing campaign against banks', adversary: 'FixtureGroup', author_name: 'tester', modified: iso(7200e3), created: iso(9000e3), tags: ['phishing'], targeted_countries: ['Côte d\'Ivoire', 'France'], industries: ['Finance'], malware_families: [], indicators: [{ id: 9, indicator: 'login-fixture.example', type: 'domain', created: iso(7000e3) }] }] })],
  [/otx.*indicators/, () => ({ pulse_info: { count: 0 } })],
  [/radar\/attacks\/layer7/, () => ({ success: true, result: { top_0: [
    { originCountryAlpha2: 'US', originCountryName: 'United States', targetCountryAlpha2: 'DE', targetCountryName: 'Germany', value: '14.2' },
    { originCountryAlpha2: 'BR', originCountryName: 'Brazil', targetCountryAlpha2: 'US', targetCountryName: 'United States', value: '4.1' },
    { originCountryAlpha2: 'ID', originCountryName: 'Indonesia', targetCountryAlpha2: 'SG', targetCountryName: 'Singapore', value: '1.3' }] } })],
  [/radar\/attacks\/layer3/, () => ({ success: true, result: { top_0: [{ originCountryAlpha2: 'CN', originCountryName: 'China', targetCountryAlpha2: 'HK', targetCountryName: 'Hong Kong', value: '9.0' }] } })],
];

for (const k of ['ABUSECH_AUTH_KEY', 'ABUSEIPDB_API_KEY', 'OTX_API_KEY', 'CLOUDFLARE_API_TOKEN']) process.env[k] = process.env[k] || 'FAKE-TEST-KEY-' + k;

global.fetch = async (url, opts = {}) => {
  url = String(url);
  const fail = process.env.MOCK_FAIL;
  if (fail && url.includes(fail)) return { ok: false, status: 503, statusText: 'Service Unavailable', json: async () => ({}), text: async () => 'mock outage' };
  for (const [re, fn] of FIX) if (re.test(url)) { const body = fn(url, opts); return { ok: true, status: 200, statusText: 'OK', json: async () => body, text: async () => JSON.stringify(body) }; }
  return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({}), text: async () => 'no fixture' };
};
