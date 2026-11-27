/**
 * Global Live Cyber Threat Map.
 *  - Leaflet map, vector world (offline TopoJSON) with target-intensity choropleth, optional dark basemap
 *  - Canvas FX overlay: animated arcs (comet + trail), impact ripples, source pulses
 *  - Clickable event markers (Leaflet canvas renderer) → detail panel
 *  - Category filters, counters, top sources / targets
 * Real aggregate corridors are replayed periodically for readability; replay rate ≠ traffic volume.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const cfg = window.SOC_CONFIG.map;
  const { esc, CATEGORY_COLORS, CATEGORIES, SEV_COLORS, fmtNum, fmtTime, shortHash } = SOC.util;

  let map, worldLayer, markerLayer, renderer, basemap = null;
  let canvas, ctx, dpr = 1, W = 0, H = 0;
  const enabled = new Set(CATEGORIES);
  const arcs = [];      // active animated arcs
  const ripples = [];   // impact / pulse rings
  let lastFrame = performance.now(), pausedAt = null, frameTimes = [], quality = 'high';
  let markersDirty = true, styleDirty = true, rafId = null, replayTimer = null;
  let targetCounts = new Map(), sourceCounts = new Map();
  const reduced = () => SOC.anim.reducedMotion;

  /* --------------------------------------------------------------- geometry */
  function jitter(id, amount = 1.6) {
    const h = parseInt(shortHash(id), 16);
    return [((h & 0xffff) / 0xffff - 0.5) * amount, (((h >>> 16) & 0xffff) / 0xffff - 0.5) * amount * 1.4];
  }
  function ll(iso, id) {
    const c = SOC.geo.get(iso); if (!c) return null;
    const [a, b] = id ? jitter(id + iso, iso === 'RU' || iso === 'US' || iso === 'CN' || iso === 'CA' || iso === 'BR' || iso === 'AU' ? 6 : 1.4) : [0, 0];
    return [c.lat + a, c.lon + b];
  }
  const pt = (latlng) => map.latLngToContainerPoint(latlng);
  function ctrlPoint(p0, p2) {
    const mx = (p0.x + p2.x) / 2, my = (p0.y + p2.y) / 2;
    const dx = p2.x - p0.x, dy = p2.y - p0.y, d = Math.hypot(dx, dy);
    const k = Math.min(0.35, 60 / (d + 1) + 0.18);
    return { x: mx - dy * k * (dx >= 0 ? 1 : -1) * 0.9, y: my - Math.abs(dx) * k * 0.6 - d * 0.08 };
  }
  const bez = (p0, p1, p2, t) => ({ x: (1 - t) * (1 - t) * p0.x + 2 * (1 - t) * t * p1.x + t * t * p2.x, y: (1 - t) * (1 - t) * p0.y + 2 * (1 - t) * t * p1.y + t * t * p2.y });

  /* --------------------------------------------------------------- data views */
  const visible = () => S.visibleMapEvents().filter((e) => enabled.has(e.category));

  function recount() {
    targetCounts = new Map(); sourceCounts = new Map();
    for (const e of visible()) {
      const w = e.kind === 'aggregate' ? 1 : 1;
      if (e.dstCountry) targetCounts.set(e.dstCountry, (targetCounts.get(e.dstCountry) || 0) + w);
      if (e.srcCountry) sourceCounts.set(e.srcCountry, (sourceCounts.get(e.srcCountry) || 0) + w);
    }
  }

  /* --------------------------------------------------------------- world layer */
  function styleCountry(f) {
    const c = SOC.geo.byNum[String(Number(f.id))];
    const n = c ? targetCounts.get(c.iso) || 0 : 0;
    const max = Math.max(1, ...targetCounts.values());
    const k = n ? 0.15 + 0.55 * Math.sqrt(n / max) : 0;
    return { color: n ? '#ff6b35' : 'rgba(0, 229, 255, 0.42)', weight: n ? 1.1 : 0.6, fillColor: n ? '#ff3d3d' : '#0b2a3a', fillOpacity: n ? k : 0.55, opacity: 0.9 };
  }

  function buildWorld() {
    if (!window.topojson || !window.WORLD_TOPOJSON) return;
    const geo = topojson.feature(WORLD_TOPOJSON, WORLD_TOPOJSON.objects.countries);
    worldLayer = L.geoJSON(geo, {
      renderer,
      style: styleCountry,
      onEachFeature(f, layer) {
        layer.on({
          mouseover(e) { e.target.setStyle({ weight: 2, color: '#00e5ff', fillOpacity: Math.max(0.35, styleCountry(f).fillOpacity) }); },
          mouseout(e) { worldLayer.resetStyle(e.target); },
          click() { const c = SOC.geo.byNum[String(Number(f.id))]; openCountry(c ? c.iso : null, f.properties.name); },
        });
        layer.bindTooltip(() => {
          const c = SOC.geo.byNum[String(Number(f.id))];
          const t = c ? targetCounts.get(c.iso) || 0 : 0, s = c ? sourceCounts.get(c.iso) || 0 : 0;
          return `<b>${esc(c ? c.name : f.properties.name)}</b><br>Targeted: ${t} · Source: ${s}`;
        }, { sticky: true, className: 'map-tip', direction: 'top', offset: [0, -6] });
      },
    }).addTo(map);
  }

  /* --------------------------------------------------------------- markers */
  function rebuildMarkers() {
    markersDirty = false;
    markerLayer.clearLayers();
    const list = visible().sort((a, b) => b.ts - a.ts).slice(0, cfg.maxMarkers);
    for (const e of list) {
      const iso = e.dstCountry || e.srcCountry; if (!iso) continue;
      const pos = ll(iso, e.id); if (!pos) continue;
      const color = CATEGORY_COLORS[e.category] || '#00e5ff';
      const r = { critical: 6, high: 5, medium: 4, low: 3.2, info: 3 }[e.severity] || 4;
      L.circleMarker(pos, { renderer, radius: r, color, weight: 1.2, fillColor: color, fillOpacity: e.simulated ? 0.45 : 0.85, dashArray: e.simulated ? '2 2' : null })
        .on('click', () => openEvent(e))
        .bindTooltip(`${e.simulated ? '<b class="sim-badge">SIMULATED</b> ' : ''}<b>${esc(e.category)}</b> · ${esc(e.severity.toUpperCase())}<br>${esc(SOC.geo.label(e.srcCountry))} → ${esc(SOC.geo.label(e.dstCountry))}<br><small>${esc(e.source)}</small>`, { className: 'map-tip', direction: 'top' })
        .addTo(markerLayer);
    }
  }

  /* --------------------------------------------------------------- FX */
  function spawn(e) {
    if (!enabled.has(e.category) || !S.inScope(e)) return;
    const color = CATEGORY_COLORS[e.category] || '#00e5ff';
    const maxArcs = quality === 'high' ? cfg.maxArcs : Math.round(cfg.maxArcs / 3);
    if (e.srcCountry && e.dstCountry && e.srcCountry !== e.dstCountry) {
      if (arcs.length >= maxArcs) arcs.shift();
      arcs.push({ e, from: ll(e.srcCountry, e.id + 's'), to: ll(e.dstCountry, e.id), t0: performance.now(), dur: 1600 + Math.random() * 1400, color, done: false });
    } else {
      const iso = e.dstCountry || e.srcCountry; const pos = iso && ll(iso, e.id);
      if (pos) ripples.push({ at: pos, t0: performance.now(), dur: 1800, color, max: e.dstCountry ? 26 : 16 });
    }
    if (ripples.length > 120) ripples.splice(0, ripples.length - 120);
  }

  function resize() {
    const box = map.getContainer().getBoundingClientRect();
    dpr = Math.min(window.devicePixelRatio || 1, quality === 'high' ? 2 : 1);
    W = box.width; H = box.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawStaticCorridors() {
    // faint persistent corridors for real aggregate data + recent simulated arcs
    const list = visible().filter((e) => e.srcCountry && e.dstCountry && e.srcCountry !== e.dstCountry).slice(-250);
    ctx.lineWidth = 0.8;
    for (const e of list) {
      const a = ll(e.srcCountry, e.id + 's'), b = ll(e.dstCountry, e.id); if (!a || !b) continue;
      const p0 = pt(a), p2 = pt(b), p1 = ctrlPoint(p0, p2);
      ctx.strokeStyle = hexA(CATEGORY_COLORS[e.category] || '#00e5ff', e.simulated ? 0.12 : 0.2);
      ctx.setLineDash(e.simulated ? [3, 4] : []);
      ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.quadraticCurveTo(p1.x, p1.y, p2.x, p2.y); ctx.stroke();
    }
    ctx.setLineDash([]);
  }

  function frame(now) {
    rafId = requestAnimationFrame(frame);
    if (SOC.anim.paused || document.hidden) { if (pausedAt === null) pausedAt = now; return; }
    if (pausedAt !== null) { const d = now - pausedAt; arcs.forEach((a) => (a.t0 += d)); ripples.forEach((r) => (r.t0 += d)); pausedAt = null; }
    const dt = now - lastFrame; lastFrame = now;
    monitorPerf(dt);
    if (markersDirty) rebuildMarkers();
    if (styleDirty && worldLayer) { styleDirty = false; worldLayer.setStyle(styleCountry); }

    ctx.clearRect(0, 0, W, H);
    drawStaticCorridors();
    ctx.globalCompositeOperation = 'lighter';
    for (let i = arcs.length - 1; i >= 0; i--) {
      const a = arcs[i]; const t = (now - a.t0) / a.dur;
      if (!a.from || !a.to) { arcs.splice(i, 1); continue; }
      const p0 = pt(a.from), p2 = pt(a.to), p1 = ctrlPoint(p0, p2);
      if (reduced()) { // no motion: draw full arc once, fade out
        const alpha = Math.max(0, 1 - t);
        ctx.strokeStyle = hexA(a.color, 0.7 * alpha); ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.moveTo(p0.x, p0.y); ctx.quadraticCurveTo(p1.x, p1.y, p2.x, p2.y); ctx.stroke();
        if (t >= 1) arcs.splice(i, 1);
        continue;
      }
      const head = Math.min(1, t), tail = Math.max(0, Math.min(1, t - 0.35));
      if (t < 1.35) {
        const steps = quality === 'high' ? 24 : 12;
        for (let s = 0; s < steps; s++) {
          const u0 = tail + (head - tail) * (s / steps), u1 = tail + (head - tail) * ((s + 1) / steps);
          const q0 = bez(p0, p1, p2, u0), q1 = bez(p0, p1, p2, u1);
          const alpha = (s + 1) / steps;
          ctx.strokeStyle = hexA(a.color, 0.85 * alpha); ctx.lineWidth = 0.6 + 2.2 * alpha;
          ctx.beginPath(); ctx.moveTo(q0.x, q0.y); ctx.lineTo(q1.x, q1.y); ctx.stroke();
        }
        if (t < 1) {
          const h = bez(p0, p1, p2, head);
          const g = ctx.createRadialGradient(h.x, h.y, 0, h.x, h.y, 9);
          g.addColorStop(0, 'rgba(255,255,255,0.95)'); g.addColorStop(0.3, hexA(a.color, 0.9)); g.addColorStop(1, hexA(a.color, 0));
          ctx.fillStyle = g; ctx.beginPath(); ctx.arc(h.x, h.y, 9, 0, Math.PI * 2); ctx.fill();
        }
        // launch glow
        if (t < 0.4) { ctx.fillStyle = hexA(a.color, 0.5 * (1 - t / 0.4)); ctx.beginPath(); ctx.arc(p0.x, p0.y, 3 + 8 * t, 0, Math.PI * 2); ctx.fill(); }
      }
      if (t >= 1 && !a.done) { a.done = true; ripples.push({ at: a.to, t0: now, dur: 1400, color: a.color, max: a.e.severity === 'critical' ? 34 : 22 }); }
      if (t >= 1.35) arcs.splice(i, 1);
    }
    for (let i = ripples.length - 1; i >= 0; i--) {
      const r = ripples[i]; const t = (now - r.t0) / r.dur;
      if (t >= 1) { ripples.splice(i, 1); continue; }
      const p = pt(r.at);
      const rings = reduced() ? 1 : 2;
      for (let k = 0; k < rings; k++) {
        const tt = Math.max(0, t - k * 0.25); if (tt <= 0) continue;
        ctx.strokeStyle = hexA(r.color, 0.8 * (1 - tt)); ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(p.x, p.y, 2 + r.max * (reduced() ? 0.6 : tt), 0, Math.PI * 2); ctx.stroke();
      }
      ctx.fillStyle = hexA(r.color, 0.6 * (1 - t)); ctx.beginPath(); ctx.arc(p.x, p.y, 2.5, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalCompositeOperation = 'source-over';
    const ac = document.getElementById('map-active'); if (ac) ac.textContent = arcs.length;
  }

  function monitorPerf(dt) {
    if (dt > 250) return; // tab switch
    frameTimes.push(dt); if (frameTimes.length < 90) return;
    const avg = frameTimes.reduce((a, b) => a + b, 0) / frameTimes.length; frameTimes = [];
    const next = avg > 34 ? 'low' : avg < 22 ? 'high' : quality;
    if (next !== quality) { quality = next; resize(); SOC.bus.emit('perf:quality', quality); }
    const q = document.getElementById('perf-quality'); if (q) q.textContent = `${Math.round(1000 / avg)} FPS · ${quality.toUpperCase()}`;
  }

  const hexA = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a.toFixed(3)})`; };

  /* replay of real (non-simulated) snapshot data so the corridors stay visible */
  function replay() {
    const real = visible().filter((e) => !e.simulated);
    if (!real.length || SOC.anim.paused) return;
    const n = Math.min(3, real.length);
    for (let i = 0; i < n; i++) {
      // weight Cloudflare aggregates by their traffic share
      const total = real.reduce((a, e) => a + (e.weight || 1), 0); let r = Math.random() * total;
      const pick = real.find((e) => (r -= e.weight || 1) <= 0) || real[0];
      spawn(pick);
    }
  }

  /* --------------------------------------------------------------- details */
  function openEvent(e) {
    const nature = e.simulated ? 'SIMULATED (demo mode) — not a real event' : { aggregate: 'Real aggregate statistic (not an individual incident)', 'ioc-geo': 'Real reported indicator (geolocated IP)', 'report-target': 'Real published threat report (targeted country)' }[e.kind] || 'Real event';
    SOC.ui.detail({
      title: `${e.category}`, severity: e.severity, simulated: e.simulated,
      fields: [
        ['Threat type', e.category], ['Nature', nature],
        ['Source IP', e.srcIp || 'Not provided by source', { mono: true, copy: !!e.srcIp }], ['Destination IP', e.dstIp || 'Not provided by source', { mono: true, copy: !!e.dstIp }],
        ['Origin country', e.srcCountry ? `${SOC.geo.flag(e.srcCountry)} ${SOC.geo.label(e.srcCountry)}` : 'Not provided by source'],
        ['Targeted country', e.dstCountry ? `${SOC.geo.flag(e.dstCountry)} ${SOC.geo.label(e.dstCountry)}` : 'Not provided by source'],
        ['Date / time (UTC)', fmtTime(e.ts)], ['Criticality', e.severity.toUpperCase()],
        ['Information source', e.simulated ? 'SOC simulation engine' : e.source], ...(e.weight ? [['Traffic share', e.weight.toFixed(2) + '%']] : []),
      ],
      description: e.description,
      links: e.sourceUrl && !e.simulated ? [{ label: 'Open source', url: e.sourceUrl }] : [],
      actions: e.srcIp ? [{ label: 'Search source IP', fn: () => { document.querySelector('#intel-tabs [data-tab="search"]').click(); SOC.intel.runSearch(e.srcIp); } }] : [],
    });
  }

  function openCountry(iso, fallbackName) {
    const list = visible();
    const asT = list.filter((e) => e.dstCountry === iso), asS = list.filter((e) => e.srcCountry === iso);
    const c = SOC.geo.get(iso);
    const cats = {}; [...asT, ...asS].forEach((e) => (cats[e.category] = (cats[e.category] || 0) + 1));
    SOC.ui.detail({
      title: c ? `${SOC.geo.flag(iso)} ${c.name}` : fallbackName, severity: asT.length ? 'high' : 'info',
      fields: [['Region', c ? c.regionName : '—'], ['Events targeting', asT.length + ` (${asT.filter((e) => e.simulated).length} simulated)`], ['Events originating', asS.length + ` (${asS.filter((e) => e.simulated).length} simulated)`],
        ['Categories', Object.entries(cats).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v}`).join(' · ') || '—']],
      description: 'Origin = geolocation of source infrastructure as reported by the source; it does not identify the attacker.',
      list: [...asT, ...asS].sort((a, b) => b.ts - a.ts).slice(0, 25).map((e) => ({ label: `${e.simulated ? '[SIM] ' : ''}${e.category} · ${SOC.geo.label(e.srcCountry)} → ${SOC.geo.label(e.dstCountry)} · ${e.source}`, fn: () => openEvent(e) })),
    });
  }

  /* --------------------------------------------------------------- UI: filters, counters, tops */
  function renderFilters() {
    const el = document.getElementById('map-filters');
    const counts = {}; S.visibleMapEvents().forEach((e) => (counts[e.category] = (counts[e.category] || 0) + 1));
    el.innerHTML = `<button class="chip ${enabled.size === CATEGORIES.length ? 'on' : ''}" data-cat="__all">ALL</button>` + CATEGORIES.map((c) =>
      `<button class="chip ${enabled.has(c) ? 'on' : ''}" data-cat="${esc(c)}" style="--c:${CATEGORY_COLORS[c]}" aria-pressed="${enabled.has(c)}"><i></i>${esc(c)} <small>${counts[c] || 0}</small></button>`).join('');
  }

  function renderCounters() {
    recount();
    const v = visible();
    document.getElementById('map-count').textContent = fmtNum(v.length);
    document.getElementById('map-sim-count').textContent = fmtNum(v.filter((e) => e.simulated).length);
    document.getElementById('map-src-count').textContent = sourceCounts.size;
    document.getElementById('map-dst-count').textContent = targetCounts.size;
    const top = (m) => [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
    const li = (arr, cls) => arr.length ? arr.map(([iso, n]) => `<li data-iso="${iso}"><span>${SOC.geo.flag(iso)} ${esc((SOC.geo.get(iso) || {}).name || iso)}</span><b class="${cls}">${n}</b></li>`).join('') : '<li class="muted">No data</li>';
    document.getElementById('top-targets').innerHTML = li(top(targetCounts), 'red');
    document.getElementById('top-sources').innerHTML = li(top(sourceCounts), 'cyan');
    styleDirty = true; markersDirty = true;
  }

  let countersPending = false;
  function dataChanged() {
    if (countersPending) return; countersPending = true;
    setTimeout(() => { countersPending = false; renderCounters(); renderFilters(); }, 400);
  }

  function setFilter(cat, only = false) {
    if (cat === '__all') { CATEGORIES.forEach((c) => enabled.add(c)); }
    else if (only) { enabled.clear(); enabled.add(cat); }
    else if (enabled.has(cat)) { if (enabled.size === CATEGORIES.length) { enabled.clear(); enabled.add(cat); } else enabled.delete(cat); }
    else enabled.add(cat);
    if (!enabled.size) CATEGORIES.forEach((c) => enabled.add(c));
    arcs.length = 0; ripples.length = 0;
    renderFilters(); renderCounters();
    SOC.bus.emit('map:filter', [...enabled]);
  }

  function toggleBasemap() {
    const btn = document.getElementById('btn-basemap');
    if (basemap) { map.removeLayer(basemap); basemap = null; btn.classList.remove('on'); btn.setAttribute('aria-pressed', 'false'); return; }
    let errors = 0;
    basemap = L.tileLayer(cfg.basemapUrl, { attribution: cfg.basemapAttribution, subdomains: 'abcd', maxZoom: 19, opacity: 0.75 })
      .on('tileerror', () => { if (++errors === 4) SOC.ui.toast('Basemap tiles unavailable (offline?). Vector map remains active.', 'warn'); })
      .addTo(map);
    basemap.bringToBack();
    btn.classList.add('on'); btn.setAttribute('aria-pressed', 'true');
  }

  /* --------------------------------------------------------------- init */
  SOC.map = {
    init() {
      map = L.map('threat-map', {
        zoomControl: false, attributionControl: true, minZoom: cfg.minZoom, maxZoom: cfg.maxZoom, zoomSnap: 0.25, wheelPxPerZoomLevel: 120,
        maxBounds: [[-75, -190], [85, 200]], maxBoundsViscosity: 0.8, worldCopyJump: false, inertia: true,
      }).setView(cfg.center, cfg.zoom);
      const fitWorld = () => map.fitBounds([[-55, -168], [78, 178]], { animate: false });
      fitWorld();
      map.attributionControl.setPrefix('Leaflet · Natural Earth / world-atlas');
      L.control.zoom({ position: 'bottomright' }).addTo(map);
      // One shared canvas renderer for countries + event markers: correct hit-testing order
      // (markers are drawn last, so they win clicks over the country beneath them).
      renderer = L.canvas({ padding: 0.3, tolerance: 4 });
      buildWorld();
      markerLayer = L.layerGroup().addTo(map);
      if (cfg.basemapEnabled) toggleBasemap();

      canvas = document.getElementById('fx-canvas'); ctx = canvas.getContext('2d');
      resize();
      new ResizeObserver(() => { map.invalidateSize({ pan: false }); resize(); }).observe(map.getContainer());

      document.getElementById('map-filters').addEventListener('click', (e) => { const b = e.target.closest('[data-cat]'); if (b) setFilter(b.dataset.cat, e.shiftKey); });
      document.getElementById('btn-map-reset').addEventListener('click', () => map.flyToBounds([[-55, -168], [78, 178]], { duration: reduced() ? 0 : 0.8 }));
      document.getElementById('btn-basemap').addEventListener('click', toggleBasemap);
      ['top-targets', 'top-sources'].forEach((id) => document.getElementById(id).addEventListener('click', (e) => { const li = e.target.closest('[data-iso]'); if (li) SOC.map.focusCountry(li.dataset.iso); }));

      SOC.bus.on('map:events', (list) => { list.forEach((e) => { if (e.simulated || list.length < 15) spawn(e); }); dataChanged(); });
      ['data:changed', 'scope', 'purge'].forEach((ev) => SOC.bus.on(ev, dataChanged));
      replayTimer = SOC.timers.interval(replay, 1400);
      renderFilters(); renderCounters();
      rafId = requestAnimationFrame(frame);
    },
    destroy() { cancelAnimationFrame(rafId); SOC.timers.clear(replayTimer); if (map) map.remove(); },
    focusCountry(iso) { const c = SOC.geo.get(iso); if (!c) return; map.flyTo([c.lat, c.lon], 4, { duration: reduced() ? 0 : 0.9 }); openCountry(iso); },
    setFilter, openEvent,
    filters: () => [...enabled],
    invalidate: () => map && map.invalidateSize(),
    stats: () => ({ visible: visible().length, activeArcs: arcs.length, quality, sources: sourceCounts.size, targets: targetCounts.size }),
    _map: () => map,
  };
})();
