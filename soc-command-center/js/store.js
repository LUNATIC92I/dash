/**
 * Central event bus + data store. Every module reads/writes through here so the map, metrics,
 * charts, feed and terminal always show the same, de-duplicated data.
 *
 * Every record carries `simulated: true|false`. Simulated data is NEVER merged into real counts
 * without being labelled; the global "scope" lets operators view ALL / REAL / SIM.
 */
(function () {
  'use strict';
  const SOC = (window.SOC = window.SOC || {});

  /* --------------------------------------------------------------- bus */
  const listeners = new Map();
  SOC.bus = {
    on(evt, fn) { if (!listeners.has(evt)) listeners.set(evt, new Set()); listeners.get(evt).add(fn); return () => SOC.bus.off(evt, fn); },
    off(evt, fn) { const s = listeners.get(evt); if (s) s.delete(fn); },
    emit(evt, payload) {
      const s = listeners.get(evt); if (!s) return;
      for (const fn of [...s]) { try { fn(payload); } catch (e) { console.error(`[bus] ${evt} handler failed`, e); } }
    },
  };

  /* --------------------------------------------------------------- timers registry (cleanup) */
  const timers = new Set();
  SOC.timers = {
    interval(fn, ms) { const id = setInterval(fn, ms); timers.add(id); return id; },
    timeout(fn, ms) { const id = setTimeout(() => { timers.delete(id); fn(); }, ms); timers.add(id); return id; },
    clear(id) { clearInterval(id); clearTimeout(id); timers.delete(id); },
    clearAll() { for (const id of timers) { clearInterval(id); clearTimeout(id); } timers.clear(); },
    count: () => timers.size,
  };

  /* --------------------------------------------------------------- helpers */
  const SEVERITIES = ['critical', 'high', 'medium', 'low', 'info'];
  const CATEGORIES = ['Malware', 'Ransomware', 'Phishing', 'DDoS', 'Botnet', 'C2 Communication', 'Exploit', 'Brute Force', 'APT Activity', 'Data Exfiltration', 'Reported Abuse'];
  const CATEGORY_COLORS = {
    Malware: '#ff9f1c', Ransomware: '#ff2e4c', Phishing: '#f7d038', DDoS: '#00e5ff', Botnet: '#b388ff', 'C2 Communication': '#ff5ec4',
    Exploit: '#ff6b35', 'Brute Force': '#4dd0e1', 'APT Activity': '#ff1744', 'Data Exfiltration': '#ffd166', 'Reported Abuse': '#7c9cff',
  };
  const SEV_COLORS = { critical: '#ff2e4c', high: '#ff8a1c', medium: '#f7d038', low: '#2ee6a6', info: '#4fc3f7' };
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const toMs = (t) => (typeof t === 'number' ? t : Date.parse(t)) || Date.now();
  const shortHash = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return (h >>> 0).toString(16).toUpperCase().padStart(8, '0'); };
  SOC.util = { esc, toMs, shortHash, SEVERITIES, CATEGORIES, CATEGORY_COLORS, SEV_COLORS,
    fmtNum: (n) => new Intl.NumberFormat('en-US').format(Math.round(n || 0)),
    fmtTime: (ms) => new Date(ms).toISOString().replace('T', ' ').slice(0, 19) + 'Z',
    ago(ms) { const s = Math.max(0, Math.round((Date.now() - ms) / 1000)); if (s < 60) return s + 's ago'; if (s < 3600) return Math.floor(s / 60) + 'm ago'; if (s < 86400) return Math.floor(s / 3600) + 'h ago'; return Math.floor(s / 86400) + 'd ago'; },
    safeStorage: {
      get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
      set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage unavailable */ } },
    },
  };

  /* --------------------------------------------------------------- store */
  const cfg = window.SOC_CONFIG || {};
  const S = {
    scope: 'all',            // all | real | sim
    mapEvents: new Map(),    // id -> event (geo events for the map)
    sourceEventIds: new Map(), // sourceId -> Set(eventIds) (real snapshots are replaced on each sync)
    feed: [],                // newest last
    feedIds: new Set(),
    iocs: new Map(),         // type|value -> ioc
    vulns: [],
    adversaries: [],
    incidents: new Map(),    // id -> { id, title, severity, status, opened, resolved, simulated, hosts }
    compromisedHosts: new Map(), // host -> { simulated, ts }
    iocHistory: [],          // [{t, real, sim}]
    sources: new Map(),      // id -> public status from proxy
    links: [],
  };
  SOC.store = S;

  const inScope = (rec) => S.scope === 'all' || (S.scope === 'real' ? !rec.simulated : !!rec.simulated);
  S.inScope = inScope;

  S.setScope = (scope) => { if (!['all', 'real', 'sim'].includes(scope)) return; S.scope = scope; SOC.bus.emit('scope', scope); SOC.bus.emit('data:changed', { reason: 'scope' }); };

  /** Add geo events. Returns the list that was actually new (de-duplicated by id). */
  S.addMapEvents = (list, { sourceId = null, replace = false } = {}) => {
    const added = [];
    if (replace && sourceId) {
      const prev = S.sourceEventIds.get(sourceId) || new Set();
      const next = new Set(list.map((e) => e.id));
      for (const id of prev) if (!next.has(id)) S.mapEvents.delete(id);
      S.sourceEventIds.set(sourceId, next);
      for (const e of list) { const known = S.mapEvents.has(e.id); S.mapEvents.set(e.id, normEvent(e)); if (!known) added.push(S.mapEvents.get(e.id)); }
    } else {
      for (const e of list) { if (S.mapEvents.has(e.id)) continue; const n = normEvent(e); S.mapEvents.set(n.id, n); added.push(n); }
    }
    pruneMapEvents();
    if (added.length) SOC.bus.emit('map:events', added);
    return added;
  };

  function normEvent(e) {
    const src = SOC.geo.resolve(e.srcCountry) || SOC.geo.fromName(e.srcCountryName);
    const dst = SOC.geo.resolve(e.dstCountry) || SOC.geo.fromName(e.dstCountryName);
    return { ...e, ts: toMs(e.ts), srcCountry: src ? src.iso : null, dstCountry: dst ? dst.iso : null, simulated: !!e.simulated, severity: e.severity || 'medium' };
  }

  function pruneMapEvents() {
    // Simulated events expire after 30 min; also cap total size.
    const cutoff = Date.now() - 30 * 60e3;
    for (const [id, e] of S.mapEvents) if (e.simulated && e.ts < cutoff) S.mapEvents.delete(id);
    const max = 4000;
    if (S.mapEvents.size > max) { const arr = [...S.mapEvents.values()].sort((a, b) => a.ts - b.ts); for (let i = 0; i < arr.length - max; i++) S.mapEvents.delete(arr[i].id); }
  }

  /** Feed entries (SOC event stream). */
  S.addFeed = (entries) => {
    const added = [];
    for (const raw of entries) {
      if (!raw || S.feedIds.has(raw.id)) continue;
      const e = { status: raw.simulated ? 'NEW' : 'INTEL', ...raw, ts: toMs(raw.ts), simulated: !!raw.simulated };
      e.eventId = e.eventId || (e.simulated ? 'SIM-' : 'EVT-') + shortHash(e.id).slice(0, 6);
      S.feedIds.add(e.id); S.feed.push(e); added.push(e);
    }
    if (!added.length) return added;
    S.feed.sort((a, b) => a.ts - b.ts);
    const max = cfg.feed?.maxEntries || 2500;
    if (S.feed.length > max) { const drop = S.feed.splice(0, S.feed.length - max); drop.forEach((d) => S.feedIds.delete(d.id)); }
    SOC.bus.emit('feed:added', added);
    SOC.bus.emit('data:changed', { reason: 'feed' });
    return added;
  };
  S.updateFeedStatus = (id, status) => { const e = S.feed.find((f) => f.id === id); if (e) { e.status = status; SOC.bus.emit('feed:updated', e); } };

  /** IOCs from several sources are merged on (type,value); every reporting source is kept. */
  S.addIocs = (list) => {
    let added = 0;
    for (const i of list) {
      const k = `${i.type}|${String(i.value).toLowerCase()}`;
      const cur = S.iocs.get(k);
      if (cur) { if (!cur.sources.includes(i.source)) cur.sources.push(i.source); cur.confidence = Math.max(cur.confidence || 0, i.confidence || 0); continue; }
      S.iocs.set(k, { ...i, firstSeenMs: i.firstSeen ? toMs(i.firstSeen) : null, sources: [i.source], simulated: !!i.simulated });
      added++;
    }
    if (S.iocs.size > 20000) { const arr = [...S.iocs.entries()].sort((a, b) => (a[1].firstSeenMs || 0) - (b[1].firstSeenMs || 0)); arr.slice(0, S.iocs.size - 20000).forEach(([k]) => S.iocs.delete(k)); }
    if (added) { snapshotIocs(); SOC.bus.emit('iocs:changed', added); SOC.bus.emit('data:changed', { reason: 'iocs' }); }
    return added;
  };
  function snapshotIocs() {
    let real = 0, sim = 0; for (const i of S.iocs.values()) i.simulated ? sim++ : real++;
    const t = Date.now(); const last = S.iocHistory[S.iocHistory.length - 1];
    if (last && t - last.t < 5000) { last.real = real; last.sim = sim; } else S.iocHistory.push({ t, real, sim });
    if (S.iocHistory.length > 500) S.iocHistory.shift();
  }

  S.setVulns = (v) => { S.vulns = v; SOC.bus.emit('vulns:changed'); SOC.bus.emit('data:changed', { reason: 'vulns' }); };
  S.setAdversaries = (a) => { S.adversaries = a; SOC.bus.emit('adversaries:changed'); };

  S.upsertIncident = (inc) => { S.incidents.set(inc.id, { ...(S.incidents.get(inc.id) || {}), ...inc }); SOC.bus.emit('incidents:changed'); SOC.bus.emit('data:changed', { reason: 'incidents' }); };
  S.addCompromisedHost = (host, simulated) => { S.compromisedHosts.set(host, { simulated, ts: Date.now() }); SOC.bus.emit('data:changed', { reason: 'hosts' }); };

  /** Remove every simulated record (used when DEMO mode is switched off). */
  S.purgeSimulated = () => {
    for (const [id, e] of S.mapEvents) if (e.simulated) S.mapEvents.delete(id);
    S.feed = S.feed.filter((f) => { if (f.simulated) S.feedIds.delete(f.id); return !f.simulated; });
    for (const [k, i] of S.iocs) if (i.simulated) S.iocs.delete(k);
    for (const [k, i] of S.incidents) if (i.simulated) S.incidents.delete(k);
    for (const [k, h] of S.compromisedHosts) if (h.simulated) S.compromisedHosts.delete(k);
    snapshotIocs();
    SOC.bus.emit('purge');
    SOC.bus.emit('data:changed', { reason: 'purge' });
  };

  /* ------------- derived views (respecting scope) */
  S.visibleMapEvents = () => [...S.mapEvents.values()].filter(inScope);
  S.visibleFeed = () => S.feed.filter(inScope);
  S.visibleIocs = () => [...S.iocs.values()].filter(inScope);
})();
