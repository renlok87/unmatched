// Runs a command with backend/.env exported into the environment (secrets
// stay OUT of argv). Usage (from backend/):
//   node ../tools/s09/run-with-env.cjs <command> [args...]
const { spawnSync } = require('child_process');
const path = require('path');
const { loadEnvFile } = require(path.resolve(__dirname, '..', '_lib', 'env.cjs'));

const envPath = path.resolve(__dirname, '..', '..', 'backend', '.env');
const env = loadEnvFile(envPath, process.env);
const [cmd, ...args] = process.argv.slice(2);
if (!cmd) {
  console.error('usage: run-with-env.cjs <command> [args...]');
  process.exit(2);
}
const r = spawnSync(cmd, args, { env, stdio: 'inherit', windowsHide: true });
process.exit(r.status === null ? 1 : r.status);
