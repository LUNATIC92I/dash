/**
 * DEMONSTRATION mode — cyber attack simulation engine.
 * Everything generated here is flagged `simulated: true` and rendered with a SIMULATED badge.
 * Simulated infrastructure only uses reserved ranges: RFC 5737 documentation IPs (192.0.2.0/24,
 * 198.51.100.0/24, 203.0.113.0/24), RFC 1918 internal IPs and the RFC 2606 ".example" TLD.
 * Simulated origins are random and carry no attribution.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const cfg = window.SOC_CONFIG.demo;
  const { esc, fmtTime } = SOC.util;

  let demo = false, ambientTimer = null, intensity = 1;
  const running = new Map(); // scenarioRunId -> { timers:[], name }
  let seq = 0;

  const ORIGINS = ['US', 'CN', 'RU', 'BR', 'IN', 'DE', 'NL', 'FR', 'GB', 'VN', 'ID', 'KR', 'TR', 'UA', 'RO', 'NG', 'ZA', 'IR', 'KP', 'SG', 'JP', 'MX', 'AR', 'PL', 'TH', 'EG', 'PK', 'CA', 'IT', 'ES', 'HK', 'TW', 'MA', 'KE', 'BD', 'SE', 'CO'];
  const rnd = (a) => a[Math.floor(Math.random() * a.length)];
  const int = (a, b) => a + Math.floor(Math.random() * (b - a + 1));
  const docIp = () => `${rnd(['192.0.2', '198.51.100', '203.0.113'])}.${int(1, 254)}`;
  const intIp = () => `10.${int(10, 40)}.${int(0, 255)}.${int(2, 254)}`;
  const host = () => `${rnd(['WKS', 'SRV', 'LAP', 'VDI'])}-${rnd(['ABJ', 'PAR', 'LDN', 'NYC', 'JNB', 'SGP', 'DXB', 'FRA'])}-${int(100, 999)}`;
  const hex = (n) => Array.from(crypto.getRandomValues(new Uint8Array(n / 2)), (b) => b.toString(16).padStart(2, '0')).join('');
  const site = () => rnd(cfg.protectedSites);
  const origin = (exclude) => { let o; do { o = rnd(ORIGINS); } while (o === exclude); return o; };
  const id = (p) => `sim-${p}-${Date.now().toString(36)}-${(seq++).toString(36)}`;

  const NOTE = ' [SIMULATED — demonstration data, randomly generated origin, no attribution]';

  function mapEvent(category, severity, src, dst, extra = {}) {
    S.addMapEvents([{ id: id('map'), ts: Date.now(), category, severity, srcCountry: src, dstCountry: dst, srcIp: extra.srcIp || null, dstIp: extra.dstIp || null,
      source: 'SIMULATION', kind: 'simulated', simulated: true, description: (extra.description || `${category} activity`) + NOTE }]);
  }
  function feed(severity, category, title, description, extra = {}) {
    S.addFeed([{ id: id('feed'), ts: Date.now(), severity, category, title, description: description + NOTE, source: 'SIMULATION', simulated: true, status: extra.status || 'NEW', ...extra }]);
  }
  function ioc(type, value, malware, category, confidence = 80) {
    S.addIocs([{ id: id('ioc'), type, value, malware, threatType: 'simulated indicator', category, confidence, firstSeen: new Date().toISOString(), tags: ['demo'], source: 'SIMULATION', simulated: true, host: type === 'url' ? new URL(value).hostname : undefined }]);
  }
  function incident(title, severity, scenario) {
    const inc = { id: id('inc').replace('sim-inc', 'INC'), title, severity, status: 'OPEN', opened: Date.now(), simulated: true, scenario };
    S.upsertIncident(inc); return inc;
  }

  /* --------------------------------------------------------------- scenarios */
  const SCENARIOS = {
    ddos: { label: 'DDoS attack', icon: '⇶', run(ctx) {
      const s = site(); const target = docIp();
      const inc = incident(`DDoS against ${s.name}`, 'critical', 'ddos');
      ctx.at(0, () => feed('high', 'DDoS', `Volumetric UDP flood detected on edge ${target} (${s.name})`, `NetFlow anomaly: 38 Gbps inbound UDP/123 & UDP/53 reflection towards ${target}.`, { dstIp: target, incidentId: inc.id, mitre: 'T1498.002 Reflection Amplification' }));
      for (let i = 0; i < 26; i++) ctx.at(300 + i * 280, () => mapEvent('DDoS', i % 6 === 0 ? 'critical' : 'high', origin(s.cc), s.cc, { srcIp: docIp(), dstIp: target, description: `Botnet node flooding ${s.name}` }));
      ctx.at(4000, () => feed('critical', 'DDoS', `Layer 7 HTTP flood — ${int(300, 900)}k req/s on online-banking front-end`, 'WAF reports randomized GET flood with rotating user-agents from ~12,000 sources.', { dstIp: target, incidentId: inc.id, mitre: 'T1499.002 Service Exhaustion Flood' }));
      ctx.at(7000, () => { feed('info', 'DDoS', 'Upstream scrubbing mitigation engaged (BGP diversion)', 'Traffic diverted to scrubbing centre; legitimate traffic latency +40 ms.', { status: 'CONTAINED', incidentId: inc.id }); S.upsertIncident({ id: inc.id, status: 'CONTAINED' }); });
      ctx.at(20000, () => resolve(inc.id));
    } },
    phishing: { label: 'Phishing campaign', icon: '✉', run(ctx) {
      const dom = `secure-${rnd(['login', 'verify', 'account', 'update'])}-${int(10, 99)}.example`;
      const url = `https://${dom}/auth/${hex(8)}`;
      const inc = incident(`Phishing campaign via ${dom}`, 'high', 'phishing');
      const o = origin();
      ctx.at(0, () => { ioc('domain', dom, 'Phishing kit', 'Phishing'); feed('medium', 'Phishing', `Phishing campaign: ${int(20, 80)} emails with lookalike domain ${dom}`, 'Secure email gateway clustered messages with spoofed sender and credential-harvesting link.', { incidentId: inc.id, mitre: 'T1566.002 Spearphishing Link' }); });
      cfg.protectedSites.slice(0, 5).forEach((s, i) => ctx.at(500 + i * 500, () => mapEvent('Phishing', 'medium', o, s.cc, { srcIp: docIp(), description: `Phishing emails delivered to ${s.name}` })));
      ctx.at(4500, () => { ioc('url', url, 'Phishing kit', 'Phishing'); feed('high', 'Phishing', `User clicked malicious link on ${host()}`, `Proxy log: GET ${url} (category: newly registered domain).`, { incidentId: inc.id, host: host(), mitre: 'T1204.001 Malicious Link' }); });
      ctx.at(8000, () => feed('high', 'Phishing', 'Credential submission to phishing kit detected', 'POST with corporate username to external form; account forced to reset & MFA re-enrolment.', { incidentId: inc.id, status: 'INVESTIGATING', mitre: 'T1056.003 Web Portal Capture' }));
      ctx.at(26000, () => resolve(inc.id));
    } },
    malware: { label: 'Malware infection', icon: '☣', run(ctx) {
      const h = host(), c2 = docIp(), sha = hex(64), s = site(), o = origin(s.cc);
      const inc = incident(`Malware infection on ${h}`, 'high', 'malware');
      ctx.at(0, () => { ioc('sha256', sha, 'SimLoader', 'Malware', 90); feed('high', 'Malware', `EDR: malicious binary executed on ${h}`, `SHA256 ${sha} launched from %APPDATA%; reputation: unknown, behaviour: injector.`, { host: h, incidentId: inc.id, mitre: 'T1204.002 Malicious File' }); mapEvent('Malware', 'high', o, s.cc, { srcIp: docIp(), description: `Malware delivery to ${s.name}` }); });
      ctx.at(2500, () => feed('critical', 'Malware', 'Suspicious PowerShell Execution Detected', `powershell.exe -nop -w hidden -enc <base64> spawned by winword.exe on ${h}.`, { host: h, incidentId: inc.id, mitre: 'T1059.001 PowerShell' }));
      ctx.at(5000, () => { ioc('ip', c2, 'SimLoader', 'C2 Communication', 85); S.addCompromisedHost(h, true); feed('high', 'C2 Communication', `Malicious IP Communication ${h} → ${c2}:443`, 'TLS beacon with self-signed certificate to known-bad infrastructure.', { host: h, srcIp: intIp(), dstIp: c2, incidentId: inc.id, mitre: 'T1071.001 Web Protocols' }); mapEvent('C2 Communication', 'high', s.cc, o, { srcIp: intIp(), dstIp: c2, description: `Outbound beacon from ${s.name}` }); });
      ctx.at(9000, () => { feed('info', 'Malware', `Host ${h} isolated by EDR`, 'Network containment applied; forensic triage package collected.', { host: h, status: 'CONTAINED', incidentId: inc.id }); S.upsertIncident({ id: inc.id, status: 'CONTAINED' }); });
      ctx.at(30000, () => resolve(inc.id));
    } },
    ransomware: { label: 'Ransomware activity', icon: '🔒', run(ctx) {
      const s = site(), o = origin(s.cc), hosts = Array.from({ length: int(3, 6) }, host), sha = hex(64);
      const inc = incident(`Ransomware activity at ${s.name}`, 'critical', 'ransomware');
      ctx.at(0, () => { ioc('sha256', sha, 'SimCrypt', 'Ransomware', 95); feed('critical', 'Ransomware', `Shadow copy deletion on ${hosts[0]} (vssadmin delete shadows /all)`, 'Inhibit system recovery behaviour detected.', { host: hosts[0], incidentId: inc.id, mitre: 'T1490 Inhibit System Recovery' }); mapEvent('Ransomware', 'critical', o, s.cc, { srcIp: docIp(), description: `Ransomware operator access to ${s.name}` }); });
      hosts.forEach((h, i) => ctx.at(1500 + i * 900, () => { S.addCompromisedHost(h, true); feed('high', 'Ransomware', `SMB lateral movement to ${h}`, `PsExec-like service creation from ${hosts[0]} to ${h}.`, { host: h, incidentId: inc.id, mitre: 'T1021.002 SMB/Windows Admin Shares' }); }));
      ctx.at(6000, () => feed('critical', 'Ransomware', `Mass file encryption behaviour — ${int(2000, 9000)} files renamed *.simcrypt`, 'Canary files modified; high-entropy writes on file server share \\\\FS01\\finance.', { incidentId: inc.id, mitre: 'T1486 Data Encrypted for Impact' }));
      for (let i = 0; i < 6; i++) ctx.at(6500 + i * 400, () => mapEvent('Ransomware', 'critical', o, s.cc, { srcIp: docIp() }));
      ctx.at(10000, () => { feed('info', 'Ransomware', 'Crisis cell activated · affected segment quarantined', 'Network segment isolated; backups verified immutable.', { status: 'CONTAINED', incidentId: inc.id }); S.upsertIncident({ id: inc.id, status: 'CONTAINED' }); });
      ctx.at(40000, () => resolve(inc.id));
    } },
    exfiltration: { label: 'Data exfiltration', icon: '⇪', run(ctx) {
      const s = site(), dst = origin(s.cc), ext = docIp(), h = host();
      const inc = incident(`Data exfiltration attempt from ${h}`, 'critical', 'exfiltration');
      const dnsDom = `${hex(6)}.cdn-sync.example`;
      ctx.at(0, () => { ioc('domain', dnsDom, null, 'Data Exfiltration', 70); feed('medium', 'Data Exfiltration', 'Unusual DNS Query Pattern', `High-entropy subdomains (avg 52 chars) queried from ${h} to *.cdn-sync.example.`, { host: h, incidentId: inc.id, mitre: 'T1048.003 Exfiltration Over Unencrypted Non-C2 Protocol' }); });
      for (let i = 0; i < 8; i++) ctx.at(800 + i * 450, () => mapEvent('Data Exfiltration', i > 5 ? 'critical' : 'high', s.cc, dst, { srcIp: intIp(), dstIp: ext, description: `Outbound transfer from ${s.name}` }));
      ctx.at(4500, () => { ioc('ip', ext, null, 'Data Exfiltration', 75); feed('critical', 'Data Exfiltration', `Potential Data Exfiltration — ${(Math.random() * 6 + 1).toFixed(1)} GB to ${ext}`, 'DLP: archive files with customer PII uploaded over HTTPS to non-sanctioned cloud storage.', { host: h, srcIp: intIp(), dstIp: ext, incidentId: inc.id, mitre: 'T1567.002 Exfiltration to Cloud Storage' }); });
      ctx.at(8000, () => { feed('info', 'Data Exfiltration', 'Egress blocked at proxy · user session revoked', 'Destination added to blocklist; DLP case opened.', { status: 'CONTAINED', incidentId: inc.id }); S.upsertIncident({ id: inc.id, status: 'CONTAINED' }); });
      ctx.at(30000, () => resolve(inc.id));
    } },
    c2: { label: 'C2 activity', icon: '⌬', run(ctx) {
      const s = site(), dst = origin(s.cc), c2 = docIp(), h = host();
      const inc = incident(`C2 beaconing from ${h}`, 'high', 'c2');
      ctx.at(0, () => { ioc('ip', c2, 'SimBeacon', 'C2 Communication', 88); feed('high', 'C2 Communication', `Periodic beaconing ${h} → ${c2} every 60s ±10% jitter`, 'NDR model detected regular TLS sessions with low data volume.', { host: h, srcIp: intIp(), dstIp: c2, incidentId: inc.id, mitre: 'T1071.001 Web Protocols' }); });
      for (let i = 0; i < 10; i++) ctx.at(600 + i * 700, () => mapEvent('C2 Communication', 'high', s.cc, dst, { srcIp: intIp(), dstIp: c2, description: `C2 beacon from ${s.name}` }));
      ctx.at(3500, () => { S.addCompromisedHost(h, true); feed('high', 'C2 Communication', 'JA3 fingerprint matches known C2 framework profile', `Client hello fingerprint ${hex(32)} on ${h}.`, { host: h, incidentId: inc.id, mitre: 'T1573.002 Asymmetric Cryptography' }); });
      ctx.at(9000, () => { feed('info', 'C2 Communication', `DNS sinkhole applied for ${c2}`, 'Beacon traffic now resolving to sinkhole.', { status: 'CONTAINED', incidentId: inc.id }); S.upsertIncident({ id: inc.id, status: 'CONTAINED' }); });
      ctx.at(30000, () => resolve(inc.id));
    } },
  };

  function resolve(incId) {
    const inc = S.incidents.get(incId); if (!inc || inc.status === 'RESOLVED') return;
    S.upsertIncident({ id: incId, status: 'RESOLVED', resolved: Date.now() });
    S.feed.filter((f) => f.incidentId === incId && f.status !== 'RESOLVED').forEach((f) => S.updateFeedStatus(f.id, 'RESOLVED'));
    feed('info', 'Malware', `Incident ${incId} resolved`, `${inc.title} — closed after containment & eradication.`, { status: 'RESOLVED' });
  }

  function launch(key) {
    const sc = SCENARIOS[key]; if (!sc) return false;
    if (!demo) setDemo(true);
    const runId = id('run'); const timers = [];
    running.set(runId, { name: sc.label, timers });
    sc.run({ at: (ms, fn) => { const t = setTimeout(() => { if (demo) fn(); }, ms); timers.push(t); } });
    const end = setTimeout(() => { running.delete(runId); renderRunning(); }, 42000); timers.push(end);
    SOC.ui.toast(`SIMULATION started: ${sc.label}`, 'sim');
    renderRunning();
    return true;
  }

  function stopAll() { for (const r of running.values()) r.timers.forEach(clearTimeout); running.clear(); renderRunning(); }

  /* --------------------------------------------------------------- ambient */
  const AMBIENT = [
    () => { const s = site(); const o = origin(s.cc); mapEvent('Brute Force', 'medium', o, s.cc, { srcIp: docIp() }); feed('high', 'Brute Force', `Multiple Failed Authentication Attempts on VPN gateway (${s.name})`, `${int(40, 400)} failed logins in 5 min from ${docIp()}.`, { mitre: 'T1110.003 Password Spraying' }); },
    () => { const s = site(); mapEvent('Exploit', 'high', origin(s.cc), s.cc, { srcIp: docIp() }); feed('high', 'Exploit', `Exploit attempt blocked by IPS on ${s.name} edge`, 'Signature match: path traversal against public web application.', { status: 'CONTAINED', mitre: 'T1190 Exploit Public-Facing Application' }); },
    () => { const s = site(); mapEvent('Botnet', 'low', origin(s.cc), s.cc, { srcIp: docIp() }); feed('low', 'Botnet', 'Botnet scanner probing TCP/23, TCP/2323', 'Mass-scan traffic dropped at perimeter firewall.', { status: 'CONTAINED' }); },
    () => { const s = site(); mapEvent('Phishing', 'medium', origin(s.cc), s.cc); feed('medium', 'Phishing', 'Phishing email quarantined by secure email gateway', 'Lookalike sender domain; link to credential-harvesting page.', { status: 'CONTAINED' }); },
    () => { feed('info', 'Malware', 'Endpoint Security Status Updated', `${int(1200, 4800)} endpoints reported healthy; signatures v${int(1000, 9999)}.`, { status: 'INFO' }); },
    () => { const s = site(); mapEvent('Malware', 'medium', origin(s.cc), s.cc); feed('medium', 'Malware', 'Malicious attachment blocked (sandbox verdict: malicious)', 'Macro-enabled document detonated in sandbox.', { status: 'CONTAINED' }); },
    () => { const s = site(); mapEvent('DDoS', 'low', origin(s.cc), s.cc); },
    () => { const s = site(); mapEvent('APT Activity', 'high', origin(s.cc), s.cc); feed('high', 'APT Activity', 'Hunting hypothesis hit: rare parent/child process chain', 'Behavioural analytics; requires analyst review.', { mitre: 'T1055 Process Injection' }); },
    () => { feed('medium', 'Data Exfiltration', 'Unusual DNS Query Pattern', `Long TXT queries from ${host()}.`, {}); },
  ];
  function ambientTick() {
    if (!demo || SOC.anim.paused) return;
    rnd(AMBIENT)();
  }
  function restartAmbient() {
    SOC.timers.clear(ambientTimer);
    if (!demo) return;
    const perMin = Math.max(1, cfg.ambientPerMinute * intensity);
    ambientTimer = SOC.timers.interval(ambientTick, 60000 / perMin);
  }

  /* --------------------------------------------------------------- mode */
  function setDemo(on) {
    demo = !!on;
    document.body.classList.toggle('demo-on', demo);
    document.getElementById('demo-badge').hidden = !demo;
    const t = document.getElementById('btn-demo'); t.classList.toggle('on', demo); t.setAttribute('aria-pressed', demo); t.querySelector('span').textContent = demo ? 'DEMO ON' : 'DEMO OFF';
    if (!demo) { stopAll(); S.purgeSimulated(); SOC.ui && SOC.ui.toast('DEMO mode off — all simulated data removed', 'info'); }
    else { SOC.ui && SOC.ui.toast('DEMO mode on — simulated events are labelled SIMULATED', 'sim'); for (let i = 0; i < 6; i++) setTimeout(ambientTick, i * 250); }
    restartAmbient();
    SOC.util.safeStorage.set('soc.demo', demo);
    SOC.bus.emit('demo', demo);
  }

  function renderRunning() {
    const el = document.getElementById('sim-running'); if (!el) return;
    el.textContent = running.size ? `${running.size} scenario(s) running: ${[...running.values()].map((r) => r.name).join(', ')}` : 'No scenario running';
    document.getElementById('btn-sim-stop').disabled = !running.size;
  }

  function showIncidents() {
    const list = [...S.incidents.values()].filter(S.inScope).sort((a, b) => b.opened - a.opened);
    SOC.ui.detail({
      title: 'Incidents', severity: list.some((i) => i.status !== 'RESOLVED') ? 'high' : 'info', simulated: list.length > 0 && list.every((i) => i.simulated),
      fields: [['Open', list.filter((i) => i.status !== 'RESOLVED').length], ['Resolved', list.filter((i) => i.status === 'RESOLVED').length], ['Hosts possibly compromised', [...S.compromisedHosts.keys()].join(', ') || '—'],
        ['Real incident source', 'None connected (requires SIEM / case-management connector)']],
      description: list.length ? 'Simulated incidents generated by DEMO scenarios. Click to resolve.' : 'No incident. Launch a DEMO scenario to generate simulated incidents.',
      list: list.map((i) => ({ label: `[${i.simulated ? 'SIM' : 'REAL'}] ${i.id} · ${i.status} · ${i.severity.toUpperCase()} · ${i.title} · opened ${fmtTime(i.opened).slice(11, 19)}`, fn: () => { if (i.status !== 'RESOLVED') { resolve(i.id); SOC.ui.toast(`${i.id} resolved`, 'ok'); showIncidents(); } } })),
    });
  }

  SOC.sim = {
    init() {
      const box = document.getElementById('sim-buttons');
      box.innerHTML = Object.entries(SCENARIOS).map(([k, s]) => `<button class="btn sim-btn" data-scenario="${k}"><span aria-hidden="true">${s.icon}</span> ${esc(s.label)}</button>`).join('');
      box.addEventListener('click', (e) => { const b = e.target.closest('[data-scenario]'); if (b) launch(b.dataset.scenario); });
      document.getElementById('btn-sim-stop').addEventListener('click', () => { stopAll(); SOC.ui.toast('All scenarios stopped', 'info'); });
      document.getElementById('btn-demo').addEventListener('click', () => setDemo(!demo));
      document.getElementById('sim-intensity').addEventListener('change', (e) => { intensity = Number(e.target.value); restartAmbient(); SOC.ui.toast(`Ambient simulation: ${e.target.selectedOptions[0].textContent}`, 'info'); });
      renderRunning();
      setDemo(SOC.util.safeStorage.get('soc.demo', cfg.enabledAtStartup));
    },
    setDemo, launch, stopAll, resolveIncident: resolve, showIncidents,
    isDemo: () => demo,
    scenarios: () => Object.keys(SCENARIOS),
    running: () => [...running.values()].map((r) => r.name),
  };
})();
