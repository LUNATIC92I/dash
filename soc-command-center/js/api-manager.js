/**
 * API manager: every call to the proxy goes through here.
 *  - timeout (AbortController), bounded retries with backoff
 *  - per-endpoint circuit breaker (stop hammering a failing endpoint)
 *  - in-flight de-duplication + response cache (memory + localStorage) for offline fallback
 *  - WebSocket push channel with auto-reconnect; polling is the fallback
 * The browser never talks to third-party TI providers directly and never holds API keys.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const cfg = window.SOC_CONFIG;
  const { safeStorage } = SOC.util;

  const base = (() => {
    if (cfg.apiBase) return cfg.apiBase.replace(/\/$/, '');
    if (location.protocol === 'file:') return null; // no proxy reachable from file:// unless configured
    return '';
  })();

  const breakers = new Map(); // key -> { failures, openUntil }
  const inflight = new Map();
  const memCache = new Map();
  const status = { online: null, lastError: null, lastOk: null, ws: 'closed', latencyMs: null };

  function setOnline(ok, err) {
    const changed = status.online !== ok;
    status.online = ok;
    if (ok) { status.lastOk = Date.now(); status.lastError = null; } else status.lastError = err || 'unreachable';
    if (changed) SOC.bus.emit('api:status', { ...status });
  }

  async function request(path, { method = 'GET', timeout = cfg.requestTimeoutMs, retries = method === 'GET' ? 1 : 0, cacheKey, body } = {}) {
    if (base === null) { setOnline(false, 'Opened from file:// — no proxy configured (set apiBase in config/config.js)'); throw new Error('No proxy configured'); }
    const key = `${method} ${path}`;
    const br = breakers.get(path) || { failures: 0, openUntil: 0 };
    if (br.openUntil > Date.now()) {
      const cached = cacheKey && readCache(cacheKey);
      if (cached) return { ...cached, fromCache: true };
      throw new Error(`Circuit open for ${path} (retry in ${Math.ceil((br.openUntil - Date.now()) / 1000)}s)`);
    }
    if (method === 'GET' && inflight.has(key)) return inflight.get(key);

    const run = (async () => {
      let lastErr;
      for (let attempt = 0; attempt <= retries; attempt++) {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), timeout);
        const t0 = performance.now();
        try {
          const res = await fetch(base + path, { method, signal: ctrl.signal, headers: { Accept: 'application/json', ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined, cache: 'no-store' });
          const data = await res.json().catch(() => ({}));
          status.latencyMs = Math.round(performance.now() - t0);
          setOnline(true);
          if (!res.ok) { const e = new Error(data.error || `HTTP ${res.status}`); e.status = res.status; e.data = data; throw e; }
          br.failures = 0; breakers.set(path, br);
          if (cacheKey) writeCache(cacheKey, data);
          return data;
        } catch (e) {
          lastErr = e.name === 'AbortError' ? new Error(`Timeout after ${timeout} ms`) : e;
          if (lastErr.status) throw lastErr; // server answered: do not retry, do not trip breaker
          if (attempt < retries) await new Promise((r) => setTimeout(r, 800 * 2 ** attempt));
        } finally { clearTimeout(timer); }
      }
      br.failures++; if (br.failures >= 3) br.openUntil = Date.now() + Math.min(300000, 15000 * br.failures);
      breakers.set(path, br);
      setOnline(false, lastErr.message);
      const cached = cacheKey && readCache(cacheKey);
      if (cached) return { ...cached, fromCache: true };
      throw lastErr;
    })();
    if (method === 'GET') { inflight.set(key, run); run.finally(() => inflight.delete(key)).catch(() => {}); }
    return run;
  }

  function readCache(k) {
    const m = memCache.get(k); if (m && Date.now() - m.t < cfg.cacheTtlMs) return m.v;
    const s = safeStorage.get('soc.cache.' + k, null);
    if (s && Date.now() - s.t < cfg.cacheTtlMs) { memCache.set(k, s); return s.v; }
    return null;
  }
  function writeCache(k, v) {
    const entry = { t: Date.now(), v }; memCache.set(k, entry);
    // keep localStorage small: only status-sized payloads
    try { const str = JSON.stringify(entry); if (str.length < 1_500_000) safeStorage.set('soc.cache.' + k, entry); } catch { /* ignore */ }
  }

  /* --------------------------------------------------------------- WebSocket */
  let ws = null, wsRetry = 0, wsTimer = null, wsStopped = false;
  function connectWs() {
    if (base === null || !('WebSocket' in window) || wsStopped) return;
    const url = (base ? base.replace(/^http/, 'ws') : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}`) + cfg.websocketPath;
    try { ws = new WebSocket(url); } catch { scheduleWs(); return; }
    status.ws = 'connecting'; SOC.bus.emit('api:status', { ...status });
    ws.onopen = () => { wsRetry = 0; status.ws = 'open'; SOC.bus.emit('api:status', { ...status }); };
    ws.onmessage = (m) => { try { const msg = JSON.parse(m.data); SOC.bus.emit('ws:' + msg.type, msg); } catch { /* ignore malformed */ } };
    ws.onclose = () => { status.ws = 'closed'; SOC.bus.emit('api:status', { ...status }); scheduleWs(); };
    ws.onerror = () => { try { ws.close(); } catch { /* noop */ } };
  }
  function scheduleWs() { if (wsStopped) return; clearTimeout(wsTimer); wsTimer = setTimeout(connectWs, Math.min(60000, 2000 * 2 ** wsRetry++)); }

  SOC.api = {
    status,
    hasProxy: () => base !== null,
    base: () => base,
    get: (p, o) => request(p, { ...o, method: 'GET' }),
    post: (p, body, o) => request(p, { ...o, method: 'POST', body }),
    connectWs,
    stopWs() { wsStopped = true; clearTimeout(wsTimer); if (ws) ws.close(); },
    breakers,
  };
})();
