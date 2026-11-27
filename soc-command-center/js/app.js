/**
 * SOC Command Center — bootstrap.
 * Initialises every module in isolation (one failing module never blocks the others),
 * connects to the proxy (REST + WebSocket), and cleans up timers/listeners on unload.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const bootLog = document.getElementById('boot-log');
  const boot = (msg, ok = true) => { if (bootLog) bootLog.insertAdjacentHTML('beforeend', `<li class="${ok ? 'ok' : 'bad'}">${ok ? '▸' : '✖'} ${SOC.util.esc(msg)}</li>`); };
  SOC.health = { modules: {}, errors: [] };

  const MODULES = [
    ['Real-time clocks', () => SOC.clock.init()],
    ['UI controls', () => SOC.ui.init()],
    ['SOC metrics', () => SOC.metrics.init()],
    ['Live security events', () => SOC.alerts.init()],
    ['Threat intelligence', () => SOC.intel.init()],
    ['Global threat map', () => SOC.map.init()],
    ['Attack statistics', () => SOC.charts.init()],
    ['Simulation engine', () => SOC.sim.init()],
    ['SOC terminal', () => SOC.terminal.init()],
  ];

  let errorToasts = 0;
  window.addEventListener('error', (e) => {
    SOC.health.errors.push({ t: Date.now(), msg: e.message, src: e.filename + ':' + e.lineno });
    if (errorToasts++ < 3 && SOC.ui) SOC.ui.toast('UI error: ' + e.message, 'error');
  });
  window.addEventListener('unhandledrejection', (e) => { SOC.health.errors.push({ t: Date.now(), msg: String(e.reason && e.reason.message || e.reason) }); });

  function start() {
    for (const [name, fn] of MODULES) {
      try { fn(); SOC.health.modules[name] = 'ok'; boot(name); }
      catch (e) { SOC.health.modules[name] = 'error: ' + e.message; boot(`${name} — ${e.message}`, false); console.error(name, e); }
    }

    // Proxy connection
    if (SOC.api.hasProxy()) {
      boot('Connecting to Threat Intelligence proxy…');
      SOC.api.get('/api/health', { timeout: 6000, retries: 0 })
        .then((h) => { boot(`Proxy online (server uptime ${h.uptimeSec}s)`); SOC.api.connectWs(); })
        .catch((e) => { boot('Proxy unreachable — ' + e.message + ' (dashboard continues, demo mode available)', false); SOC.ui.toast('Threat Intelligence proxy unreachable — using cache / demo data. See README › Dépannage.', 'warn', 8000); SOC.api.connectWs(); })
        .finally(() => SOC.intel.sync());
    } else {
      boot('No proxy configured (file://). Set apiBase in config/config.js or run "npm start".', false);
      SOC.ui.toast('Opened without proxy: real TI sources unavailable. Run "npm start" (see README).', 'warn', 9000);
      SOC.bus.emit('intel:sources', { offline: true });
    }

    SOC.bus.on('api:status', (s) => {
      const live = document.getElementById('live-status');
      live.dataset.state = s.online ? (s.ws === 'open' ? 'live' : 'polling') : 'offline';
      live.querySelector('span').textContent = s.online ? (s.ws === 'open' ? 'LIVE' : 'LIVE · POLLING') : 'OFFLINE';
      live.title = s.online ? `Proxy online · WebSocket ${s.ws} · latency ${s.latencyMs ?? '?'} ms` : `Proxy offline: ${s.lastError}`;
      const ps = document.getElementById('platform-status');
      const errs = Object.values(SOC.health.modules).filter((v) => v !== 'ok').length;
      ps.dataset.state = errs ? 'degraded' : s.online ? 'ok' : 'degraded';
      ps.querySelector('span').textContent = errs ? 'PLATFORM DEGRADED' : s.online ? 'PLATFORM OPERATIONAL' : 'PLATFORM · TI OFFLINE';
    });

    const allOk = Object.values(SOC.health.modules).every((v) => v === 'ok');
    const overlay = document.getElementById('boot');
    setTimeout(() => { overlay.classList.add('done'); setTimeout(() => overlay.remove(), 700); }, SOC.anim.reducedMotion ? 200 : allOk ? 1300 : 3500);
  }

  function cleanup() {
    SOC.timers.clearAll();
    try { SOC.api.stopWs(); SOC.clock.destroy(); SOC.map.destroy(); SOC.sim.stopAll(); } catch { /* page is going away */ }
  }
  window.addEventListener('pagehide', cleanup);
  // Restored from back/forward cache after cleanup: timers are gone, reload cleanly.
  window.addEventListener('pageshow', (e) => { if (e.persisted) location.reload(); });

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
