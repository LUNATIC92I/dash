/**
 * Threat Intelligence: synchronisation with the proxy connectors, ingestion into the store,
 * the Attack Intelligence panel (IOCs, malware, APT, KEV, IOC search) and the Sources panel.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const S = SOC.store;
  const { esc, toMs, fmtNum, ago, fmtTime } = SOC.util;

  const knownVersions = new Map();
  const vulnsBySource = new Map();
  const advBySource = new Map();
  let lastSyncAt = null, syncing = false;

  /* =============================================================== sync */
  async function sync() {
    if (syncing) return; syncing = true;
    SOC.bus.emit('intel:syncing', true);
    try {
      let res;
      try { res = await SOC.api.get('/api/sources', { cacheKey: 'sources' }); }
      catch (e) { SOC.bus.emit('intel:sources', { offline: true, error: e.message }); return; }
      S.links = res.links || [];
      for (const s of res.sources) S.sources.set(s.id, { ...s, fromCache: !!res.fromCache });
      const changed = res.sources.filter((s) => s.version > 0 && s.version !== knownVersions.get(s.id));
      await Promise.allSettled(changed.map(async (s) => {
        try {
          const d = await SOC.api.get(`/api/source/${s.id}`, { cacheKey: 'src.' + s.id, timeout: 30000 });
          ingest(s.id, d.data, !knownVersions.has(s.id));
          knownVersions.set(s.id, s.version);
        } catch (e) { SOC.ui && SOC.ui.toast(`Source ${s.name}: ${e.message}`, 'warn'); }
      }));
      lastSyncAt = Date.now();
      SOC.bus.emit('intel:sources', { offline: !!res.fromCache, fromCache: !!res.fromCache });
    } finally { syncing = false; SOC.bus.emit('intel:syncing', false); }
  }

  /** Called when the WS pushes a source status. */
  function onSourcePush(msg) {
    const s = msg.source; S.sources.set(s.id, s);
    if (s.version > 0 && s.version !== knownVersions.get(s.id)) sync();
    else SOC.bus.emit('intel:sources', {});
  }

  const sevFromIoc = (i) => (i.category === 'Ransomware' || i.category === 'APT Activity') ? 'critical'
    : (i.category === 'C2 Communication' || i.confidence >= 90) ? 'high' : (i.confidence >= 50 ? 'medium' : 'low');

  function ingest(sourceId, data, first) {
    if (!data) return;
    const name = (S.sources.get(sourceId) || {}).name || sourceId;
    // IOCs
    if (data.iocs.length) {
      S.addIocs(data.iocs);
      const dayAgo = Date.now() - 86400e3;
      const recent = data.iocs.filter((i) => i.firstSeen && toMs(i.firstSeen) > dayAgo).sort((a, b) => toMs(b.firstSeen) - toMs(a.firstSeen)).slice(0, first ? 60 : 40);
      S.addFeed(recent.map((i) => ({
        id: 'feed-' + i.id, ts: i.firstSeen, severity: sevFromIoc(i), category: i.category,
        title: `${i.category} IOC · ${i.malware || i.threatType || 'unclassified'} · ${i.type.toUpperCase()} ${trunc(i.value, 48)}`,
        description: `${i.source} reported ${i.type} indicator ${i.value} (${i.threatType || 'n/a'}), confidence ${i.confidence ?? 'n/a'}%.`,
        source: i.source, reference: i.reference, iocKey: `${i.type}|${String(i.value).toLowerCase()}`, srcIp: i.type === 'ip' ? i.value : null,
      })));
    }
    // KEV
    if (data.vulns.length) {
      vulnsBySource.set(sourceId, data.vulns);
      S.setVulns([].concat(...vulnsBySource.values()));
      const cutoff = Date.now() - 14 * 86400e3;
      S.addFeed(data.vulns.filter((v) => toMs(v.dateAdded) > cutoff).slice(0, 25).map((v) => ({
        id: 'feed-kev-' + v.cve, ts: v.dateAdded + 'T12:00:00Z', severity: v.ransomware ? 'critical' : 'high', category: 'Exploit',
        title: `Known Exploited Vulnerability added · ${v.cve} · ${v.vendor} ${v.product}`,
        description: `${v.name}. ${v.description} Required action: ${v.action} Due: ${v.dueDate}.${v.ransomware ? ' Known use in ransomware campaigns.' : ''}`,
        source: 'CISA KEV', reference: v.reference,
      })));
    }
    if (data.adversaries.length) { advBySource.set(sourceId, data.adversaries); S.setAdversaries([].concat(...advBySource.values())); }
    // geo events (snapshot per source)
    if (data.events.length || S.sourceEventIds.has(sourceId)) {
      S.addMapEvents(data.events, { sourceId, replace: true });
      const groups = new Map();
      for (const e of data.events) { const k = e.sourceUrl || e.id; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(e); }
      if (sourceId === 'cloudflare-radar' && data.events.length) {
        S.addFeed([{ id: `feed-cf-${data.events[0].ts}`, ts: data.events[0].ts, severity: 'info', category: 'DDoS', source: 'Cloudflare Radar', reference: 'https://radar.cloudflare.com/security',
          title: `Cloudflare Radar · ${data.events.length} attack corridors (24h aggregate) refreshed`,
          description: 'Aggregate share of attack traffic observed by Cloudflare between origin and target locations. Not individual incidents.' }]);
      } else if (sourceId === 'otx') {
        S.addFeed([...groups.values()].slice(0, 30).map((g) => ({ id: 'feed-' + g[0].sourceUrl, ts: g[0].ts, severity: g[0].severity, category: g[0].category, source: 'AlienVault OTX', reference: g[0].sourceUrl,
          title: `OTX pulse · ${g[0].category} · targets ${g.map((e) => e.dstCountryName).slice(0, 4).join(', ')}`, description: g[0].description })));
      } else if (sourceId === 'abuseipdb' && data.events.length) {
        S.addFeed([{ id: 'feed-ab-' + (data.meta && data.meta.generatedAt), ts: (data.meta && data.meta.generatedAt) || Date.now(), severity: 'info', category: 'Reported Abuse', source: 'AbuseIPDB', reference: 'https://www.abuseipdb.com/',
          title: `AbuseIPDB blacklist refreshed · ${data.iocs.length} IPs ≥ 90% confidence`, description: 'Crowdsourced abuse reports. Map points show the registered country of each listed IP.' }]);
      }
    }
    SOC.bus.emit('intel:ingested', { sourceId, name, counts: { iocs: data.iocs.length, events: data.events.length, vulns: data.vulns.length } });
  }

  const trunc = (s, n) => { s = String(s); return s.length > n ? s.slice(0, n - 1) + '…' : s; };

  async function refreshSource(id) {
    const s = S.sources.get(id);
    try {
      const r = await SOC.api.post(`/api/source/${id}/refresh`);
      S.sources.set(id, r.source);
      SOC.ui.toast(`${r.source.name}: ${r.source.status === 'ok' ? 'synchronised' : 'error — ' + r.source.error}`, r.source.status === 'ok' ? 'ok' : 'error');
      await sync();
    } catch (e) {
      SOC.ui.toast(`${s ? s.name : id}: ${e.message}`, 'warn');
    }
    renderSources();
  }

  /* =============================================================== intel panel */
  let tab = 'latest', iocType = 'all', filterText = '';
  const root = () => document.getElementById('intel-body');

  function iocRow(i) {
    return `<li class="intel-row ${i.simulated ? 'is-sim' : ''}" data-ioc="${esc(i.type + '|' + String(i.value).toLowerCase())}" tabindex="0">
      <span class="tag t-${esc(i.type)}">${esc(i.type.toUpperCase())}</span>
      <span class="intel-val mono" title="${esc(i.value)}">${esc(trunc(i.value, 60))}</span>
      <span class="intel-meta">${esc(i.malware || i.threatType || '—')}</span>
      <span class="intel-src">${i.simulated ? '<b class="sim-badge">SIM</b>' : esc(i.sources.join(', '))}</span>
      <span class="conf" title="Confidence">${i.confidence ?? '–'}%</span>
    </li>`;
  }

  function renderIntel() {
    const el = root(); if (!el) return;
    const q = filterText.toLowerCase();
    const iocs = S.visibleIocs().filter((i) => !q || String(i.value).toLowerCase().includes(q) || String(i.malware || '').toLowerCase().includes(q));
    let html = '';
    if (tab === 'latest') {
      const list = iocs.slice().sort((a, b) => (b.firstSeenMs || 0) - (a.firstSeenMs || 0)).slice(0, 120);
      html = list.length ? `<ul class="intel-list">${list.map(iocRow).join('')}</ul>` : empty('No indicators yet.', 'Configure abuse.ch / OTX / AbuseIPDB keys on the proxy, or enable DEMO mode (simulated data).');
    } else if (tab === 'iocs') {
      const types = { ip: ['ip'], domain: ['domain'], url: ['url'], hash: ['sha256', 'md5', 'sha1'] };
      const list = iocs.filter((i) => iocType === 'all' || (types[iocType] || []).includes(i.type)).slice(-200).reverse();
      const counts = { all: iocs.length, ip: 0, domain: 0, url: 0, hash: 0 };
      iocs.forEach((i) => { for (const [k, v] of Object.entries(types)) if (v.includes(i.type)) counts[k]++; });
      html = `<div class="subtabs" role="tablist">${['all', 'ip', 'domain', 'url', 'hash'].map((t) => `<button class="chip ${iocType === t ? 'on' : ''}" data-ioctype="${t}">${t.toUpperCase()} <small>${fmtNum(counts[t])}</small></button>`).join('')}</div>` +
        (list.length ? `<ul class="intel-list">${list.map(iocRow).join('')}</ul>` : empty('No indicator of this type.'));
    } else if (tab === 'malware') {
      const fam = new Map();
      iocs.forEach((i) => { if (!i.malware) return; const f = fam.get(i.malware) || { name: i.malware, n: 0, cats: new Set(), sources: new Set(), sim: 0 }; f.n++; f.cats.add(i.category); i.sources.forEach((s) => f.sources.add(s)); if (i.simulated) f.sim++; fam.set(i.malware, f); });
      const list = [...fam.values()].sort((a, b) => b.n - a.n).slice(0, 60);
      const max = list[0] ? list[0].n : 1;
      html = list.length ? `<ul class="intel-list fam">${list.map((f) => `<li class="intel-row ${f.sim === f.n ? 'is-sim' : ''}" data-filter="${esc(f.name)}" tabindex="0"><span class="intel-val">${esc(f.name)}</span><span class="bar"><i style="width:${(f.n / max) * 100}%"></i></span><span class="intel-meta">${esc([...f.cats].join(', '))}</span><span class="intel-src">${f.sim === f.n ? '<b class="sim-badge">SIM</b>' : esc([...f.sources].join(', '))}</span><span class="conf">${f.n}</span></li>`).join('')}</ul>`
        : empty('No malware family reported by the connected sources.');
    } else if (tab === 'apt') {
      const list = S.scope === 'sim' ? [] : S.adversaries;
      html = list.length ? `<ul class="intel-list">${list.map((a) => `<li class="intel-row" tabindex="0" data-apt="${esc(a.name)}"><span class="tag t-apt">APT</span><span class="intel-val">${esc(a.name)}</span><span class="intel-meta">${esc((a.industries || []).slice(0, 3).join(', ') || '—')}</span><span class="intel-src">${esc(a.source)}</span><span class="conf">${a.pulses}</span></li>`).join('')}</ul>
        <p class="note">Adversary names come from OTX pulse authors. The dashboard does not perform attribution.</p>`
        : empty('No documented adversary in the current data.', 'APT groups are listed only when a connected source documents them (e.g. OTX pulse "adversary" field). Configure OTX_API_KEY on the proxy.');
    } else if (tab === 'vulns') {
      const list = S.scope === 'sim' ? [] : S.vulns.filter((v) => !q || v.cve.toLowerCase().includes(q) || (v.vendor + ' ' + v.product + ' ' + v.name).toLowerCase().includes(q)).slice(0, 150);
      html = list.length ? `<div class="kev-head">CISA KEV · ${fmtNum(S.vulns.length)} entries · ${fmtNum(S.vulns.filter((v) => v.ransomware).length)} with known ransomware use</div><ul class="intel-list">${list.map((v) => `<li class="intel-row" tabindex="0" data-cve="${esc(v.cve)}"><span class="tag ${v.ransomware ? 't-ransom' : 't-cve'}">${v.ransomware ? 'RANSOM' : 'KEV'}</span><span class="intel-val mono">${esc(v.cve)}</span><span class="intel-meta">${esc(v.vendor + ' · ' + v.product)}</span><span class="intel-src">${esc(v.dateAdded)}</span><span class="conf">due ${esc(v.dueDate)}</span></li>`).join('')}</ul>`
        : empty(S.scope === 'sim' ? 'KEV data is real; switch scope to ALL or REAL.' : 'CISA KEV not synchronised yet.', 'The proxy downloads the public KEV JSON feed (no key needed).');
    }
    el.innerHTML = html;
    document.querySelectorAll('#intel-tabs [data-tab]').forEach((b) => { b.classList.toggle('on', b.dataset.tab === tab); b.setAttribute('aria-selected', b.dataset.tab === tab); });
    const c = document.getElementById('intel-count'); if (c) c.textContent = `${fmtNum(iocs.length)} IOC · ${fmtNum(S.vulns.length)} KEV`;
  }
  const empty = (t, sub) => `<div class="empty"><div class="empty-ico">◌</div><p>${esc(t)}</p>${sub ? `<small>${esc(sub)}</small>` : ''}</div>`;

  function openIoc(key) {
    const i = S.iocs.get(key); if (!i) return;
    SOC.ui.detail({
      title: `${i.type.toUpperCase()} indicator`, simulated: i.simulated, severity: sevFromIoc(i),
      fields: [['Value', i.value, { mono: true, copy: true }], ['Type', i.type], ['Category', i.category], ['Malware family', i.malware || 'Not provided by source'],
        ['Threat type', i.threatType || 'N/A'], ['Confidence', (i.confidence ?? 'N/A') + '%'], ['First seen', i.firstSeenMs ? fmtTime(i.firstSeenMs) : 'N/A'],
        ['Country', i.country ? SOC.geo.label(i.country) : 'Not provided by source'], ['Reported by', i.simulated ? 'SIMULATION ENGINE' : i.sources.join(', ')], ['Tags', (i.tags || []).join(', ') || '—']],
      links: i.reference && !i.simulated ? [{ label: 'Open source record', url: i.reference }] : [],
      actions: [{ label: 'Search this IOC', fn: () => { setTab('search'); runSearch(i.value); } }],
    });
  }

  function openCve(cve) {
    const v = S.vulns.find((x) => x.cve === cve); if (!v) return;
    SOC.ui.detail({
      title: v.cve, severity: v.ransomware ? 'critical' : 'high', simulated: false,
      fields: [['Vulnerability', v.name], ['Vendor / product', `${v.vendor} · ${v.product}`], ['Added to KEV', v.dateAdded], ['Remediation due (US FCEB)', v.dueDate],
        ['Known ransomware use', v.ransomware ? 'Known' : 'Unknown'], ['CWE', v.cwes.join(', ') || '—'], ['Required action', v.action], ['Source', 'CISA KEV catalog']],
      description: v.description, links: [{ label: 'NVD record', url: v.reference }, { label: 'CISA KEV', url: 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog' }],
    });
  }

  function setTab(t) { tab = t; document.getElementById('intel-search-wrap').hidden = t !== 'search'; document.getElementById('intel-body').hidden = t === 'search'; renderIntel(); document.querySelectorAll('#intel-tabs [data-tab]').forEach((b) => b.classList.toggle('on', b.dataset.tab === t)); }

  /* =============================================================== IOC search */
  async function runSearch(q) {
    const input = document.getElementById('ioc-input'); const out = document.getElementById('ioc-results');
    q = (q ?? input.value).trim(); input.value = q;
    if (!q) { out.innerHTML = empty('Enter an IP, domain, URL, hash (MD5/SHA1/SHA256) or CVE-ID.'); return null; }
    out.innerHTML = '<div class="loading"><span class="spinner"></span> Querying sources…</div>';
    let res;
    if (SOC.api.hasProxy() && SOC.api.status.online !== false) {
      try { res = await SOC.api.get('/api/ioc?q=' + encodeURIComponent(q), { timeout: 25000, retries: 0 }); }
      catch (e) { res = localSearch(q); res.notice = `Proxy search failed (${e.message}) — local cache results only.`; }
    } else { res = localSearch(q); res.notice = 'Proxy offline — searching local cache only.'; }
    // simulated IOCs held only in the browser
    const sim = [...S.iocs.values()].filter((i) => i.simulated && String(i.value).toLowerCase() === q.toLowerCase());
    res.results = (res.results || []).concat(sim.map((i) => ({ ...i, source: 'SIMULATION', via: 'demo' })));
    renderSearch(res);
    return res;
  }

  function localSearch(q) {
    const n = q.toLowerCase();
    const results = [...S.iocs.values()].filter((i) => !i.simulated && (String(i.value).toLowerCase() === n || (i.host || '').toLowerCase() === n)).map((i) => ({ ...i, source: i.sources.join(', '), via: 'local' }));
    S.vulns.filter((v) => v.cve.toLowerCase() === n).forEach((v) => results.push({ type: 'cve', value: v.cve, threatType: v.name, category: 'Exploit', confidence: 100, firstSeen: v.dateAdded, source: 'CISA KEV', reference: v.reference, via: 'local' }));
    return { query: q, type: null, results, lookups: [] };
  }

  function renderSearch(res) {
    const out = document.getElementById('ioc-results');
    if (res.error) { out.innerHTML = `<div class="empty warn"><p>${esc(res.error)}</p></div>`; return; }
    const lk = (res.lookups || []).map((l) => `<span class="lk lk-${esc(l.status)}" title="${esc(l.error || '')}">${esc(l.source)}: ${esc(l.status)}${l.count !== undefined ? ' (' + l.count + ')' : ''}</span>`).join('');
    const rows = res.results.map((r) => `<li class="res ${r.via === 'demo' ? 'is-sim' : ''}">
        <div class="res-head"><span class="tag t-${esc(r.type)}">${esc((r.type || '').toUpperCase())}</span><b class="mono">${esc(trunc(r.value, 80))}</b>${r.via === 'demo' ? '<b class="sim-badge">SIMULATED</b>' : ''}</div>
        <div class="res-grid"><span>Source</span><b>${esc(r.source)}</b><span>Date</span><b>${esc(r.firstSeen ? fmtTime(toMs(r.firstSeen)) : 'N/A')}</b>
        <span>Confidence</span><b>${esc(r.confidence ?? 'N/A')}${r.confidence !== undefined && r.confidence !== null ? '%' : ''}</b><span>Classification</span><b>${esc(r.malware || r.threatType || r.category || 'N/A')}</b></div>
        ${r.reference && r.via !== 'demo' ? `<a href="${esc(r.reference)}" target="_blank" rel="noopener noreferrer">View at source ↗</a>` : ''}</li>`).join('');
    out.innerHTML = `${res.notice ? `<p class="note warn">${esc(res.notice)}</p>` : ''}<div class="lookups">${res.type ? `<span class="lk">type: ${esc(res.type)}</span>` : ''}${lk}</div>` +
      (rows ? `<ul class="res-list">${rows}</ul>` : empty('No match in connected sources.', 'Absence of results does not mean the indicator is benign.'));
  }

  /* =============================================================== sources panel */
  function renderSources() {
    const el = document.getElementById('sources-list'); if (!el) return;
    const api = [...S.sources.values()];
    const offline = SOC.api.status.online === false;
    const rows = api.map((s) => {
      const st = !s.configured && !s.counts ? 'disabled' : s.status === 'ok' ? (s.stale ? 'stale' : 'ok') : s.status;
      return `<li class="src src-${esc(st)}">
        <span class="dot" aria-hidden="true"></span>
        <div class="src-main"><b>${esc(s.name)}</b>
          <small>${s.lastSync ? 'Last sync ' + esc(ago(toMs(s.lastSync))) + ' · ' + esc(fmtTime(toMs(s.lastSync))) : 'Never synchronised'}</small>
          ${s.error ? `<small class="src-err">${esc(s.error)}</small>` : ''}
          ${s.counts ? `<small class="src-counts">${fmtNum(s.counts.iocs)} IOC · ${fmtNum(s.counts.events)} geo · ${fmtNum(s.counts.vulns)} vuln</small>` : ''}
        </div>
        <div class="src-act">
          <button class="btn xs" data-refresh="${esc(s.id)}" ${!s.configured || offline ? 'disabled' : ''} title="${s.configured ? 'Ask the proxy to re-sync now (cooldown applies)' : 'Configure ' + esc(s.envKey) + ' on the proxy'}">SYNC</button>
          <a class="btn xs ghost" href="${esc(s.homepage)}" target="_blank" rel="noopener noreferrer" title="Provider website">↗</a>
        </div></li>`;
    }).join('');
    const links = (S.links.length ? S.links : FALLBACK_LINKS).map((l) => `<li class="src src-link"><span class="dot"></span><div class="src-main"><b>${esc(l.name)}</b><small>${esc(l.note)}</small></div>
      <div class="src-act"><a class="btn xs" href="${esc(l.homepage)}" target="_blank" rel="noopener noreferrer">OPEN ↗</a></div></li>`).join('');
    el.innerHTML = (api.length ? rows : `<li class="src src-error"><span class="dot"></span><div class="src-main"><b>Proxy unreachable</b><small>${esc(SOC.api.status.lastError || 'Start the proxy with "npm start" — see README.')}</small></div></li>`) +
      `<li class="src-sep">External threat maps (no public data API — link only)</li>` + links;
    updateHeaderIndicator();
  }
  const FALLBACK_LINKS = [
    { name: 'Fortinet FortiGuard Threat Map', homepage: 'https://threatmap.fortiguard.com/', note: 'External link only.' },
    { name: 'Check Point Live Cyber Threat Map', homepage: 'https://threatmap.checkpoint.com/', note: 'External link only.' },
    { name: 'Kaspersky Cyberthreat Real-Time Map', homepage: 'https://cybermap.kaspersky.com/', note: 'External link only.' },
  ];

  function updateHeaderIndicator() {
    const el = document.getElementById('ti-indicator'); if (!el) return;
    const all = [...S.sources.values()];
    const ok = all.filter((s) => s.status === 'ok' && !s.stale).length;
    const cfgd = all.filter((s) => s.configured).length;
    const off = SOC.api.status.online === false;
    el.dataset.state = off ? 'offline' : ok === 0 ? 'degraded' : ok < cfgd ? 'partial' : 'ok';
    el.querySelector('.ti-text').textContent = off ? 'TI PROXY OFFLINE' : `TI SOURCES ${ok}/${all.length}`;
    el.title = off ? (SOC.api.status.lastError || 'Proxy unreachable') : `${ok} source(s) online, ${cfgd} configured, ${all.length} API connectors. Last check ${lastSyncAt ? ago(lastSyncAt) : 'never'}.`;
    const ls = document.getElementById('last-sync'); if (ls) ls.textContent = lastSyncAt ? new Date(lastSyncAt).toLocaleTimeString('en-GB') : '—';
  }

  /* =============================================================== init */
  let renderPending = false;
  const scheduleRender = () => { if (renderPending) return; renderPending = true; requestAnimationFrame(() => { renderPending = false; if (tab !== 'search') renderIntel(); }); };

  SOC.intel = {
    init() {
      document.getElementById('intel-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) setTab(b.dataset.tab); });
      root().addEventListener('click', (e) => {
        const t = e.target.closest('[data-ioctype]'); if (t) { iocType = t.dataset.ioctype; renderIntel(); return; }
        const r = e.target.closest('[data-ioc]'); if (r) return openIoc(r.dataset.ioc);
        const c = e.target.closest('[data-cve]'); if (c) return openCve(c.dataset.cve);
        const f = e.target.closest('[data-filter]'); if (f) { document.getElementById('intel-filter').value = f.dataset.filter; filterText = f.dataset.filter; setTab('latest'); return; }
        const a = e.target.closest('[data-apt]'); if (a) { const adv = S.adversaries.find((x) => x.name === a.dataset.apt); if (adv) SOC.ui.detail({ title: adv.name, severity: 'critical', fields: [['Documented by', adv.source], ['Pulses (7d)', adv.pulses], ['Industries', adv.industries.join(', ') || '—'], ['Targeted countries (per pulse)', adv.countries.join(', ') || '—'], ['Last update', adv.lastSeen]], description: 'Adversary label as provided by the OTX pulse author. No attribution is made by this dashboard.', links: [{ label: 'Open pulse', url: adv.reference }] }); }
      });
      root().addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('[tabindex]')) e.target.click(); });
      document.getElementById('intel-filter').addEventListener('input', (e) => { filterText = e.target.value; scheduleRender(); });
      document.getElementById('ioc-form').addEventListener('submit', (e) => { e.preventDefault(); runSearch(); });
      document.getElementById('sources-list').addEventListener('click', (e) => { const b = e.target.closest('[data-refresh]'); if (b) { b.disabled = true; b.textContent = '…'; refreshSource(b.dataset.refresh); } });
      document.getElementById('btn-sync-all').addEventListener('click', async () => { await sync(); SOC.ui.toast('Threat Intelligence status refreshed from proxy', 'ok'); });
      ['iocs:changed', 'vulns:changed', 'adversaries:changed', 'scope', 'purge'].forEach((ev) => SOC.bus.on(ev, scheduleRender));
      SOC.bus.on('intel:sources', renderSources);
      SOC.bus.on('api:status', () => { renderSources(); });
      SOC.bus.on('ws:source', onSourcePush);
      SOC.bus.on('ws:hello', () => sync());
      SOC.timers.interval(updateHeaderIndicator, 15000);
      setTab('latest'); renderSources();
    },
    sync, refreshSource, runSearch, openIoc, openCve, ingest,
    lastSyncAt: () => lastSyncAt,
  };
})();
