/**
 * SOC Terminal — a command interpreter over the dashboard's own data.
 * It never executes system commands; it only queries the in-browser store and the proxy API.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const { esc, fmtNum, fmtTime, ago, toMs, SEVERITIES } = SOC.util;

  let out, input, history = [], hIdx = -1;

  const print = (html, cls = '') => { out.insertAdjacentHTML('beforeend', `<div class="tl ${cls}">${html}</div>`); while (out.children.length > 600) out.firstElementChild.remove(); out.scrollTop = out.scrollHeight; };
  const line = (k, v, cls = '') => `<span class="tk">${esc(k.padEnd(22, ' '))} </span><span class="${cls}">${v}</span>`;
  const sev = (s) => `<span class="sev-${s}">[${s.toUpperCase()}]</span>`;

  const COMMANDS = {
    help: { desc: 'List available commands', run() {
      print('<b class="cyan">SOC TERMINAL — available commands</b>');
      Object.entries(COMMANDS).forEach(([k, c]) => print(line(k + (c.args ? ' ' + c.args : ''), esc(c.desc))));
      print('<span class="muted">Shortcuts: ↑/↓ history · Tab completion · Ctrl+L clear · ` focus terminal. This terminal queries dashboard data only; no system command is executed.</span>');
    } },
    status: { desc: 'Platform status', run() {
      const m = SOC.metrics.compute(); const api = SOC.api.status;
      print('<b class="cyan">PLATFORM STATUS</b>');
      print(line('Proxy API', api.online === null ? 'checking…' : api.online ? `<span class="ok">ONLINE</span> (${api.latencyMs ?? '?'} ms)` : `<span class="bad">OFFLINE</span> — ${esc(api.lastError || '')}`));
      print(line('WebSocket', esc(api.ws).toUpperCase()));
      print(line('Mode', SOC.sim.isDemo() ? '<span class="warn">DEMO (simulated data present)</span>' : 'LIVE (real sources only)'));
      print(line('Data scope', S.scope.toUpperCase()));
      print(line('Uptime (dashboard)', SOC.clock.uptime()));
      print(line('Events', `${fmtNum(m.events.total)} (real ${fmtNum(m.events.real)} / sim ${fmtNum(m.events.sim)})`));
      print(line('Open incidents', `${m.open.total} (real ${m.open.real} / sim ${m.open.sim})`));
      print(line('IOCs in memory', fmtNum(S.iocs.size)));
      print(line('KEV entries', fmtNum(S.vulns.length)));
      const ms = SOC.map.stats(); print(line('Map', `${ms.visible} events · ${ms.activeArcs} active arcs · quality ${ms.quality}`));
      print(line('Animations', SOC.anim.paused ? 'PAUSED' : SOC.anim.reducedMotion ? 'REDUCED MOTION' : 'RUNNING'));
      print(line('Refresh interval', SOC.ui.refreshSec() + ' s'));
    } },
    threats: { desc: 'Top threat categories, malware families and targets', run() {
      const ev = S.visibleMapEvents(); const iocs = S.visibleIocs();
      const count = (arr, f) => { const m = {}; arr.forEach((x) => { const k = f(x); if (k) m[k] = (m[k] || 0) + 1; }); return Object.entries(m).sort((a, b) => b[1] - a[1]); };
      print('<b class="cyan">THREAT LANDSCAPE</b> <span class="muted">(scope ' + S.scope + ')</span>');
      print('<u>Categories (map events)</u>'); count(ev, (e) => e.category).slice(0, 8).forEach(([k, v]) => print(line('  ' + k, String(v))));
      print('<u>Malware families (IOCs)</u>'); const fam = count(iocs, (i) => i.malware).slice(0, 8); fam.length ? fam.forEach(([k, v]) => print(line('  ' + k, String(v)))) : print('  <span class="muted">none reported</span>');
      print('<u>Most targeted countries</u>'); const t = count(ev, (e) => e.dstCountry).slice(0, 5); t.length ? t.forEach(([k, v]) => print(line('  ' + SOC.geo.label(k), String(v)))) : print('  <span class="muted">no target data</span>');
    } },
    alerts: { args: '[n]', desc: 'Last n alerts (default 10)', run(a) { listAlerts(S.visibleFeed(), Number(a[0]) || 10, 'LATEST ALERTS'); } },
    critical: { args: '[n]', desc: 'Last n CRITICAL alerts', run(a) { listAlerts(S.visibleFeed().filter((e) => e.severity === 'critical'), Number(a[0]) || 10, 'CRITICAL ALERTS'); } },
    sources: { desc: 'Threat Intelligence sources and sync state', run() {
      print('<b class="cyan">THREAT INTELLIGENCE SOURCES</b>');
      if (!S.sources.size) print('<span class="bad">Proxy unreachable — no source status.</span> ' + esc(SOC.api.status.lastError || ''));
      for (const s of S.sources.values()) {
        const st = s.status === 'ok' ? (s.stale ? '<span class="warn">STALE</span>' : '<span class="ok">OK</span>') : s.status === 'disabled' ? '<span class="muted">NOT CONFIGURED</span>' : `<span class="bad">${esc(s.status.toUpperCase())}</span>`;
        print(line(s.name, `${st} · last sync ${s.lastSync ? esc(ago(toMs(s.lastSync))) : 'never'}${s.counts ? ` · ${s.counts.iocs} IOC / ${s.counts.events} geo / ${s.counts.vulns} vuln` : ''}${s.error ? ' · <span class="muted">' + esc(s.error) + '</span>' : ''}`));
      }
      (S.links || []).forEach((l) => print(line(l.name, '<span class="muted">LINK ONLY (no public API)</span> ' + esc(l.homepage))));
    } },
    clock: { desc: 'World clocks', run() { print('<b class="cyan">WORLD CLOCKS</b>'); SOC.clock.snapshot().forEach((c) => print(line(c.label, `<span class="mono">${esc(c.time)}</span> ${esc(c.date)} <span class="muted">${esc(c.offset)} · ${esc(c.tz)}</span>`))); print(line('Browser TZ', esc(SOC.clock.localTz))); } },
    clear: { desc: 'Clear the terminal', run() { out.innerHTML = ''; } },
    ioc: { args: '<value>', desc: 'Search an IP / domain / URL / hash / CVE in the sources', async run(a) {
      if (!a[0]) return print('<span class="bad">usage: ioc &lt;value&gt;</span>');
      print(`<span class="muted">searching ${esc(a[0])}…</span>`);
      const r = await SOC.intel.runSearch(a.join(' '));
      if (!r) return;
      if (r.error) return print(`<span class="bad">${esc(r.error)}</span>`);
      if (r.notice) print(`<span class="warn">${esc(r.notice)}</span>`);
      if (!r.results.length) print('No match in connected sources <span class="muted">(absence of result ≠ benign)</span>');
      r.results.slice(0, 15).forEach((x) => print(line(`  ${x.source}`, `${esc(x.type || '')} · ${esc(x.malware || x.threatType || x.category || '')} · conf ${esc(x.confidence ?? 'n/a')} · ${esc(x.firstSeen ? fmtTime(toMs(x.firstSeen)) : 'n/a')}${x.via === 'demo' ? ' <span class="sim-badge">SIMULATED</span>' : ''}`)));
      (r.lookups || []).forEach((l) => print(line('  lookup ' + l.source, esc(l.status) + (l.error ? ' · ' + esc(l.error) : ''), l.status === 'error' ? 'bad' : 'muted')));
    } },
    demo: { args: 'on|off', desc: 'Toggle DEMONSTRATION mode', run(a) { const v = (a[0] || '').toLowerCase(); if (!['on', 'off'].includes(v)) return print(`demo mode is ${SOC.sim.isDemo() ? 'ON' : 'OFF'} · usage: demo on|off`); SOC.sim.setDemo(v === 'on'); print(`DEMO mode ${v.toUpperCase()}`, 'ok'); } },
    simulate: { args: '<scenario>', desc: 'Launch a simulated scenario: ' + 'ddos|phishing|malware|ransomware|exfiltration|c2', run(a) { const k = (a[0] || '').toLowerCase(); if (!SOC.sim.launch(k)) return print(`<span class="bad">unknown scenario.</span> available: ${SOC.sim.scenarios().join(', ')}`); print(`<span class="warn">SIMULATION</span> ${esc(k)} started — events are labelled SIMULATED`); } },
    sync: { args: '[source-id]', desc: 'Refresh source status, or force a proxy re-sync of one source', async run(a) {
      if (a[0]) { if (!S.sources.has(a[0])) return print(`<span class="bad">unknown source.</span> ids: ${[...S.sources.keys()].join(', ')}`); print(`requesting re-sync of ${esc(a[0])}…`); await SOC.intel.refreshSource(a[0]); const s = S.sources.get(a[0]); print(line(s.name, esc(s.status) + (s.error ? ' · ' + esc(s.error) : ''))); }
      else { await SOC.intel.sync(); print(`sources refreshed (${S.sources.size} connectors)`, 'ok'); }
    } },
    scope: { args: 'all|real|sim', desc: 'Set the data scope of the whole dashboard', run(a) { const v = (a[0] || '').toLowerCase(); if (!['all', 'real', 'sim'].includes(v)) return print('scope is ' + S.scope + ' · usage: scope all|real|sim'); SOC.ui.setScope(v); print('scope = ' + v, 'ok'); } },
    filter: { args: '<category>|all', desc: 'Filter the map by threat category', run(a) { const q = a.join(' ').toLowerCase(); if (!q || q === 'all') { SOC.map.setFilter('__all'); return print('map filter cleared', 'ok'); } const c = SOC.util.CATEGORIES.find((x) => x.toLowerCase().startsWith(q)); if (!c) return print('<span class="bad">unknown category.</span> ' + SOC.util.CATEGORIES.join(', ')); SOC.map.setFilter(c, true); print('map filter = ' + c, 'ok'); } },
    incidents: { desc: 'List incidents', run() { const l = [...S.incidents.values()].filter(S.inScope); if (!l.length) return print('<span class="muted">no incident (no real case-management connector; DEMO scenarios create simulated incidents)</span>'); l.forEach((i) => print(`${sev(i.severity)} ${esc(i.id)} ${esc(i.status.padEnd(10))} ${esc(i.title)} ${i.simulated ? '<span class="sim-badge">SIMULATED</span>' : ''}`)); } },
    history: { desc: 'Command history', run() { history.slice().reverse().forEach((h, i) => print(`${String(i + 1).padStart(3)}  ${esc(h)}`)); } },
  };

  function listAlerts(list, n, title) {
    print(`<b class="cyan">${title}</b> <span class="muted">(${list.length} in scope ${S.scope})</span>`);
    if (!list.length) return print('<span class="muted">none</span>');
    list.slice(-n).reverse().forEach((e) => print(`<span class="mono muted">${esc(fmtTime(e.ts).slice(5, 19))}</span> ${sev(e.severity)} <span class="mono">${esc(e.eventId)}</span> ${esc(e.title)} <span class="muted">· ${e.simulated ? '<span class="sim-badge">SIMULATED</span>' : esc(e.source)} · ${esc(e.status)}</span>`));
  }

  async function exec(raw) {
    const cmd = raw.trim(); if (!cmd) return;
    history.unshift(cmd); history = history.slice(0, 100); hIdx = -1;
    SOC.util.safeStorage.set('soc.termHistory', history.slice(0, 30));
    print(`<span class="prompt">soc@command-center:~$</span> ${esc(cmd)}`, 'echo');
    const [name, ...args] = cmd.split(/\s+/);
    const c = COMMANDS[name.toLowerCase()];
    if (!c) return print(`<span class="bad">command not found: ${esc(name)}</span> — type <b>help</b>`);
    try { await c.run(args); } catch (e) { print(`<span class="bad">error: ${esc(e.message)}</span>`); }
  }

  SOC.terminal = {
    init() {
      out = document.getElementById('term-out'); input = document.getElementById('term-input');
      history = SOC.util.safeStorage.get('soc.termHistory', []);
      document.getElementById('term-form').addEventListener('submit', (e) => { e.preventDefault(); const v = input.value; input.value = ''; exec(v); });
      input.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowUp') { e.preventDefault(); if (hIdx < history.length - 1) input.value = history[++hIdx]; }
        else if (e.key === 'ArrowDown') { e.preventDefault(); hIdx > 0 ? (input.value = history[--hIdx]) : ((hIdx = -1), (input.value = '')); }
        else if (e.key === 'Tab') { e.preventDefault(); const v = input.value.trim().toLowerCase(); const m = Object.keys(COMMANDS).filter((k) => k.startsWith(v)); if (m.length === 1) input.value = m[0] + ' '; else if (m.length) print(m.join('  '), 'muted'); }
        else if (e.key === 'l' && e.ctrlKey) { e.preventDefault(); out.innerHTML = ''; }
      });
      out.addEventListener('click', () => input.focus());
      print('<b class="cyan">SOC COMMAND CENTER · terminal v1.0</b> — type <b>help</b>. <span class="muted">Queries dashboard data only.</span>');
      SOC.bus.on('feed:added', (list) => { const c = list.filter((e) => e.severity === 'critical' && S.inScope(e)); if (c.length && document.body.classList.contains('term-follow')) c.forEach((e) => print(`${sev('critical')} ${esc(e.title)} ${e.simulated ? '<span class="sim-badge">SIMULATED</span>' : ''}`)); });
    },
    exec,
    commands: () => Object.keys(COMMANDS),
  };
})();
