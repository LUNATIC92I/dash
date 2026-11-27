'use strict';
/**
 * Shared helpers for the SOC proxy: env loading, HTTP fetch with timeout,
 * IOC type detection and stable hashing for de-duplication.
 */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

function loadEnv(file) {
  if (!fs.existsSync(file)) return;
  const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
  for (const line of lines) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (!m || line.trim().startsWith('#')) continue;
    let v = m[2];
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    if (process.env[m[1]] === undefined) process.env[m[1]] = v;
  }
}

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

/** fetch() with a hard timeout and JSON/text parsing. Throws HttpError on non-2xx. */
async function httpRequest(url, { method = 'GET', headers = {}, body, timeoutMs = 15000, as = 'json' } = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      method, body, signal: ctrl.signal,
      headers: { 'User-Agent': 'SOC-Command-Center/1.0 (+self-hosted dashboard)', Accept: 'application/json', ...headers },
    });
    if (!res.ok) {
      const txt = (await res.text().catch(() => '')).slice(0, 200);
      throw new HttpError(res.status, `HTTP ${res.status} ${res.statusText}${txt ? ' — ' + txt : ''}`);
    }
    return as === 'json' ? await res.json() : await res.text();
  } catch (e) {
    if (e.name === 'AbortError') throw new HttpError(504, `Timeout after ${timeoutMs} ms`);
    throw e;
  } finally {
    clearTimeout(timer);
  }
}

const RE = {
  ipv4: /^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$/,
  sha256: /^[a-f0-9]{64}$/i,
  md5: /^[a-f0-9]{32}$/i,
  sha1: /^[a-f0-9]{40}$/i,
  url: /^https?:\/\/[^\s]+$/i,
  domain: /^(?=.{1,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,63}$/i,
  cve: /^CVE-\d{4}-\d{4,}$/i,
};

function detectIocType(v) {
  const s = String(v || '').trim();
  if (RE.ipv4.test(s)) return 'ip';
  if (RE.sha256.test(s)) return 'sha256';
  if (RE.sha1.test(s)) return 'sha1';
  if (RE.md5.test(s)) return 'md5';
  if (RE.url.test(s)) return 'url';
  if (RE.cve.test(s)) return 'cve';
  if (RE.domain.test(s)) return 'domain';
  return null;
}

const hashId = (...parts) => crypto.createHash('sha1').update(parts.join('|')).digest('hex').slice(0, 16);

function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return fallback; }
}
function writeJson(file, data) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = file + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(data));
  fs.renameSync(tmp, file);
}

module.exports = { loadEnv, httpRequest, HttpError, detectIocType, hashId, readJson, writeJson, RE };
