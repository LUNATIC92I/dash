/**
 * SOC operational metrics — animated KPI cards computed from the store.
 * Each card shows the scoped total and its REAL / SIM split, so simulated numbers are never mistaken for real ones.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const { fmtNum, esc } = SOC.util;

  const CARDS = [
    { id: 'events', label: 'Events detected', icon: '◉', tone: 'cyan', hint: 'All events in the SOC stream (feed)' },
    { id: 'critical', label: 'Critical alerts', icon: '⬢', tone: 'red', hint: 'Severity CRITICAL' },
    { id: 'high', label: 'High alerts', icon: '▲', tone: 'orange', hint: 'Severity HIGH' },
    { id: 'medium', label: 'Medium alerts', icon: '◆', tone: 'yellow', hint: 'Severity MEDIUM' },
    { id: 'low', label: 'Low alerts', icon: '●', tone: 'green', hint: 'Severity LOW' },
    { id: 'open', label: 'Incidents open', icon: '⚑', tone: 'red', hint: 'Requires a case-management connector for real incidents; demo incidents are simulated' },
    { id: 'resolved', label: 'Incidents resolved', icon: '✔', tone: 'green', hint: 'Closed incidents' },
    { id: 'ips', label: 'Malicious IPs', icon: '⌖', tone: 'cyan', hint: 'Unique IPv4 indicators' },
    { id: 'domains', label: 'Suspicious domains', icon: '⌘', tone: 'violet', hint: 'Unique domain indicators + hosts of malicious URLs' },
    { id: 'hashes', label: 'Malicious hashes', icon: '#', tone: 'orange', hint: 'Unique MD5 / SHA1 / SHA256' },
    { id: 'hosts', label: 'Hosts possibly compromised', icon: '⛶', tone: 'red', hint: 'Requires an EDR connector for real data; demo hosts are simulated' },
  ];

  const shown = {};   // id -> currently displayed number
  let els = {}, prev = null, raf = null;

  function compute() {
    const r = {}, s = {};
    CARDS.forEach((c) => { r[c.id] = 0; s[c.id] = 0; });
    for (const e of S.feed) { const t = e.simulated ? s : r; t.events++; if (t[e.severity] !== undefined) t[e.severity]++; }
    for (const i of S.incidents.values()) { const t = i.simulated ? s : r; i.status === 'RESOLVED' ? t.resolved++ : t.open++; }
    const domains = { r: new Set(), s: new Set() };
    for (const i of S.iocs.values()) {
      const t = i.simulated ? s : r;
      if (i.type === 'ip') t.ips++;
      else if (['sha256', 'md5', 'sha1'].includes(i.type)) t.hashes++;
      else if (i.type === 'domain') (i.simulated ? domains.s : domains.r).add(String(i.value).toLowerCase());
      else if (i.type === 'url' && i.host && !/^\d+\.\d+\.\d+\.\d+$/.test(i.host)) (i.simulated ? domains.s : domains.r).add(i.host.toLowerCase());
    }
    r.domains = domains.r.size; s.domains = domains.s.size;
    for (const h of S.compromisedHosts.values()) (h.simulated ? s : r).hosts++;
    const out = {};
    for (const c of CARDS) out[c.id] = { real: r[c.id], sim: s[c.id], total: S.scope === 'real' ? r[c.id] : S.scope === 'sim' ? s[c.id] : r[c.id] + s[c.id] };
    return out;
  }

  function animateTo(values) {
    cancelAnimationFrame(raf);
    const from = { ...shown }; const t0 = performance.now(); const dur = SOC.anim.reducedMotion || SOC.anim.paused ? 0 : 900;
    const step = (now) => {
      const k = dur ? Math.min(1, (now - t0) / dur) : 1; const ease = 1 - Math.pow(1 - k, 3);
      for (const c of CARDS) {
        const v = Math.round((from[c.id] || 0) + (values[c.id].total - (from[c.id] || 0)) * ease);
        if (v !== shown[c.id]) { shown[c.id] = v; els[c.id].value.textContent = fmtNum(v); }
      }
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  }

  function update() {
    const v = compute();
    for (const c of CARDS) {
      const e = els[c.id];
      e.split.innerHTML = `<span class="r">REAL ${fmtNum(v[c.id].real)}</span><span class="s">SIM ${fmtNum(v[c.id].sim)}</span>`;
      if (prev && v[c.id].total > prev[c.id].total) {
        const d = v[c.id].total - prev[c.id].total;
        e.delta.textContent = `▲ +${fmtNum(d)}`; e.delta.classList.remove('flash'); void e.delta.offsetWidth; e.delta.classList.add('flash');
        if (c.id === 'critical' || c.id === 'open') { e.card.classList.add('alarm'); clearTimeout(e.alarmT); e.alarmT = setTimeout(() => e.card.classList.remove('alarm'), 60000); }
      }
    }
    animateTo(v); prev = v;
  }

  let pending = false;
  const schedule = () => { if (pending) return; pending = true; setTimeout(() => { pending = false; update(); }, 250); };

  SOC.metrics = {
    init() {
      const root = document.getElementById('metrics');
      root.innerHTML = CARDS.map((c) => `
        <article class="metric tone-${c.tone}" data-metric="${c.id}" title="${esc(c.hint)}" tabindex="0">
          <div class="metric-top"><span class="metric-ico" aria-hidden="true">${c.icon}</span><span class="metric-label">${esc(c.label)}</span></div>
          <div class="metric-value mono">0</div>
          <div class="metric-foot"><span class="metric-split"></span><span class="metric-delta"></span></div>
        </article>`).join('');
      CARDS.forEach((c) => {
        const card = root.querySelector(`[data-metric="${c.id}"]`);
        els[c.id] = { card, value: card.querySelector('.metric-value'), split: card.querySelector('.metric-split'), delta: card.querySelector('.metric-delta') };
        shown[c.id] = 0;
      });
      root.addEventListener('click', (e) => {
        const card = e.target.closest('[data-metric]'); if (!card) return;
        const id = card.dataset.metric;
        if (['critical', 'high', 'medium', 'low'].includes(id)) { const chip = document.querySelector(`#feed-sev [data-sev="${id}"]`); chip.dispatchEvent(new MouseEvent('click', { bubbles: true, shiftKey: true })); SOC.ui.toast(`Event stream filtered on ${id.toUpperCase()} (click again a chip to widen)`, 'info'); }
        else if (['ips', 'domains', 'hashes'].includes(id)) { document.querySelector('#intel-tabs [data-tab="iocs"]').click(); const t = { ips: 'ip', domains: 'domain', hashes: 'hash' }[id]; setTimeout(() => { const b = document.querySelector(`[data-ioctype="${t}"]`); if (b) b.click(); }, 0); }
        else if (id === 'open' || id === 'resolved' || id === 'hosts') SOC.sim.showIncidents();
      });
      ['data:changed', 'scope', 'purge', 'feed:updated', 'incidents:changed'].forEach((ev) => SOC.bus.on(ev, schedule));
      update();
    },
    compute,
  };
})();
