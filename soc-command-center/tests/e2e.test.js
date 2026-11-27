'use strict';
/**
 * End-to-end browser tests (Playwright + Chromium).
 * The proxy runs with mocked upstream providers so every connector path is exercised offline.
 * Screenshots are written to screenshots/ (SCREENSHOTS=1).
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const os = require('os');
const net = require('net');
let chromium;
try { ({ chromium } = require('playwright')); } catch { /* skipped below */ }

const ROOT = path.resolve(__dirname, '..');
const SHOTS = path.join(ROOT, 'screenshots');
const wantShots = process.env.SCREENSHOTS === '1';
const freePort = () => new Promise((r) => { const s = net.createServer().listen(0, () => { const p = s.address().port; s.close(() => r(p)); }); });

function start(port, cache) {
  const proc = spawn(process.execPath, ['-r', path.join(__dirname, 'fixtures/mock-upstream.js'), path.join(ROOT, 'server/server.js')], { env: { ...process.env, PORT: String(port), CACHE_DIR: cache, MANUAL_REFRESH_COOLDOWN_MS: '500' }, stdio: 'ignore' });
  return proc;
}
async function waitHttp(url) { for (let i = 0; i < 80; i++) { try { await fetch(url); return; } catch { await new Promise((r) => setTimeout(r, 100)); } } throw new Error('server not up'); }

