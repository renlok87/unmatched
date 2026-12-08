// Isolated local QA backend on PORT 3001 connected to real Postgres :5433 & Redis :6379.
// Monkey-patches ONLY GqlThrottlerGuard & ThrottlerGuard in-memory so multi-match real-UI bot
// tournaments are not artificially blocked by per-minute rate limits. Zero edits to production backend code.
const fs = require('fs');
const path = require('path');

const backendDir = path.resolve(__dirname, '../../backend');
process.chdir(backendDir);

// Load backend/.env without overriding PORT / QA_PORT
const envPath = path.join(backendDir, '.env');
if (fs.existsSync(envPath)) {
  const lines = fs.readFileSync(envPath, 'utf8').split(/\r?\n/);
  for (const raw of lines) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const eq = line.indexOf('=');
    if (eq <= 0) continue;
    const k = line.slice(0, eq).trim();
    let v = line.slice(eq + 1).trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
      v = v.slice(1, -1);
    }
    if (process.env[k] === undefined) {
      process.env[k] = v;
    }
  }
}

process.env.PORT = process.env.QA_PORT || '3001';
process.env.UNMATCHED_QA_MENU_ENABLED = process.env.UNMATCHED_QA_MENU_ENABLED || '1';

// Patch throttler guards in-memory BEFORE loading main.js
const { ThrottlerGuard } = require(path.join(backendDir, 'node_modules/@nestjs/throttler'));
ThrottlerGuard.prototype.canActivate = async function () {
  return true;
};

const { GqlThrottlerGuard } = require(path.join(backendDir, 'dist/src/games/guards/gql-throttler.guard.js'));
GqlThrottlerGuard.prototype.canActivate = async function () {
  return true;
};

console.log(`[QA-BACKEND] Starting real NestJS backend on PORT=${process.env.PORT} (throttler relaxed in-memory only)`);
require(path.join(backendDir, 'dist/src/main.js'));
