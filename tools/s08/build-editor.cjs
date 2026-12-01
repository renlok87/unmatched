// Run UBT Build.bat hidden with safe Windows cmd.exe quoting, print tail + real exit status (AUD-P1-15).
const { spawnSync } = require('child_process');
const path = require('path');

function quoteCmdArg(arg) {
  const s = String(arg);
  if (/[\r\n]/.test(s)) {
    throw new Error(`Invalid newline in build argument: ${JSON.stringify(s)}`);
  }
  // Reject unescaped shell control metacharacters outside simple paths/flags.
  if (/[&|<>^%!`]/.test(s)) {
    throw new Error(`Unsafe cmd metacharacter in build argument: ${s}`);
  }
  if (s === '' || /[\s"]/.test(s)) {
    return `"${s.replace(/(\\*)"/g, '$1$1\\"').replace(/(\\+)$/, '$1$1')}"`;
  }
  return s;
}

const ueRoot = process.env.UE_ROOT || 'C:\\Program Files\\Epic Games\\UE_5.9';
const bat = path.join(ueRoot, 'Engine', 'Build', 'BatchFiles', 'Build.bat');
const args = process.argv.slice(2).map(quoteCmdArg);
// Extra outer quotes prevent cmd.exe /c from stripping quotes around the executable + last arg.
const cmdLine = `"${quoteCmdArg(bat)}${args.length ? ' ' + args.join(' ') : ''}"`;

const r = spawnSync('cmd.exe', ['/d', '/s', '/c', cmdLine], {
  windowsHide: true,
  windowsVerbatimArguments: true,
  encoding: 'utf8',
  timeout: 570000,
  env: process.env,
});
const out = (r.stdout || '') + (r.stderr || '');
const lines = out.split(/\r?\n/).filter((l) => l.trim().length > 0);
console.log(lines.slice(-220).join('\n'));
console.log('EXIT=' + r.status);
if (r.status !== 0) process.exitCode = 1;
