'use strict';
/**
 * SOC Command Center — secure proxy & collector (Node.js >= 18, zero dependencies).
 *
 *  - Serves the static dashboard.
 *  - Polls Threat Intelligence APIs server-side at intervals that respect each provider's limits.
 *  - Keeps API keys on the server (read from .env / environment), never sent to the browser.
 *  - Caches normalized data in memory + on disk, survives restarts, serves stale data on failure.
 *  - Pushes "source updated" notifications over WebSocket (/ws); clients fall back to polling.
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const { loadEnv, detectIocType, readJson, writeJson } = require('./lib/util');
const { WsHub } = require('./lib/websocket');
const connectors = require('./connectors');

const ROOT = path.resolve(__dirname, '..');
loadEnv(path.join(ROOT, '.env'));
loadEnv(path.join(__dirname, '.env'));

const CFG = {
  port: Number(process.env.PORT || 8080),
  host: process.env.HOST || '127.0.0.1',
  cacheDir: process.env.CACHE_DIR || path.join(__dirname, 'cache'),
  manualRefreshCooldownMs: Number(process.env.MANUAL_REFRESH_COOLDOWN_MS || 60000),
  lookupCacheMs: 30 * 60 * 1000,
  disableCollectors: process.env.DISABLE_COLLECTORS === '1',
};

const startedAt = Date.now();
const hub = new WsHub();
const log = (...a) => console.log(new Date().toISOString(), ...a);

/* ------------------------------------------------------------------ collectors */
const state = new Map(); // id -> { connector, status, lastSync, lastAttempt, error, data, version, failures, timer, nextSync }

function keyFor(c) { return c.envKey ? (process.env[c.envKey] || '').trim() : ''; }
function publicStatus(s) {
  const c = s.connector;
  return {
    id: c.id, name: c.name, homepage: c.homepage, type: 'api', requiresKey: c.requiresKey,
    configured: !c.requiresKey || !!keyFor(c), envKey: c.envKey, status: s.status, error: s.error,
    lastSync: s.lastSync, lastAttempt: s.lastAttempt, nextSync: s.nextSync, version: s.version,
    stale: !!(s.data && s.status === 'error'), intervalMs: c.intervalMs,
    counts: s.data ? { events: s.data.events.length, iocs: s.data.iocs.length, vulns: s.data.vulns.length, adversaries: s.data.adversaries.length } : null,
    meta: s.data ? s.data.meta : null,
  };
}

function schedule(s, delay) {
  clearTimeout(s.timer);
  s.nextSync = new Date(Date.now() + delay).toISOString();
  s.timer = setTimeout(() => collect(s), delay);
  s.timer.unref?.();
}

async function collect(s, manual = false) {
  const c = s.connector;
  if (s.inFlight) return s.inFlight;
  s.lastAttempt = new Date().toISOString();
  s.status = s.data ? s.status : 'syncing';
  s.inFlight = (async () => {
    try {
      const data = await c.fetch({ key: keyFor(c) });
      for (const k of ['events', 'iocs', 'vulns', 'adversaries']) if (!Array.isArray(data[k])) data[k] = [];
      s.data = data; s.status = 'ok'; s.error = data.meta && data.meta.partialError ? 'Partial: ' + data.meta.partialError : null;
      s.lastSync = new Date().toISOString(); s.version++; s.failures = 0;
      writeJson(path.join(CFG.cacheDir, `${c.id}.json`), { lastSync: s.lastSync, version: s.version, data });
      log(`[collect] ${c.id} ok (${data.iocs.length} iocs, ${data.events.length} events, ${data.vulns.length} vulns)${manual ? ' [manual]' : ''}`);
      schedule(s, c.intervalMs);
    } catch (e) {
      s.failures++; s.status = 'error'; s.error = e.message;
      const backoff = Math.min(c.intervalMs, 60000 * 2 ** Math.min(s.failures - 1, 6));
      log(`[collect] ${c.id} FAILED (${e.message}) — retry in ${Math.round(backoff / 1000)}s`);
      schedule(s, backoff);
    } finally {
      s.inFlight = null;
      hub.broadcast({ type: 'source', source: publicStatus(s) });
    }
  })();
  return s.inFlight;
}

