/**
 * Real-time clocks. Driven by the browser clock (Date) + Intl.DateTimeFormat — nothing hard-coded.
 * Ticks are aligned on the next second boundary so the seconds never drift or skip visibly.
 */
(function () {
  'use strict';
  const SOC = window.SOC;
  const cfg = window.SOC_CONFIG;
  const startedAt = Date.now();
  const formatters = new Map();

  function fmt(tz, opts) {
    const k = tz + JSON.stringify(opts);
    if (!formatters.has(k)) formatters.set(k, new Intl.DateTimeFormat('en-GB', { timeZone: tz, ...opts }));
    return formatters.get(k);
  }
  const TIME = { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false };
  const DATE = { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' };

  function offsetLabel(tz, d) {
    try {
      const p = fmt(tz, { timeZoneName: 'shortOffset' }).formatToParts(d).find((x) => x.type === 'timeZoneName');
      return p ? p.value.replace('GMT', 'UTC') .replace(/^UTC$/, 'UTC±0') : '';
    } catch { return ''; }
  }

  function uptime(ms) {
    const s = Math.floor(ms / 1000);
    const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    return `${d ? d + 'd ' : ''}${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`;
  }

  const localTz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  let els = null, timer = null;

  function render() {
    const now = new Date();
    if (!els) return;
    els.local.textContent = fmt(localTz, TIME).format(now);
    els.localTz.textContent = `${localTz} · ${offsetLabel(localTz, now)}`;
    els.utc.textContent = fmt('UTC', TIME).format(now);
    els.date.textContent = fmt(localTz, DATE).format(now).toUpperCase();
    els.uptime.textContent = uptime(Date.now() - startedAt);
    els.world.forEach(({ tz, time, off, day }) => {
      time.textContent = fmt(tz, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }).format(now);
      off.textContent = offsetLabel(tz, now);
      const h = Number(fmt(tz, { hour: '2-digit', hour12: false }).format(now));
      day.dataset.phase = h >= 7 && h < 19 ? 'day' : 'night';
      day.title = h >= 7 && h < 19 ? 'Business hours window (07-19)' : 'Off-hours (19-07)';
    });
    SOC.bus.emit('clock:tick', now);
  }

  function tick() { render(); timer = setTimeout(tick, 1000 - (Date.now() % 1000) + 5); }

  SOC.clock = {
    init() {
      const wc = document.getElementById('world-clocks');
      wc.innerHTML = cfg.clocks.map((c, i) => `
        <div class="wclock" data-i="${i}">
          <span class="wclock-day" aria-hidden="true"></span>
          <span class="wclock-label">${SOC.util.esc(c.label)}</span>
          <span class="wclock-time mono">--:--:--</span>
          <span class="wclock-off"></span>
        </div>`).join('');
      els = {
        local: document.getElementById('clock-local'), localTz: document.getElementById('clock-local-tz'),
        utc: document.getElementById('clock-utc'), date: document.getElementById('clock-date'), uptime: document.getElementById('clock-uptime'),
        world: cfg.clocks.map((c, i) => { const n = wc.querySelector(`[data-i="${i}"]`); return { tz: c.tz, time: n.querySelector('.wclock-time'), off: n.querySelector('.wclock-off'), day: n.querySelector('.wclock-day') }; }),
      };
      tick();
    },
    destroy() { clearTimeout(timer); },
    startedAt,
    localTz,
    uptime: () => uptime(Date.now() - startedAt),
    snapshot() {
      const now = new Date();
      return cfg.clocks.map((c) => ({ label: c.label, tz: c.tz, time: fmt(c.tz, TIME).format(now), date: fmt(c.tz, DATE).format(now), offset: offsetLabel(c.tz, now) }));
    },
  };
})();
