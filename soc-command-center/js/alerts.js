/**
 * Live Security Events — SOC terminal-style stream.
 * Search, severity filters, pause/resume (buffered), auto-scroll, click for details.
 * Every simulated line carries a SIMULATED tag; real lines name their intelligence source.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const { esc, fmtTime, SEVERITIES } = SOC.util;
  const maxRendered = window.SOC_CONFIG.feed.maxRendered;

  const sevOn = new Set(SEVERITIES);
  let query = '', paused = false, buffered = 0, autoScroll = true, listEl, renderQueued = false;

  const matches = (e) => S.inScope(e) && sevOn.has(e.severity) && (!query || `${e.title} ${e.description} ${e.source} ${e.eventId} ${e.category} ${e.status}`.toLowerCase().includes(query));

  function rowHtml(e, fresh) {
    return `<li class="ev sev-${e.severity} ${e.simulated ? 'is-sim' : ''} ${fresh ? 'fresh' : ''}" data-id="${esc(e.id)}" tabindex="0">
      <span class="ev-ts mono" title="${esc(fmtTime(e.ts))}">${esc(Date.now() - e.ts < 86400e3 ? fmtTime(e.ts).slice(11, 19) : fmtTime(e.ts).slice(0, 10))}</span>
      <span class="ev-sev">[${e.severity.toUpperCase()}]</span>
      <span class="ev-id mono">${esc(e.eventId)}</span>
      <span class="ev-title">${esc(e.title)}</span>
      <span class="ev-src">${e.simulated ? '<b class="sim-badge">SIMULATED</b>' : esc(e.source)}</span>
      <span class="ev-status st-${esc(e.status.toLowerCase())}">${esc(e.status)}</span>
    </li>`;
  }

  function fullRender() {
    renderQueued = false;
    const list = S.feed.filter(matches).slice(-maxRendered);
    listEl.innerHTML = list.length ? list.map((e) => rowHtml(e, false)).join('') : `<li class="ev-empty">${S.feed.length ? 'No event matches the current filters.' : 'Waiting for events… (real sources via proxy, or enable DEMO mode)'}</li>`;
    updateCounters();
    if (autoScroll) listEl.scrollTop = listEl.scrollHeight;
  }
  const queueRender = () => { if (!renderQueued) { renderQueued = true; requestAnimationFrame(fullRender); } };

  function onAdded(added) {
    if (paused) { buffered += added.filter(matches).length; updateCounters(); return; }
    const show = added.filter(matches);
    if (!show.length) { updateCounters(); return; }
    // if the batch arrives out of order (older real data), do a full sorted render
    const last = listEl.lastElementChild;
    const lastTs = last && last.dataset.id ? (S.feed.find((f) => f.id === last.dataset.id) || {}).ts || 0 : 0;
    if (show.length > 20 || show.some((e) => e.ts < lastTs)) return queueRender();
    const empty = listEl.querySelector('.ev-empty'); if (empty) empty.remove();
    listEl.insertAdjacentHTML('beforeend', show.map((e) => rowHtml(e, !SOC.anim.reducedMotion)).join(''));
    while (listEl.children.length > maxRendered) listEl.firstElementChild.remove();
    updateCounters();
    if (autoScroll) listEl.scrollTo({ top: listEl.scrollHeight, behavior: SOC.anim.reducedMotion || SOC.anim.paused ? 'auto' : 'smooth' });
  }

  function updateCounters() {
    const v = S.feed.filter((e) => S.inScope(e));
    const counts = {}; SEVERITIES.forEach((s) => (counts[s] = 0)); v.forEach((e) => counts[e.severity]++);
    SEVERITIES.forEach((s) => { const b = document.querySelector(`#feed-sev [data-sev="${s}"] small`); if (b) b.textContent = counts[s]; });
    document.getElementById('feed-total').textContent = `${v.length} events`;
    const pb = document.getElementById('btn-feed-pause');
    pb.textContent = paused ? `▶ RESUME${buffered ? ' (' + buffered + ' new)' : ''}` : '❚❚ PAUSE';
    pb.classList.toggle('on', paused);
  }

  function openDetail(id) {
    const e = S.feed.find((f) => f.id === id); if (!e) return;
    const actions = [];
    if (e.simulated && e.status !== 'RESOLVED') {
      actions.push({ label: 'Acknowledge → INVESTIGATING', fn: () => { S.updateFeedStatus(e.id, 'INVESTIGATING'); queueRender(); } });
      actions.push({ label: 'Mark RESOLVED', fn: () => { S.updateFeedStatus(e.id, 'RESOLVED'); if (e.incidentId) SOC.sim.resolveIncident(e.incidentId); queueRender(); } });
    }
    if (e.srcIp) actions.push({ label: 'Search IOC', fn: () => { document.querySelector('#intel-tabs [data-tab="search"]').click(); SOC.intel.runSearch(e.srcIp); } });
    if (e.iocKey && S.iocs.has(e.iocKey)) actions.push({ label: 'Open indicator', fn: () => SOC.intel.openIoc(e.iocKey) });
    SOC.ui.detail({
      title: e.title, severity: e.severity, simulated: e.simulated,
      fields: [['Event ID', e.eventId, { mono: true, copy: true }], ['Timestamp (UTC)', fmtTime(e.ts)], ['Severity', e.severity.toUpperCase()], ['Category', e.category || '—'],
        ['Source', e.simulated ? 'SOC simulation engine (DEMO MODE)' : e.source], ['Status', e.status],
        ...(e.host ? [['Asset', e.host, { mono: true }]] : []), ...(e.srcIp ? [['Source IP', e.srcIp, { mono: true, copy: true }]] : []), ...(e.dstIp ? [['Destination IP', e.dstIp, { mono: true }]] : []),
        ...(e.mitre ? [['MITRE ATT&CK', e.mitre]] : [])],
      description: e.description,
      links: e.reference && !e.simulated ? [{ label: 'Open source record', url: e.reference }] : [],
      actions,
    });
  }

  SOC.alerts = {
    init() {
      listEl = document.getElementById('feed-list');
      document.getElementById('feed-sev').innerHTML = SEVERITIES.map((s) => `<button class="chip sev-chip sev-${s} on" data-sev="${s}" aria-pressed="true">${s.toUpperCase()} <small>0</small></button>`).join('');
      document.getElementById('feed-sev').addEventListener('click', (e) => {
        const b = e.target.closest('[data-sev]'); if (!b) return;
        const s = b.dataset.sev;
        if (e.shiftKey) { sevOn.clear(); sevOn.add(s); } else if (sevOn.has(s) && sevOn.size > 1) sevOn.delete(s); else sevOn.add(s);
        document.querySelectorAll('#feed-sev [data-sev]').forEach((x) => { x.classList.toggle('on', sevOn.has(x.dataset.sev)); x.setAttribute('aria-pressed', sevOn.has(x.dataset.sev)); });
        queueRender();
      });
      let t; document.getElementById('feed-search').addEventListener('input', (e) => { clearTimeout(t); t = setTimeout(() => { query = e.target.value.trim().toLowerCase(); queueRender(); }, 150); });
      document.getElementById('btn-feed-pause').addEventListener('click', () => SOC.alerts.setPaused(!paused));
      document.getElementById('btn-feed-autoscroll').addEventListener('click', (e) => { autoScroll = !autoScroll; e.currentTarget.classList.toggle('on', autoScroll); e.currentTarget.setAttribute('aria-pressed', autoScroll); if (autoScroll) listEl.scrollTop = listEl.scrollHeight; });
      document.getElementById('btn-feed-export').addEventListener('click', exportCsv);
      listEl.addEventListener('click', (e) => { const li = e.target.closest('[data-id]'); if (li) openDetail(li.dataset.id); });
      listEl.addEventListener('keydown', (e) => { if (e.key === 'Enter') { const li = e.target.closest('[data-id]'); if (li) openDetail(li.dataset.id); } });
      SOC.bus.on('feed:added', onAdded);
      SOC.bus.on('feed:updated', queueRender);
      ['scope', 'purge'].forEach((ev) => SOC.bus.on(ev, queueRender));
      fullRender();
    },
    setPaused(p) { paused = p; if (!paused) { buffered = 0; queueRender(); } updateCounters(); },
    isPaused: () => paused,
    openDetail,
  };

  function exportCsv() {
    const rows = S.feed.filter(matches);
    const head = ['timestamp_utc', 'severity', 'event_id', 'category', 'source', 'simulated', 'status', 'title', 'description'];
    const q = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const csv = [head.join(',')].concat(rows.map((e) => [fmtTime(e.ts), e.severity, e.eventId, e.category, e.simulated ? 'SIMULATION' : e.source, e.simulated, e.status, e.title, e.description].map(q).join(','))).join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = `soc-events-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '')}.csv`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    SOC.ui.toast(`Exported ${rows.length} events (CSV)`, 'ok');
  }
})();
