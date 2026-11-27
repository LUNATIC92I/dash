/**
 * World attack statistics (Chart.js). All charts are computed from the store and split REAL / SIMULATED.
 * Interactions: click a category → filter the map, click a country → focus it on the map; legends toggle series.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const { CATEGORY_COLORS, CATEGORIES } = SOC.util;
  const charts = {};
  let visibleIds = new Set(), dirty = true, timer = null;

  const C = { cyan: '#00e5ff', blue: '#2f7bff', sim: 'rgba(255, 159, 28, 0.85)', simSoft: 'rgba(255, 159, 28, 0.25)', red: '#ff2e4c', grid: 'rgba(0, 229, 255, 0.08)', text: '#8fb3c9' };

  function baseOpts(extra = {}) {
    return {
      responsive: true, maintainAspectRatio: false, animation: { duration: 600 },
      interaction: { mode: 'nearest', intersect: true },
      plugins: { legend: { labels: { boxWidth: 10, boxHeight: 10, color: C.text, font: { size: 10 } } }, tooltip: { backgroundColor: 'rgba(5,12,20,0.95)', borderColor: 'rgba(0,229,255,0.4)', borderWidth: 1, titleColor: '#e6f7ff', bodyColor: '#bfe9ff', padding: 8 } },
      scales: {
        x: { grid: { color: C.grid }, ticks: { color: C.text, font: { size: 10 }, maxRotation: 0, autoSkip: true } },
        y: { grid: { color: C.grid }, ticks: { color: C.text, font: { size: 10 }, precision: 0 }, beginAtZero: true },
      },
      ...extra,
    };
  }

  function make(id, config) {
    const el = document.getElementById(id); if (!el) return;
    charts[id] = new Chart(el, config);
  }

  const splitCount = (items, keyFn) => {
    const m = new Map();
    for (const it of items) { const k = keyFn(it); if (!k) continue; const v = m.get(k) || { real: 0, sim: 0 }; it.simulated ? v.sim++ : v.real++; m.set(k, v); }
    return m;
  };
  const top = (m, n) => [...m.entries()].sort((a, b) => (b[1].real + b[1].sim) - (a[1].real + a[1].sim)).slice(0, n);
  const name = (iso) => (SOC.geo.get(iso) || {}).name || iso;
  const realSimDatasets = (rows, colorReal) => [
    { label: 'Real', data: rows.map((r) => r[1].real), backgroundColor: colorReal, borderRadius: 3, stack: 's' },
    { label: 'Simulated', data: rows.map((r) => r[1].sim), backgroundColor: C.simSoft, borderColor: C.sim, borderWidth: 1, borderDash: [3, 3], borderRadius: 3, stack: 's' },
  ];

  function build() {
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.color = C.text;
    const hbar = (onClick) => ({ type: 'bar', data: { labels: [], datasets: [] }, options: baseOpts({ indexAxis: 'y', onClick, scales: { x: { stacked: true, grid: { color: C.grid }, ticks: { color: C.text, precision: 0, font: { size: 10 } } }, y: { stacked: true, grid: { display: false }, ticks: { color: '#cfefff', font: { size: 10 } } } } }) });

    make('chart-region', { type: 'bar', data: { labels: Object.values(SOC.geo.REGION_NAMES), datasets: [] },
      options: baseOpts({ scales: { x: { stacked: true, grid: { color: C.grid }, ticks: { color: C.text, font: { size: 10 } } }, y: { stacked: true, beginAtZero: true, grid: { color: C.grid }, ticks: { color: C.text, precision: 0, font: { size: 10 } } } } }) });
    make('chart-country', hbar((e, els, chart) => { if (els[0]) SOC.map.focusCountry(chart.$isos[els[0].index]); }));
    make('chart-targets', hbar((e, els, chart) => { if (els[0]) SOC.map.focusCountry(chart.$isos[els[0].index]); }));
    make('chart-topcat', hbar((e, els, chart) => { if (els[0]) { SOC.map.setFilter(chart.data.labels[els[0].index], true); SOC.ui.toast(`Map filtered on ${chart.data.labels[els[0].index]}`, 'info'); } }));
    make('chart-category', { type: 'doughnut', data: { labels: [], datasets: [{ data: [], backgroundColor: [], borderColor: '#05080d', borderWidth: 2, hoverOffset: 8 }] },
      options: { responsive: true, maintainAspectRatio: false, cutout: '62%', animation: { duration: 600 },
        onClick: (e, els, chart) => { if (els[0]) { SOC.map.setFilter(chart.data.labels[els[0].index], true); SOC.ui.toast(`Map filtered on ${chart.data.labels[els[0].index]}`, 'info'); } },
        plugins: { legend: { position: 'right', labels: { color: C.text, boxWidth: 9, font: { size: 10 } } }, tooltip: baseOpts().plugins.tooltip } } });
    make('chart-timeline', { type: 'line', data: { labels: [], datasets: [] }, options: baseOpts({ interaction: { mode: 'index', intersect: false }, elements: { point: { radius: 0, hoverRadius: 4 }, line: { tension: 0.35 } } }) });
    make('chart-ioc', { type: 'bar', data: { labels: [], datasets: [] }, options: baseOpts({ interaction: { mode: 'index', intersect: false },
      scales: { x: { stacked: true, grid: { color: C.grid }, ticks: { color: C.text, font: { size: 10 }, autoSkip: true, maxRotation: 0 } }, y: { stacked: true, beginAtZero: true, grid: { color: C.grid }, ticks: { color: C.text, precision: 0, font: { size: 10 } } },
        y2: { position: 'right', beginAtZero: true, grid: { display: false }, ticks: { color: C.cyan, font: { size: 10 }, precision: 0 } } } }) });
  }

  function hours24() {
    const now = Date.now(); const start = Math.floor(now / 3600e3) * 3600e3 - 23 * 3600e3;
    const labels = []; for (let i = 0; i < 24; i++) labels.push(new Date(start + i * 3600e3).toISOString().slice(11, 13) + 'h');
    return { start, labels, idx: (ts) => { const i = Math.floor((ts - start) / 3600e3); return i >= 0 && i < 24 ? i : -1; } };
  }

  function update() {
    dirty = false;
    const mode = SOC.anim.paused || SOC.anim.reducedMotion ? 'none' : undefined;
    const ev = S.visibleMapEvents(), feed = S.visibleFeed(), iocs = S.visibleIocs();

    if (charts['chart-region'] && visibleIds.has('chart-region')) {
      const regions = Object.keys(SOC.geo.REGION_NAMES);
      const reg = (iso) => (SOC.geo.get(iso) || {}).region;
      const t = splitCount(ev, (e) => reg(e.dstCountry)), o = splitCount(ev, (e) => reg(e.srcCountry));
      const ch = charts['chart-region'];
      ch.data.datasets = [
        { label: 'Target · real', data: regions.map((r) => (t.get(r) || {}).real || 0), backgroundColor: '#ff3d5a', stack: 't', borderRadius: 3 },
        { label: 'Target · sim', data: regions.map((r) => (t.get(r) || {}).sim || 0), backgroundColor: 'rgba(255,61,90,0.25)', borderColor: C.sim, borderWidth: 1, stack: 't', borderRadius: 3 },
        { label: 'Origin · real', data: regions.map((r) => (o.get(r) || {}).real || 0), backgroundColor: C.cyan, stack: 'o', borderRadius: 3 },
        { label: 'Origin · sim', data: regions.map((r) => (o.get(r) || {}).sim || 0), backgroundColor: 'rgba(0,229,255,0.2)', borderColor: C.sim, borderWidth: 1, stack: 'o', borderRadius: 3 },
      ];
      ch.update(mode);
    }
    const countryChart = (id, key, color) => {
      const ch = charts[id]; if (!ch || !visibleIds.has(id)) return;
      const rows = top(splitCount(ev, (e) => e[key]), 10);
      ch.$isos = rows.map((r) => r[0]);
      ch.data.labels = rows.map((r) => `${SOC.geo.flag(r[0])} ${name(r[0])}`);
      ch.data.datasets = realSimDatasets(rows, color);
      ch.update(mode);
    };
    countryChart('chart-country', 'srcCountry', C.cyan);
    countryChart('chart-targets', 'dstCountry', '#ff3d5a');

    if (charts['chart-category'] && visibleIds.has('chart-category')) {
      const m = splitCount(ev, (e) => e.category);
      const rows = CATEGORIES.map((c) => [c, m.get(c) || { real: 0, sim: 0 }]).filter((r) => r[1].real + r[1].sim > 0);
      const ch = charts['chart-category'];
      ch.data.labels = rows.map((r) => r[0]);
      ch.data.datasets[0].data = rows.map((r) => r[1].real + r[1].sim);
      ch.data.datasets[0].backgroundColor = rows.map((r) => CATEGORY_COLORS[r[0]]);
      ch.update(mode);
    }
    if (charts['chart-topcat'] && visibleIds.has('chart-topcat')) {
      const items = feed.map((f) => ({ category: f.category, simulated: f.simulated })).concat(iocs.map((i) => ({ category: i.category, simulated: i.simulated })));
      const rows = top(splitCount(items, (x) => x.category), 10);
      const ch = charts['chart-topcat'];
      ch.data.labels = rows.map((r) => r[0]);
      ch.data.datasets = realSimDatasets(rows, rows.map((r) => CATEGORY_COLORS[r[0]] || C.cyan));
      ch.update(mode);
    }
    if (charts['chart-timeline'] && visibleIds.has('chart-timeline')) {
      const h = hours24(); const real = new Array(24).fill(0), sim = new Array(24).fill(0), crit = new Array(24).fill(0);
      for (const f of feed) { const i = h.idx(f.ts); if (i < 0) continue; f.simulated ? sim[i]++ : real[i]++; if (f.severity === 'critical') crit[i]++; }
      const ch = charts['chart-timeline'];
      ch.data.labels = h.labels;
      ch.data.datasets = [
        { label: 'Real alerts', data: real, borderColor: C.cyan, backgroundColor: 'rgba(0,229,255,0.12)', fill: true, borderWidth: 2 },
        { label: 'Simulated alerts', data: sim, borderColor: C.sim, borderDash: [4, 4], backgroundColor: 'rgba(255,159,28,0.06)', fill: true, borderWidth: 1.5 },
        { label: 'Critical (all)', data: crit, borderColor: C.red, borderWidth: 1.5, fill: false },
      ];
      ch.update(mode);
    }
    if (charts['chart-ioc'] && visibleIds.has('chart-ioc')) {
      const h = hours24(); const types = { IP: ['ip'], Domain: ['domain'], URL: ['url'], Hash: ['sha256', 'md5', 'sha1'] };
      const colors = { IP: C.cyan, Domain: '#b388ff', URL: '#ff9f1c', Hash: '#ff5ec4' };
      const data = {}; Object.keys(types).forEach((k) => (data[k] = new Array(24).fill(0))); const simD = new Array(24).fill(0);
      for (const i of iocs) {
        const idx = i.firstSeenMs ? h.idx(i.firstSeenMs) : -1; if (idx < 0) continue;
        if (i.simulated) { simD[idx]++; continue; }
        for (const [k, v] of Object.entries(types)) if (v.includes(i.type)) data[k][idx]++;
      }
      let cum = 0; const cumulative = h.labels.map((_, i) => (cum += Object.keys(types).reduce((a, k) => a + data[k][i], 0) + simD[i]));
      const ch = charts['chart-ioc'];
      ch.data.labels = h.labels;
      ch.data.datasets = [
        ...Object.keys(types).map((k) => ({ type: 'bar', label: k, data: data[k], backgroundColor: colors[k], stack: 'i', borderRadius: 2 })),
        { type: 'bar', label: 'Simulated', data: simD, backgroundColor: C.simSoft, borderColor: C.sim, borderWidth: 1, stack: 'i' },
        { type: 'line', label: 'Cumulative (24h)', data: cumulative, borderColor: '#e6f7ff', borderWidth: 1.5, pointRadius: 0, yAxisID: 'y2', tension: 0.3 },
      ];
      ch.update(mode);
    }
  }

  SOC.charts = {
    init() {
      if (!window.Chart) { document.getElementById('charts').insertAdjacentHTML('afterbegin', '<p class="note warn">Chart.js failed to load.</p>'); return; }
      build();
      const io = new IntersectionObserver((entries) => {
        entries.forEach((en) => { const id = en.target.querySelector('canvas').id; if (en.isIntersecting) { visibleIds.add(id); dirty = true; } else visibleIds.delete(id); });
      }, { threshold: 0.05 });
      document.querySelectorAll('#charts .chart-card').forEach((c) => io.observe(c));
      ['data:changed', 'scope', 'purge', 'map:events'].forEach((ev) => SOC.bus.on(ev, () => (dirty = true)));
      timer = SOC.timers.interval(() => { if (dirty && !document.hidden) update(); }, 2500);
      SOC.timers.interval(() => { dirty = true; }, 60000); // hourly buckets move with time
    },
    refresh: () => { dirty = true; update(); },
    resize: () => Object.values(charts).forEach((c) => c.resize()),
    _charts: charts,
  };
})();
