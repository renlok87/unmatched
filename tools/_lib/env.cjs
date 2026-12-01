'use strict';
// Shared .env parsing and atomic updating for Node tools (AUD-P1-15).
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

function stripQuotes(raw) {
  const trimmed = raw.trim();
  if (trimmed.length >= 2) {
    const first = trimmed[0];
    const last = trimmed[trimmed.length - 1];
    if ((first === '"' && last === '"') || (first === "'" && last === "'")) {
      return trimmed.slice(1, -1);
    }
  }
  return trimmed;
}

function parseEnvText(text) {
  const out = {};
  for (const line of String(text).split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const m = trimmed.match(/^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$/);
    if (m) out[m[1]] = stripQuotes(m[2]);
  }
  return out;
}

function loadEnvFile(envPath, baseEnv = process.env) {
  const result = { ...baseEnv };
  const parsed = parseEnvText(fs.readFileSync(envPath, 'utf8'));
  for (const [k, v] of Object.entries(parsed)) {
    if (!(k in result)) result[k] = v;
  }
  return result;
}

function updateEnvFileAtomic(envPath, updates) {
  const raw = fs.existsSync(envPath) ? fs.readFileSync(envPath, 'utf8') : '';
  const nl = raw.includes('\r\n') ? '\r\n' : '\n';
  const lines = raw ? raw.split(/\r?\n/) : [];
  for (const [key, value] of Object.entries(updates)) {
    const prefix = `${key}=`;
    const idx = lines.findIndex((line) => line.startsWith(prefix));
    if (idx >= 0) lines[idx] = prefix + value;
    else lines.push(prefix + value);
  }
  const dir = path.dirname(envPath);
  const tmp = path.join(dir, `.${path.basename(envPath)}.tmp.${process.pid}.${crypto.randomBytes(6).toString('hex')}`);
  const payload = lines.join(nl) + (lines.length && lines[lines.length - 1] !== '' ? nl : '');
  try {
    fs.writeFileSync(tmp, payload, 'utf8');
    fs.renameSync(tmp, envPath);
  } catch (err) {
    try { fs.rmSync(tmp, { force: true }); } catch {}
    throw err;
  }
}

module.exports = { loadEnvFile, parseEnvText, stripQuotes, updateEnvFileAtomic };
