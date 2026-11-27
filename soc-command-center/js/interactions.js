/**
 * UI interactions: toasts, detail drawer, panels (collapse), fullscreen, compact mode,
 * animation pause, reduced motion, refresh-rate control, data scope, keyboard shortcuts.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const cfg = window.SOC_CONFIG;
  const { esc, safeStorage, SEV_COLORS } = SOC.util;

  /* ---------- animation state (read by map / charts / metrics) */
  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  SOC.anim = { paused: false, reducedMotion: mq.matches };
  const onMq = () => { SOC.anim.reducedMotion = mq.matches; document.body.classList.toggle('reduced-motion', mq.matches); SOC.bus.emit('anim', SOC.anim); };
  mq.addEventListener ? mq.addEventListener('change', onMq) : mq.addListener(onMq);

  /* ---------- toasts */
  function toast(msg, level = 'info', ms = 4500) {
    const box = document.getElementById('toasts'); if (!box) return;
    const el = document.createElement('div');
    el.className = `toast toast-${level}`; el.setAttribute('role', level === 'error' ? 'alert' : 'status');
    el.innerHTML = `<span class="toast-ico" aria-hidden="true">${{ ok: '✔', info: 'ℹ', warn: '⚠', error: '✖', sim: '◎' }[level] || 'ℹ'}</span><span>${esc(msg)}</span><button class="toast-x" aria-label="Dismiss">×</button>`;
    el.querySelector('.toast-x').onclick = () => el.remove();
    box.appendChild(el);
    while (box.children.length > 5) box.firstElementChild.remove();
    setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 400); }, ms);
  }

  /* ---------- detail drawer */
  let lastFocus = null;
  function detail({ title, severity = 'info', simulated = false, fields = [], description, links = [], actions = [], list = [] }) {
    const d = document.getElementById('detail');
    lastFocus = document.activeElement;
    d.querySelector('.detail-title').textContent = title;
    const pill = d.querySelector('.detail-sev'); pill.textContent = String(severity).toUpperCase(); pill.style.setProperty('--c', SEV_COLORS[severity] || '#4fc3f7');
    d.querySelector('.detail-sim').hidden = !simulated;
    d.querySelector('.detail-body').innerHTML =
      `<dl class="kv">${fields.map(([k, v, o = {}]) => `<dt>${esc(k)}</dt><dd class="${o.mono ? 'mono' : ''}">${esc(v)}${o.copy ? ` <button class="copy" data-copy="${esc(v)}" title="Copy" aria-label="Copy ${esc(k)}">⧉</button>` : ''}</dd>`).join('')}</dl>` +
      (description ? `<h4>Technical description</h4><p class="desc">${esc(description)}</p>` : '') +
      (list.length ? `<h4>Related</h4><ul class="detail-list">${list.map((l, i) => `<li><button data-li="${i}">${esc(l.label)}</button></li>`).join('')}</ul>` : '') +
      (links.length || actions.length ? `<div class="detail-actions">${actions.map((a, i) => `<button class="btn" data-act="${i}">${esc(a.label)}</button>`).join('')}${links.map((l) => `<a class="btn ghost" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)} ↗</a>`).join('')}</div>` : '');
    const body = d.querySelector('.detail-body');
    body.onclick = (e) => {
      const a = e.target.closest('[data-act]'); if (a) { actions[+a.dataset.act].fn(); return; }
      const l = e.target.closest('[data-li]'); if (l) { list[+l.dataset.li].fn(); return; }
      const c = e.target.closest('[data-copy]'); if (c) { navigator.clipboard?.writeText(c.dataset.copy).then(() => toast('Copied to clipboard', 'ok', 1500), () => toast('Clipboard unavailable', 'warn')); }
    };
    d.classList.add('open'); d.setAttribute('aria-hidden', 'false');
    d.querySelector('.detail-close').focus({ preventScroll: true });
  }
  function closeDetail() {
    const d = document.getElementById('detail');
    if (!d.classList.contains('open')) return false;
    d.classList.remove('open'); d.setAttribute('aria-hidden', 'true');
    if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
    return true;
  }

  /* ---------- toggles */
  const prefs = safeStorage.get('soc.prefs', {});
  const savePrefs = () => safeStorage.set('soc.prefs', prefs);

  function setBodyFlag(cls, on, btnId) {
    document.body.classList.toggle(cls, on);
    const b = btnId && document.getElementById(btnId); if (b) { b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); }
    prefs[cls] = on; savePrefs();
    setTimeout(() => { SOC.map && SOC.map.invalidate(); SOC.charts && SOC.charts.resize && SOC.charts.resize(); }, 380);
  }

  function setPaused(p) {
    SOC.anim.paused = p;
    document.body.classList.toggle('anim-paused', p);
    const b = document.getElementById('btn-anim'); b.classList.toggle('on', p); b.setAttribute('aria-pressed', p); b.querySelector('span').textContent = p ? 'ANIM PAUSED' : 'ANIM ON';
    SOC.bus.emit('anim', SOC.anim);
  }

  async function toggleFullscreen() {
    try {
      if (!document.fullscreenElement) await document.documentElement.requestFullscreen({ navigationUI: 'hide' });
      else await document.exitFullscreen();
    } catch (e) { toast('Fullscreen not allowed by the browser: ' + e.message, 'warn'); }
  }

  /* ---------- refresh rate */
  let refreshSec = prefs.refreshSec || cfg.defaultRefreshSec, pollTimer = null;
  function setRefresh(sec) {
    refreshSec = sec; prefs.refreshSec = sec; savePrefs();
    SOC.timers.clear(pollTimer);
    pollTimer = SOC.timers.interval(() => { if (!document.hidden) SOC.intel.sync(); }, sec * 1000);
    document.getElementById('refresh-rate').value = String(sec);
  }

  function setScope(s) {
    SOC.store.setScope(s);
    document.querySelectorAll('#scope [data-scope]').forEach((b) => { b.classList.toggle('on', b.dataset.scope === s); b.setAttribute('aria-pressed', b.dataset.scope === s); });
    prefs.scope = s; savePrefs();
  }

  function shortcutsHelp() {
    detail({ title: 'Keyboard shortcuts', severity: 'info', fields: [['F', 'Fullscreen'], ['C', 'Compact mode'], ['P', 'Pause / resume animations'], ['D', 'Toggle DEMO mode'], ['/', 'Search event stream'], ['`', 'Focus terminal'], ['1 / 2 / 3', 'Scope ALL / REAL / SIM'], ['[ / ]', 'Collapse left / right panel'], ['Esc', 'Close panel'], ['?', 'This help']] });
  }

  SOC.ui = {
    toast, detail, closeDetail, setScope, setPaused,
    refreshSec: () => refreshSec,
    init() {
      onMq();
      document.querySelector('#detail .detail-close').addEventListener('click', closeDetail);
      document.getElementById('btn-fullscreen').addEventListener('click', toggleFullscreen);
      document.addEventListener('fullscreenchange', () => { const on = !!document.fullscreenElement; const b = document.getElementById('btn-fullscreen'); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); setTimeout(() => SOC.map.invalidate(), 300); });
      document.getElementById('btn-compact').addEventListener('click', () => setBodyFlag('compact', !document.body.classList.contains('compact'), 'btn-compact'));
      document.getElementById('btn-anim').addEventListener('click', () => setPaused(!SOC.anim.paused));
      document.getElementById('btn-help').addEventListener('click', shortcutsHelp);
      document.querySelectorAll('[data-collapse]').forEach((b) => b.addEventListener('click', () => {
        const cls = 'collapse-' + b.dataset.collapse; setBodyFlag(cls, !document.body.classList.contains(cls));
        document.querySelectorAll(`[data-collapse="${b.dataset.collapse}"]`).forEach((x) => x.setAttribute('aria-expanded', !document.body.classList.contains(cls)));
      }));
      document.getElementById('btn-term-follow').addEventListener('click', (e) => { const on = !document.body.classList.contains('term-follow'); document.body.classList.toggle('term-follow', on); e.currentTarget.classList.toggle('on', on); e.currentTarget.setAttribute('aria-pressed', on); });
      const sel = document.getElementById('refresh-rate');
      sel.innerHTML = cfg.refreshOptionsSec.map((s) => `<option value="${s}">${s < 60 ? s + ' s' : s / 60 + ' min'}</option>`).join('');
      sel.addEventListener('change', () => { setRefresh(Number(sel.value)); toast(`Refresh every ${sel.selectedOptions[0].textContent}`, 'info'); });
      document.getElementById('scope').addEventListener('click', (e) => { const b = e.target.closest('[data-scope]'); if (b) setScope(b.dataset.scope); });

      ['compact', 'collapse-left', 'collapse-right', 'collapse-bottom', 'collapse-terminal'].forEach((c) => { if (prefs[c]) setBodyFlag(c, true, c === 'compact' ? 'btn-compact' : null); });
      setScope(prefs.scope || 'all');

      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') { if (closeDetail()) e.preventDefault(); return; }
        if (e.target.closest('input, textarea, select') || e.ctrlKey || e.metaKey || e.altKey) return;
        const k = e.key;
        const act = { f: toggleFullscreen, c: () => document.getElementById('btn-compact').click(), p: () => setPaused(!SOC.anim.paused), d: () => document.getElementById('btn-demo').click(),
          '/': () => document.getElementById('feed-search').focus(), '`': () => { if (document.body.classList.contains('collapse-terminal')) document.querySelector('[data-collapse="terminal"]').click(); document.getElementById('term-input').focus(); },
          1: () => setScope('all'), 2: () => setScope('real'), 3: () => setScope('sim'), '[': () => document.querySelector('[data-collapse="left"]').click(), ']': () => document.querySelector('[data-collapse="right"]').click(), '?': shortcutsHelp }[k.toLowerCase()];
        if (act) { e.preventDefault(); act(); }
      });
      document.addEventListener('visibilitychange', () => { if (!document.hidden) SOC.intel.sync(); });
      setRefresh(refreshSec);
    },
  };
})();
