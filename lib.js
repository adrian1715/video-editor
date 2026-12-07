// Small shared helpers for the Node launchers (edit.js, setup.js, download.js).
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const EXE = process.platform === 'win32' ? '.exe' : '';

function works(cmd, args = ['-version']) {
  const r = spawnSync(cmd, args, { stdio: 'ignore', windowsHide: true });
  return !r.error && r.status === 0;
}

function findFile(dir, name, depth = 4) {
  if (depth < 0 || !fs.existsSync(dir)) return null;
  let entries;
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return null; }
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isFile() && entry.name.toLowerCase() === name.toLowerCase()) return full;
    if (entry.isDirectory()) {
      const found = findFile(full, name, depth - 1);
      if (found) return found;
    }
  }
  return null;
}

// ffmpeg/ffprobe: FFMPEG_DIR, then PATH, then a winget install (PATH may not be refreshed yet).
function findFfTool(name) {
  if (process.env.FFMPEG_DIR) {
    const p = path.join(process.env.FFMPEG_DIR, name + EXE);
    if (fs.existsSync(p)) return p;
  }
  if (works(name)) return name;
  if (process.env.LOCALAPPDATA) {
    return findFile(path.join(process.env.LOCALAPPDATA, 'Microsoft', 'WinGet', 'Packages'), name + EXE, 4);
  }
  return null;
}

function parseArgs(argv, valueFlags = []) {
  const flags = {};
  const positional = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { positional.push(a); continue; }
    const [key, inline] = a.slice(2).split(/=(.*)/s);
    if (inline !== undefined) flags[key] = inline;
    else if (valueFlags.includes(key)) flags[key] = argv[++i];
    else flags[key] = true;
  }
  return { flags, positional };
}

function fmtDuration(sec) {
  sec = Math.round(sec);
  const h = Math.floor(sec / 3600), m = Math.floor(sec / 60) % 60, s = sec % 60;
  if (h) return `${h}h ${String(m).padStart(2, '0')}m`;
  if (m) return `${m}m ${String(s).padStart(2, '0')}s`;
  return `${s}s`;
}

function die(msg) {
  console.error(`\nError: ${msg}`);
  process.exit(1);
}

module.exports = { works, findFile, findFfTool, parseArgs, fmtDuration, die };