test('SOC Command Center E2E', { skip: !chromium && 'playwright not installed', timeout: 240000 }, async (t) => {
  const port = await freePort();
  const cache = fs.mkdtempSync(path.join(os.tmpdir(), 'soc-e2e-'));
  let proc = start(port, cache);
  const base = `http://127.0.0.1:${port}`;
  await waitHttp(base + '/api/health');
  await new Promise((r) => setTimeout(r, 2500)); // let collectors run once
  const browser = await chromium.launch();
  t.after(async () => { await browser.close(); proc.kill(); });
  if (wantShots) fs.mkdirSync(SHOTS, { recursive: true });

  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error' && !/fonts\.g|ERR_TUNNEL|ERR_NAME|ERR_INTERNET|net::ERR|Failed to load resource/.test(m.text())) errors.push(m.text()); });
  await page.addInitScript(() => { try { localStorage.clear(); } catch { /* */ } });
  await page.goto(base + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.SOC && SOC.store.sources.size === 6 && SOC.store.feed.some((f) => f.source === 'ThreatFox'), null, { timeout: 15000 });
  const ev = (fn, arg) => page.evaluate(fn, arg);

  await t.test('all modules boot without JS error', async () => {
    const h = await ev(() => SOC.health.modules);
    assert.ok(Object.values(h).every((v) => v === 'ok'), JSON.stringify(h));
    assert.deepEqual(errors, []);
    await page.waitForSelector('#boot', { state: 'detached', timeout: 5000 });
  });

  await t.test('real-time clock ticks and matches Intl for each timezone', async () => {
    const a = await page.textContent('#clock-local');
    await page.waitForTimeout(2100);
    const b = await page.textContent('#clock-local');
    assert.notEqual(a, b, 'clock must change');
    assert.match(b, /^\d{2}:\d{2}:\d{2}$/);
    const r = await ev(() => {
      const now = new Date();
      const f = (tz) => new Intl.DateTimeFormat('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }).format(now);
      return { utcShown: document.getElementById('clock-utc').textContent, utc: f('UTC'), world: [...document.querySelectorAll('.wclock')].map((w) => [w.querySelector('.wclock-label').textContent, w.querySelector('.wclock-time').textContent]), tokyo: f('Asia/Tokyo'), ny: f('America/New_York'), abj: f('Africa/Abidjan') };
    });
    const sec = (s) => s.split(':').reduce((a, x) => a * 60 + +x, 0);
    assert.ok(Math.abs(sec(r.utcShown) - sec(r.utc)) <= 1, `UTC ${r.utcShown} vs ${r.utc}`);
    assert.deepEqual(r.world.map((w) => w[0]), ['ABIDJAN', 'UTC', 'NEW YORK', 'LONDON', 'TOKYO']);
    assert.ok(Math.abs(sec(r.world[4][1]) - sec(r.tokyo)) <= 1);
    assert.ok(Math.abs(sec(r.world[2][1]) - sec(r.ny)) <= 1);
    assert.ok(Math.abs(sec(r.world[0][1]) - sec(r.abj)) <= 1);
    assert.match(await page.textContent('#clock-uptime'), /^\d{2}:\d{2}:\d{2}$/);
  });

  await t.test('TI sources: all 6 connectors synced, header indicator, last sync shown', async () => {
    await page.waitForFunction(() => document.querySelector('#ti-indicator .ti-text').textContent === 'TI SOURCES 6/6', null, { timeout: 10000 });
    assert.equal(await page.locator('#sources-list .src-ok').count(), 6);
    assert.equal(await page.locator('#sources-list .src-link').count(), 3);
    assert.match(await page.textContent('#sources-list'), /Last sync/);
    assert.notEqual(await page.textContent('#last-sync'), '—');
    await page.click('#sources-list [data-refresh="cisa-kev"]');
    await page.waitForSelector('.toast-ok, .toast-warn', { timeout: 8000 });
  });

  await t.test('threat map: real aggregates, animated arcs, marker click opens detail', async () => {
    await ev(() => SOC.sim.setDemo(false));
    const s = await ev(() => ({ cf: SOC.store.visibleMapEvents().filter((e) => e.source === 'Cloudflare Radar').length, otx: SOC.store.visibleMapEvents().filter((e) => e.kind === 'report-target').length }));
    assert.equal(s.cf, 4);
    assert.equal(s.otx, 2, 'OTX targeted countries resolved (incl. Côte d\'Ivoire)');
    await page.waitForTimeout(2500);
    const lit = await ev(() => { const c = document.getElementById('fx-canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; });
    assert.ok(lit > 200, 'FX canvas draws arcs/ripples (' + lit + ' px)');
    const pt = await ev(() => { const m = SOC.map._map(); let p = null; m.eachLayer((l) => { if (!p && l instanceof L.CircleMarker) { const c = m.latLngToContainerPoint(l.getLatLng()); const r = m.getContainer().getBoundingClientRect(); p = { x: r.left + c.x, y: r.top + c.y }; } }); return p; });
    assert.ok(pt);
    await page.mouse.click(pt.x, pt.y);
    await page.waitForSelector('#detail.open', { timeout: 3000 });
    const txt = await page.textContent('#detail');
    for (const k of ['Threat type', 'Source IP', 'Destination IP', 'Origin country', 'Targeted country', 'Date / time', 'Criticality', 'Information source', 'Technical description']) assert.ok(txt.includes(k), k);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#detail.open').count(), 0);
  });

  await t.test('map filters, counters, zoom, reset, basemap, country click', async () => {
    const before = Number(await page.textContent('#map-count'));
    await page.click('#map-filters [data-cat="DDoS"]', { modifiers: ['Shift'] });
    await page.waitForTimeout(600);
    const f = await ev(() => SOC.map.filters());
    assert.deepEqual(f, ['DDoS']);
    assert.equal(Number(await page.textContent('#map-count')), 4);
    assert.ok(before >= 4);
    await page.click('#map-filters [data-cat="__all"]');
    assert.equal((await ev(() => SOC.map.filters())).length, 11);
    const z0 = await ev(() => SOC.map._map().getZoom());
    await page.click('.leaflet-control-zoom-in'); await page.waitForTimeout(500);
    assert.ok((await ev(() => SOC.map._map().getZoom())) > z0);
    await page.click('#btn-map-reset'); await page.waitForTimeout(1200);
    await page.click('#btn-basemap');
    assert.equal(await page.getAttribute('#btn-basemap', 'aria-pressed'), 'true');
    await page.click('#btn-basemap');
    assert.equal(await page.getAttribute('#btn-basemap', 'aria-pressed'), 'false');
    await page.click('#top-targets li[data-iso]');
    await page.waitForSelector('#detail.open'); assert.match(await page.textContent('#detail'), /Events targeting/);
    await page.click('#detail .detail-close');
  });

  await t.test('live events: search, severity filter, pause/resume, detail, CSV', async () => {
    await page.fill('#feed-search', 'CVE-2026-0001');
    await page.waitForTimeout(400);
    assert.equal(await page.locator('#feed-list .ev').count(), 1);
    await page.click('#feed-list .ev');
    await page.waitForSelector('#detail.open');
    for (const k of ['Event ID', 'Timestamp', 'Severity', 'Source', 'Status']) assert.ok((await page.textContent('#detail')).includes(k));
    await page.click('#detail .detail-close');
    await page.fill('#feed-search', '');
    await page.click('#feed-sev [data-sev="critical"]', { modifiers: ['Shift'] });
    await page.waitForTimeout(300);
    const sevs = await page.$$eval('#feed-list .ev', (els) => [...new Set(els.map((e) => [...e.classList].find((c) => c.startsWith('sev-'))))]);
    assert.deepEqual(sevs, ['sev-critical']);
    for (const s of ['high', 'medium', 'low', 'info']) await page.click(`#feed-sev [data-sev="${s}"]`);
    await page.click('#btn-feed-pause');
    assert.equal(await ev(() => SOC.alerts.isPaused()), true);
    await ev(() => SOC.store.addFeed([{ id: 'e2e-buffer', ts: Date.now(), severity: 'high', category: 'Malware', title: 'buffered', description: 'x', source: 'test' }]));
    assert.match(await page.textContent('#btn-feed-pause'), /RESUME \(1 new\)/);
    await page.click('#btn-feed-pause');
    await page.waitForTimeout(200);
    assert.match(await page.textContent('#feed-list'), /buffered/);
    await page.click('#btn-feed-autoscroll');
    assert.equal(await page.getAttribute('#btn-feed-autoscroll', 'aria-pressed'), 'false');
    await page.click('#btn-feed-autoscroll');
    const [dl] = await Promise.all([page.waitForEvent('download'), page.click('#btn-feed-export')]);
    assert.match(dl.suggestedFilename(), /^soc-events-.*\.csv$/);
  });

  await t.test('attack intelligence: tabs, IOC search with source/date/confidence', async () => {
    for (const tab of ['latest', 'iocs', 'malware', 'apt', 'vulns']) {
      await page.click(`#intel-tabs [data-tab="${tab}"]`);
      assert.ok((await page.textContent('#intel-body')).length > 10, tab);
    }
    assert.match(await page.textContent('#intel-body'), /CVE-2026-0001/);
    await page.click('#intel-tabs [data-tab="apt"]'); assert.match(await page.textContent('#intel-body'), /FixtureGroup/);
    await page.click('#intel-tabs [data-tab="iocs"]'); await page.click('[data-ioctype="hash"]');
    assert.equal(await page.locator('#intel-body .intel-row').count(), 1);
    await page.click('#intel-body .intel-row'); await page.waitForSelector('#detail.open'); await page.click('#detail .detail-close');
    await page.click('#intel-tabs [data-tab="search"]');
    await page.fill('#ioc-input', '198.51.100.77');
    await page.click('#ioc-form button');
    await page.waitForSelector('#ioc-results .res', { timeout: 10000 });
    const txt = await page.textContent('#ioc-results');
    for (const k of ['ThreatFox', 'AbuseIPDB', 'Confidence', 'Date', 'Source']) assert.ok(txt.includes(k), k);
  });

  await t.test('terminal commands', async () => {
    const run = async (c) => { await page.fill('#term-input', c); await page.press('#term-input', 'Enter'); await page.waitForTimeout(250); return page.textContent('#term-out'); };
    assert.match(await run('help'), /available commands/);
    assert.match(await run('status'), /PLATFORM STATUS[\s\S]*Proxy API[\s\S]*ONLINE/);
    assert.match(await run('threats'), /THREAT LANDSCAPE/);
    assert.match(await run('alerts 5'), /LATEST ALERTS/);
    assert.match(await run('critical'), /CRITICAL ALERTS/);
    assert.match(await run('sources'), /CISA KEV Catalog[\s\S]*OK/);
    assert.match(await run('clock'), /TOKYO/);
    assert.match(await run('foobar'), /command not found/);
    await run('clear');
    assert.equal((await page.textContent('#term-out')).trim(), '');
    assert.match(await run('ioc CVE-2026-0001'), /CISA KEV/);
    await page.press('#term-input', 'ArrowUp');
    assert.equal(await page.inputValue('#term-input'), 'ioc CVE-2026-0001');
    await page.fill('#term-input', 'sta'); await page.press('#term-input', 'Tab');
    assert.equal(await page.inputValue('#term-input'), 'status ');
    await page.fill('#term-input', '');
  });

  await t.test('demo mode: every scenario feeds map, stats and stream, always SIMULATED', async () => {
    await page.click('#btn-demo');
    assert.equal(await page.isVisible('#demo-badge'), true);
    for (const k of ['ddos', 'phishing', 'malware', 'ransomware', 'exfiltration', 'c2']) await page.click(`#sim-buttons [data-scenario="${k}"]`);
    await page.waitForTimeout(9000);
    const r = await ev(() => ({
      simFeed: SOC.store.feed.filter((f) => f.simulated).length, simMap: SOC.store.visibleMapEvents().filter((e) => e.simulated).length,
      inc: [...SOC.store.incidents.values()].length, unlabeled: SOC.store.feed.filter((f) => f.simulated && f.source !== 'SIMULATION').length,
      simWithoutNote: SOC.store.feed.filter((f) => f.simulated && !/SIMULATED/.test(f.description)).length, metrics: SOC.metrics.compute(),
      docIps: SOC.store.visibleIocs().filter((i) => i.simulated && i.type === 'ip').every((i) => /^(192\.0\.2|198\.51\.100|203\.0\.113)\./.test(i.value)),
    }));
    assert.ok(r.simFeed > 20 && r.simMap > 30, JSON.stringify(r));
    assert.ok(r.inc >= 6);
    assert.equal(r.unlabeled, 0); assert.equal(r.simWithoutNote, 0);
    assert.ok(r.metrics.open.sim + r.metrics.resolved.sim >= 6 && r.metrics.open.real === 0);
    assert.ok(r.docIps, 'simulated IPs use RFC 5737 ranges only');
    assert.ok((await page.locator('#feed-list .ev.is-sim .sim-badge').count()) > 0);
    // scope REAL hides all simulated
    await page.click('#scope [data-scope="real"]'); await page.waitForTimeout(400);
    assert.equal(await page.locator('#feed-list .ev.is-sim').count(), 0);
    assert.equal(await page.textContent('#map-sim-count'), '0');
    await page.click('#scope [data-scope="all"]');
    // incidents list + resolve via metric card
    await page.click('[data-metric="open"]'); await page.waitForSelector('#detail.open');
    assert.match(await page.textContent('#detail'), /INC-/);
    await page.click('#detail .detail-close');
    await page.selectOption('#sim-intensity', '2.5');
    await page.click('#btn-sim-stop');
    if (wantShots) await page.screenshot({ path: path.join(SHOTS, 'demo-1920x1080.png') });
    await page.click('#btn-demo');
    const left = await ev(() => SOC.store.feed.filter((f) => f.simulated).length + SOC.store.visibleMapEvents().filter((e) => e.simulated).length + SOC.store.incidents.size);
    assert.equal(left, 0, 'DEMO off purges all simulated data');
    assert.equal(await page.isVisible('#demo-badge'), false);
  });

  await t.test('toolbar: anim pause, compact, collapse panels, refresh rate, scope, help, fullscreen', async () => {
    await page.click('#btn-anim'); assert.equal(await ev(() => SOC.anim.paused), true);
    await page.click('#btn-anim'); assert.equal(await ev(() => SOC.anim.paused), false);
    await page.click('#btn-compact'); assert.ok(await ev(() => document.body.classList.contains('compact')));
    await page.click('#btn-compact');
    for (const side of ['left', 'right']) {
      await page.click(`.panel-head [data-collapse="${side}"]`); assert.ok(await ev((s) => document.body.classList.contains('collapse-' + s), side));
      await page.click(`.rail[data-collapse="${side}"]`); assert.ok(!(await ev((s) => document.body.classList.contains('collapse-' + s), side)));
    }
    await page.click('[data-collapse="bottom"]'); assert.ok(await ev(() => document.body.classList.contains('collapse-bottom'))); await page.click('[data-collapse="bottom"]');
    await page.click('[data-collapse="terminal"]'); assert.ok(await ev(() => document.body.classList.contains('collapse-terminal'))); await page.click('[data-collapse="terminal"]');
    await page.selectOption('#refresh-rate', '15'); assert.equal(await ev(() => SOC.ui.refreshSec()), 15);
    await page.click('#scope [data-scope="sim"]'); assert.equal(await ev(() => SOC.store.scope), 'sim'); await page.click('#scope [data-scope="all"]');
    await page.click('#btn-help'); await page.waitForSelector('#detail.open'); await page.keyboard.press('Escape');
    await page.click('#btn-fullscreen'); await page.waitForTimeout(400);
    if (await ev(() => !!document.fullscreenElement)) await page.click('#btn-fullscreen');
    await page.click('#btn-term-follow'); assert.ok(await ev(() => document.body.classList.contains('term-follow')));
    await page.keyboard.press('p'); assert.equal(await ev(() => SOC.anim.paused), true); await page.keyboard.press('p');
    await page.click('[data-metric="ips"]'); assert.ok(await page.locator('#intel-tabs [data-tab="iocs"].on').count());
  });

  await t.test('charts render with data and are interactive', async () => {
    await page.evaluate(() => document.getElementById('charts').scrollIntoView());
    await page.waitForTimeout(3200);
    const c = await ev(() => Object.fromEntries(Object.entries(SOC.charts._charts).map(([k, ch]) => [k, ch.data.datasets.reduce((a, d) => a + d.data.reduce((x, y) => x + (+y || 0), 0), 0)])));
    for (const [k, v] of Object.entries(c)) assert.ok(v > 0, `${k} has data`);
    assert.equal(Object.keys(c).length, 7);
  });

  await t.test('API outage → offline indicator, cached data kept, recovery on restart', async () => {
    proc.kill(); await new Promise((r) => setTimeout(r, 400));
    await ev(() => SOC.intel.sync());
    await page.waitForFunction(() => document.getElementById('live-status').dataset.state === 'offline', null, { timeout: 10000 });
    assert.ok(await ev(() => SOC.store.iocs.size > 0), 'data still displayed');
    assert.deepEqual(errors, [], 'no uncaught error while offline');
    proc = start(port, cache); await waitHttp(base + '/api/health');
    await ev(() => { SOC.api.breakers.clear(); return SOC.intel.sync(); });
    await page.waitForFunction(() => SOC.api.status.online === true, null, { timeout: 10000 });
    await page.waitForFunction(() => document.getElementById('live-status').dataset.state !== 'offline', null, { timeout: 30000 });
  });

  await t.test('responsive: no horizontal overflow from 4K to tablet', async () => {
    for (const [w, h] of [[3840, 2160], [2560, 1440], [1920, 1080], [1366, 768], [1024, 768], [768, 1024]]) {
      await page.setViewportSize({ width: w, height: h });
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.waitForTimeout(700);
      const o = await ev(() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth, mapH: document.getElementById('threat-map').getBoundingClientRect().height }));
      assert.ok(o.sw <= o.iw + 1, `${w}x${h} overflow ${o.sw} > ${o.iw}`);
      assert.ok(o.mapH > 250, `${w}x${h} map visible (${o.mapH}px)`);
      if (wantShots) await page.screenshot({ path: path.join(SHOTS, `view-${w}x${h}.png`) });
    }
    await page.setViewportSize({ width: 1920, height: 1080 });
  });

  await t.test('prefers-reduced-motion respected', async () => {
    const p2 = await browser.newPage({ reducedMotion: 'reduce' });
    await p2.goto(base + '/');
    await p2.waitForFunction(() => window.SOC && SOC.health && Object.keys(SOC.health.modules).length === 9);
    assert.equal(await p2.evaluate(() => SOC.anim.reducedMotion), true);
    assert.ok(await p2.evaluate(() => document.body.classList.contains('reduced-motion')));
    await p2.close();
  });

  await t.test('file:// without proxy: degrades gracefully, demo works', async () => {
    const p3 = await browser.newPage();
    const errs = []; p3.on('pageerror', (e) => errs.push(e.message));
    await p3.goto('file://' + path.join(ROOT, 'index.html'));
    await p3.waitForFunction(() => window.SOC && SOC.health && Object.keys(SOC.health.modules).length === 9);
    assert.ok(await p3.evaluate(() => Object.values(SOC.health.modules).every((v) => v === 'ok')));
    await p3.evaluate(() => SOC.sim.launch('ddos')); await p3.waitForTimeout(2000);
    assert.ok(await p3.evaluate(() => SOC.store.feed.some((f) => f.simulated)));
    assert.match(await p3.textContent('#sources-list'), /Proxy unreachable/);
    assert.deepEqual(errs, []);
    await p3.close();
  });

  await t.test('no JS error during the whole session; timers cleaned on unload', async () => {
    assert.deepEqual(errors, []);
    const n = await ev(() => { window.dispatchEvent(new PageTransitionEvent('pagehide')); return SOC.timers.count(); });
    assert.equal(n, 0);
  });
});