function initCollectors() {
  for (const c of connectors.api) {
    const s = { connector: c, status: 'pending', lastSync: null, lastAttempt: null, error: null, data: null, version: 0, failures: 0, timer: null, nextSync: null, lastManual: 0 };
    state.set(c.id, s);
    const cached = readJson(path.join(CFG.cacheDir, `${c.id}.json`), null);
    if (cached && cached.data) { s.data = cached.data; s.lastSync = cached.lastSync; s.version = cached.version || 1; s.status = 'ok'; }
    if (c.requiresKey && !keyFor(c)) {
      s.status = s.data ? 'ok' : 'disabled';
      s.error = `Not configured: set ${c.envKey} in .env`;
      if (s.data) s.error += ' (showing cached data)';
      continue;
    }
    if (CFG.disableCollectors) { if (!s.data) s.status = 'disabled'; s.error = 'Collectors disabled (DISABLE_COLLECTORS=1)'; continue; }
    const age = s.lastSync ? Date.now() - Date.parse(s.lastSync) : Infinity;
    schedule(s, age >= c.intervalMs ? 500 + Math.random() * 1500 : c.intervalMs - age);
  }
}

/* ------------------------------------------------------------------ IOC search */
const lookupCache = new Map();

async function searchIoc(q) {
  const value = q.trim();
  const type = detectIocType(value);
  if (!type) return { query: value, type: null, error: 'Unrecognised indicator. Expected IPv4, domain, URL, MD5/SHA1/SHA256 or CVE-ID.', results: [] };
  const needle = value.toLowerCase();
  const results = [];
  // 1. local cache (all synchronized sources)
  for (const s of state.values()) {
    if (!s.data) continue;
    for (const i of s.data.iocs) {
      const v = String(i.value).toLowerCase();
      if (v === needle || (type === 'domain' && i.type === 'url' && v.includes('//' + needle)) || (i.host && i.host.toLowerCase() === needle)) results.push({ ...i, via: 'cache' });
    }
    if (type === 'cve') for (const v of s.data.vulns) if (v.cve.toLowerCase() === needle) results.push({ id: 'kev-' + v.cve, type: 'cve', value: v.cve, malware: null, threatType: v.name, category: 'Exploit', confidence: 100, firstSeen: v.dateAdded, tags: v.ransomware ? ['ransomware'] : [], reference: v.reference, source: v.source, description: v.description, via: 'cache' });
  }
  // 2. live lookups on configured connectors
  const lookups = [];
  for (const s of state.values()) {
    const c = s.connector;
    if (!c.lookup || (c.requiresKey && !keyFor(c))) continue;
    const ck = `${c.id}|${type}|${needle}`;
    const hit = lookupCache.get(ck);
    if (hit && Date.now() - hit.t < CFG.lookupCacheMs) { results.push(...hit.r); lookups.push({ source: c.name, status: 'cached' }); continue; }
    lookups.push(c.lookup({ key: keyFor(c) }, value, type)
      .then((r) => { const rr = r.map((x) => ({ ...x, via: 'live' })); lookupCache.set(ck, { t: Date.now(), r: rr }); results.push(...rr); return { source: c.name, status: 'ok', count: r.length }; })
      .catch((e) => ({ source: c.name, status: 'error', error: e.message })));
  }
  const lookupStatus = await Promise.all(lookups);
  if (lookupCache.size > 2000) lookupCache.clear();
  const seen = new Set();
  const dedup = results.filter((r) => { const k = `${r.source}|${r.value}|${r.threatType}`; if (seen.has(k)) return false; seen.add(k); return true; });
  return { query: value, type, results: dedup.slice(0, 100), lookups: lookupStatus };
}

/* ------------------------------------------------------------------ HTTP */
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.md': 'text/markdown; charset=utf-8', '.woff2': 'font/woff2' };
const SECURITY_HEADERS = {
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'no-referrer',
  'Permissions-Policy': 'geolocation=(), camera=(), microphone=()',
  'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https://*.basemaps.cartocdn.com; connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'self'",
};

const rate = new Map();
function rateLimited(ip, bucket, max) {
  const k = ip + bucket; const now = Date.now();
  const r = rate.get(k) || { t: now, n: 0 };
  if (now - r.t > 60000) { r.t = now; r.n = 0; }
  r.n++; rate.set(k, r);
  if (rate.size > 5000) rate.clear();
  return r.n > max;
}

function send(res, code, body, headers = {}) {
  const isObj = typeof body === 'object' && !Buffer.isBuffer(body);
  res.writeHead(code, { ...SECURITY_HEADERS, 'Content-Type': isObj ? 'application/json; charset=utf-8' : 'text/plain; charset=utf-8', 'Cache-Control': 'no-store', ...headers });
  res.end(isObj ? JSON.stringify(body) : body);
}

