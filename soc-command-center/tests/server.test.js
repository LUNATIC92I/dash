'use strict';
/**
 * Proxy integration tests: the real server process is started with mocked upstream providers
 * (tests/fixtures/mock-upstream.js) and an isolated cache directory.
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const os = require('os');
const net = require('net');
const crypto = require('crypto');

const ROOT = path.resolve(__dirname, '..');

function freePort() { return new Promise((r) => { const s = net.createServer().listen(0, () => { const p = s.address().port; s.close(() => r(p)); }); }); }

async function startServer(extraEnv = {}) {
  const port = await freePort();
  const cache = fs.mkdtempSync(path.join(os.tmpdir(), 'soc-cache-'));
  const proc = spawn(process.execPath, ['-r', path.join(__dirname, 'fixtures/mock-upstream.js'), path.join(ROOT, 'server/server.js')], {
    env: { ...process.env, PORT: String(port), HOST: '127.0.0.1', CACHE_DIR: cache, MANUAL_REFRESH_COOLDOWN_MS: '1500', ...extraEnv }, stdio: ['ignore', 'pipe', 'pipe'],
  });
  let out = ''; proc.stdout.on('data', (d) => (out += d)); proc.stderr.on('data', (d) => (out += d));
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 50; i++) { try { await fetch(base + '/api/health'); break; } catch { await new Promise((r) => setTimeout(r, 100)); } }
  return { base, port, proc, cache, log: () => out, stop: () => new Promise((r) => { proc.once('exit', r); proc.kill('SIGTERM'); }) };
}
const waitFor = async (fn, ms = 6000) => { const t = Date.now(); while (Date.now() - t < ms) { const v = await fn(); if (v) return v; await new Promise((r) => setTimeout(r, 150)); } throw new Error('timeout'); };

test('proxy end-to-end', async (t) => {
  const srv = await startServer();
  t.after(() => srv.stop());
  const j = async (p, o) => { const r = await fetch(srv.base + p, o); return { status: r.status, headers: r.headers, body: await r.json().catch(() => null) }; };

  await t.test('health', async () => { const r = await j('/api/health'); assert.equal(r.status, 200); assert.equal(r.body.ok, true); });

  await t.test('all collectors sync and API keys never leak', async () => {
    const r = await waitFor(async () => { const x = await j('/api/sources'); return x.body.sources.every((s) => s.status === 'ok') && x; });
    assert.equal(r.body.sources.length, 6);
    assert.equal(r.body.links.length, 3);
    const raw = JSON.stringify(r.body);
    assert.ok(!raw.includes('FAKE-TEST-KEY'), 'secret leaked in /api/sources');
    for (const s of r.body.sources) assert.ok(s.lastSync, s.id + ' lastSync');
  });

  await t.test('normalised source payloads', async () => {
    const cf = await j('/api/source/cloudflare-radar');
    assert.equal(cf.body.data.events.length, 4);
    assert.ok(cf.body.data.events.every((e) => e.srcCountry && e.dstCountry && e.kind === 'aggregate'));
    const tf = await j('/api/source/threatfox');
    assert.equal(tf.body.data.iocs[0].value, '198.51.100.77');
    assert.ok(!JSON.stringify(tf.body).includes('FAKE-TEST-KEY'));
    assert.equal((await j('/api/source/nope')).status, 404);
  });

  await t.test('IOC search: cache + live lookups', async () => {
    const r = await j('/api/ioc?q=' + encodeURIComponent('198.51.100.77'));
    assert.equal(r.body.type, 'ip');
    assert.ok(r.body.results.some((x) => x.via === 'cache' && x.source === 'ThreatFox'));
    assert.ok(r.body.results.some((x) => x.via === 'live' && x.source === 'AbuseIPDB'));
    assert.ok(r.body.lookups.length >= 3);
    const cve = await j('/api/ioc?q=CVE-2026-0001');
    assert.equal(cve.body.results[0].source, 'CISA KEV');
    const bad = await j('/api/ioc?q=hello%20world');
    assert.match(bad.body.error, /Unrecognised/);
    assert.equal((await j('/api/ioc')).status, 400);
  });

  await t.test('manual refresh + cooldown', async () => {
    const r1 = await j('/api/source/cisa-kev/refresh', { method: 'POST' });
    assert.equal(r1.status, 200);
    assert.equal(r1.body.source.version >= 2, true);
    const r2 = await j('/api/source/cisa-kev/refresh', { method: 'POST' });
    assert.equal(r2.status, 429);
  });

  await t.test('static files + security', async () => {
    const idx = await fetch(srv.base + '/');
    assert.equal(idx.status, 200);
    assert.match(idx.headers.get('content-security-policy'), /default-src 'self'/);
    assert.equal(idx.headers.get('x-content-type-options'), 'nosniff');
    for (const p of ['/server/server.js', '/.env', '/.env.example', '/server/cache/cisa-kev.json', '/%2e%2e/%2e%2e/etc/passwd', '/..%2f..%2fetc%2fpasswd', '/tests/server.test.js', '/.git/config'])
      assert.equal((await fetch(srv.base + p)).status, 404, p);
    assert.equal((await fetch(srv.base + '/js/app.js')).status, 200);
    assert.equal((await fetch(srv.base + '/', { method: 'POST' })).status, 405);
  });

  await t.test('WebSocket handshake + hello', async () => {
    const msg = await new Promise((resolve, reject) => {
      const sock = net.connect(srv.port, '127.0.0.1');
      const key = crypto.randomBytes(16).toString('base64');
      sock.write(`GET /ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: ${key}\r\nSec-WebSocket-Version: 13\r\n\r\n`);
      let buf = Buffer.alloc(0);
      sock.on('data', (d) => {
        buf = Buffer.concat([buf, d]);
        const s = buf.toString('latin1'); const i = s.indexOf('\r\n\r\n');
        if (i < 0) return;
        assert.match(s, /101 Switching Protocols/);
        const accept = crypto.createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
        assert.ok(s.includes(accept));
        const frame = buf.slice(i + 4); if (frame.length < 4) return;
        let len = frame[1] & 0x7f, off = 2; if (len === 126) { len = frame.readUInt16BE(2); off = 4; }
        if (frame.length < off + len) return;
        sock.destroy(); resolve(JSON.parse(frame.slice(off, off + len).toString()));
      });
      sock.on('error', reject); setTimeout(() => reject(new Error('ws timeout')), 4000);
    });
    assert.equal(msg.type, 'hello');
    assert.ok(Array.isArray(msg.sources));
  });
});

test('provider outage: error status, backoff, stale data kept across restart', async (t) => {
  // first run: populate cache
  let srv = await startServer();
  const cacheDir = srv.cache;
  await waitFor(async () => (await (await fetch(srv.base + '/api/sources')).json()).sources.every((s) => s.status === 'ok'));
  await srv.stop();
  // second run: same cache, ThreatFox down, interval elapsed forced by deleting lastSync freshness
  const f = path.join(cacheDir, 'threatfox.json');
  const c = JSON.parse(fs.readFileSync(f, 'utf8')); c.lastSync = new Date(Date.now() - 3600e3).toISOString(); fs.writeFileSync(f, JSON.stringify(c));
  srv = await startServer({ CACHE_DIR: cacheDir, MOCK_FAIL: 'threatfox' });
  t.after(() => srv.stop());
  const tf = await waitFor(async () => { const s = (await (await fetch(srv.base + '/api/sources')).json()).sources.find((x) => x.id === 'threatfox'); return s.status === 'error' && s; });
  assert.match(tf.error, /HTTP 503/);
  assert.equal(tf.stale, true, 'stale cached data must still be served');
  assert.ok(Date.parse(tf.nextSync) > Date.now(), 'retry scheduled (backoff)');
  const data = await (await fetch(srv.base + '/api/source/threatfox')).json();
  assert.equal(data.data.iocs.length, 3);
  const others = (await (await fetch(srv.base + '/api/sources')).json()).sources.filter((x) => x.id !== 'threatfox');
  assert.ok(others.every((s) => s.status === 'ok'), 'one failing source does not affect others');
});

test('unconfigured keys → sources disabled, KEV still works', async (t) => {
  const port = await freePort();
  const cache = fs.mkdtempSync(path.join(os.tmpdir(), 'soc-cache-'));
  // preload that mocks fetch but provides no keys
  const pre = path.join(cache, 'nokeys.js');
  fs.writeFileSync(pre, `require(${JSON.stringify(path.join(__dirname, 'fixtures/mock-upstream.js'))}); for (const k of ['ABUSECH_AUTH_KEY','ABUSEIPDB_API_KEY','OTX_API_KEY','CLOUDFLARE_API_TOKEN']) delete process.env[k];`);
  const proc = spawn(process.execPath, ['-r', pre, path.join(ROOT, 'server/server.js')], { env: { ...process.env, PORT: String(port), CACHE_DIR: cache, ABUSECH_AUTH_KEY: '', ABUSEIPDB_API_KEY: '', OTX_API_KEY: '', CLOUDFLARE_API_TOKEN: '' }, stdio: 'ignore' });
  t.after(() => proc.kill());
  const base = `http://127.0.0.1:${port}`;
  const r = await waitFor(async () => { try { const x = await (await fetch(base + '/api/sources')).json(); return x.sources.find((s) => s.id === 'cisa-kev').status === 'ok' && x; } catch { return false; } });
  const disabled = r.sources.filter((s) => s.status === 'disabled').map((s) => s.id).sort();
  assert.deepEqual(disabled, ['abuseipdb', 'cloudflare-radar', 'otx', 'threatfox', 'urlhaus']);
  const ref = await fetch(base + '/api/source/otx/refresh', { method: 'POST' });
  assert.equal(ref.status, 409);
});
