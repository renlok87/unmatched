// Manual utility to free port 5480 ONLY if held by this admin Vite dev server (AUD-P0-10).
// Never invoked automatically on `npm run dev` (which now uses `vite --port 5480 --strictPort`).
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const PORT = 5480;
const ADMIN_DIR = path.dirname(fileURLToPath(import.meta.url)).replace(/\\/g, '/').toLowerCase();

if (process.platform !== 'win32') {
  console.error('kill-port.js is a Windows-only manual helper; stop the process explicitly on POSIX.');
  process.exit(1);
}

const psScript = `
$conns = Get-NetTCPConnection -LocalPort ${PORT} -State Listen -ErrorAction SilentlyContinue
if (-not $conns) { exit 0 }
$pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
$procs = foreach ($procId in $pids) {
  Get-CimInstance Win32_Process -Filter "ProcessId = $procId" |
    Select-Object ProcessId, Name, CommandLine
}
$procs | ConvertTo-Json -Compress
`;

let raw = '';
try {
  raw = execFileSync('powershell', ['-NoProfile', '-NonInteractive', '-Command', psScript], {
    encoding: 'utf8',
    windowsHide: true,
  }).trim();
} catch (err) {
  console.error(`Failed to inspect listening process on port ${PORT}:`, err instanceof Error ? err.message : err);
  process.exit(1);
}

if (!raw) {
  console.log(`Port ${PORT} has no listening process.`);
  process.exit(0);
}

const parsed = JSON.parse(raw);
const procs = Array.isArray(parsed) ? parsed : [parsed];

let stopped = 0;
for (const p of procs) {
  const pid = Number(p.ProcessId);
  const name = String(p.Name || '').toLowerCase();
  const cmd = String(p.CommandLine || '').replace(/\\/g, '/').toLowerCase();
  const isAdminVite =
    pid > 0 &&
    name === 'node.exe' &&
    cmd.includes('vite') &&
    (cmd.includes(ADMIN_DIR) || cmd.includes(`--port ${PORT}`) || cmd.includes('/admin/'));

  if (!isAdminVite) {
    console.error(
      `Refusing to terminate PID ${pid} (${p.Name}) listening on port ${PORT}: does not match admin Vite server.`,
    );
    process.exit(1);
  }
  execFileSync('taskkill', ['/PID', String(pid), '/F'], { windowsHide: true, stdio: 'inherit' });
  stopped += 1;
}

console.log(`Stopped ${stopped} admin Vite process(es) listening on port ${PORT}.`);