function serveStatic(req, res, pathname) {
  let rel = decodeURIComponent(pathname);
  if (rel === '/') rel = '/index.html';
  const file = path.normalize(path.join(ROOT, rel));
  const relToRoot = path.relative(ROOT, file);
  // Never expose the server code, secrets, caches, VCS data or dotfiles.
  if (relToRoot.startsWith('..') || /(^|[\\/])\./.test(relToRoot) || /^(server|tests|node_modules)([\\/]|$)/.test(relToRoot)) return send(res, 404, 'Not found');
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) return send(res, 404, 'Not found');
    res.writeHead(200, { ...SECURITY_HEADERS, 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Content-Length': st.size, 'Cache-Control': /assets[\\/]vendor/.test(relToRoot) ? 'public, max-age=86400' : 'no-cache' });
    if (req.method === 'HEAD') return res.end();
    fs.createReadStream(file).pipe(res);
  });
}

async function handle(req, res) {
  const url = new URL(req.url, 'http://localhost');
  const p = url.pathname;
  const ip = req.socket.remoteAddress || '?';
  if (!p.startsWith('/api/')) {
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, 'Method not allowed');
    return serveStatic(req, res, p);
  }
  if (rateLimited(ip, 'api', 600)) return send(res, 429, { error: 'Too many requests' });

  if (p === '/api/health') return send(res, 200, { ok: true, uptimeSec: Math.round((Date.now() - startedAt) / 1000), serverTime: new Date().toISOString(), websocket: true });
  if (p === '/api/sources') return send(res, 200, { serverTime: new Date().toISOString(), sources: [...state.values()].map(publicStatus), links: connectors.links.map((l) => ({ ...l, type: 'link' })) });

  let m = p.match(/^\/api\/source\/([a-z0-9-]+)$/);
  if (m && req.method === 'GET') {
    const s = state.get(m[1]);
    if (!s) return send(res, 404, { error: 'Unknown source' });
    return send(res, 200, { source: publicStatus(s), data: s.data || { events: [], iocs: [], vulns: [], adversaries: [], meta: null } });
  }
  m = p.match(/^\/api\/source\/([a-z0-9-]+)\/refresh$/);
  if (m && req.method === 'POST') {
    const s = state.get(m[1]);
    if (!s) return send(res, 404, { error: 'Unknown source' });
    const c = s.connector;
    if (c.requiresKey && !keyFor(c)) return send(res, 409, { error: `Source not configured (${c.envKey})`, source: publicStatus(s) });
    const wait = s.lastManual + CFG.manualRefreshCooldownMs - Date.now();
    if (wait > 0) return send(res, 429, { error: `Cooldown: retry in ${Math.ceil(wait / 1000)}s (protects provider rate limits)`, source: publicStatus(s) });
    s.lastManual = Date.now();
    await collect(s, true);
    return send(res, 200, { source: publicStatus(s) });
  }
  if (p === '/api/ioc' && req.method === 'GET') {
    if (rateLimited(ip, 'ioc', 30)) return send(res, 429, { error: 'IOC search rate limit (30/min)' });
    const q = (url.searchParams.get('q') || '').slice(0, 2048);
    if (!q.trim()) return send(res, 400, { error: 'Missing q' });
    return send(res, 200, await searchIoc(q));
  }
  return send(res, 404, { error: 'Not found' });
}

const server = http.createServer((req, res) => {
  handle(req, res).catch((e) => { log('[http] error', e); if (!res.headersSent) send(res, 500, { error: 'Internal error' }); });
});
server.requestTimeout = 30000;
hub.attach(server, '/ws', (sendOne) => sendOne({ type: 'hello', serverTime: new Date().toISOString(), sources: [...state.values()].map(publicStatus) }));

if (require.main === module) {
  initCollectors();
  server.listen(CFG.port, CFG.host, () => {
    log(`SOC Command Center listening on http://${CFG.host}:${CFG.port}`);
    for (const s of state.values()) log(`  - ${s.connector.id.padEnd(18)} ${s.status}${s.error ? ' · ' + s.error : ''}`);
  });
  const stop = () => { log('shutting down'); hub.close(); for (const s of state.values()) clearTimeout(s.timer); server.close(() => process.exit(0)); setTimeout(() => process.exit(0), 2000).unref(); };
  process.on('SIGINT', stop); process.on('SIGTERM', stop);
}

module.exports = { server, initCollectors, state, searchIoc, CFG };
