#!/usr/bin/env node
// One-time setup (safe to re-run): checks tools, installs Python packages,
// downloads fonts and the royalty-free starter music, generates sound effects.
//
//   npm run setup                 everything
//   npm run setup -- --no-music   skip the ~150 MB starter music pack
//   npm run setup -- --check      only report what's missing

const { spawnSync } = require('child_process');
const fs = require('fs');
const https = require('https');
const path = require('path');
const lib = require('./lib');

const ROOT = __dirname;
const FONTS = {
  // Brand fonts (profile/brand.md): display, body, mono. All SIL Open Font License.
  'ArchivoBlack-Regular.ttf': 'https://github.com/google/fonts/raw/main/ofl/archivoblack/ArchivoBlack-Regular.ttf',
  'Inter-Bold.ttf': 'https://cdn.jsdelivr.net/fontsource/fonts/inter@5.1.1/latin-700-normal.ttf',
  'JetBrainsMono-Bold.ttf': 'https://github.com/JetBrains/JetBrainsMono/raw/master/fonts/ttf/JetBrainsMono-Bold.ttf',
};
const { flags } = lib.parseArgs(process.argv.slice(2));
let problems = 0;

function ok(msg) { console.log(`  ok  ${msg}`); }
function bad(msg) { problems++; console.log(`  !!  ${msg}`); }

function download(url, dest, redirects = 5) {
  return new Promise((resolve, reject) => {
    https.get(url, { headers: { 'User-Agent': 'video-editor-setup' } }, (res) => {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location && redirects > 0) {
        res.resume();
        return resolve(download(new URL(res.headers.location, url).toString(), dest, redirects - 1));
      }
      if (res.statusCode !== 200) { res.resume(); return reject(new Error(`HTTP ${res.statusCode} for ${url}`)); }
      fs.mkdirSync(path.dirname(dest), { recursive: true });
      const tmp = dest + '.part';
      const out = fs.createWriteStream(tmp);
      res.pipe(out);
      out.on('finish', () => out.close(() => { fs.renameSync(tmp, dest); resolve(); }));
      out.on('error', reject);
    }).on('error', reject);
  });
}

function findPython() {
  for (const cmd of [process.env.PYTHON, 'python', 'python3', 'py'].filter(Boolean)) {
    const r = spawnSync(cmd, ['-c', 'import sys;print(sys.version_info[:2]>=(3,10))'], { encoding: 'utf8', windowsHide: true });
    if (!r.error && r.status === 0 && r.stdout.trim() === 'True') return cmd;
  }
  return null;
}

async function main() {
  console.log('Tools');
  const ffmpeg = lib.findFfTool('ffmpeg');
  if (ffmpeg) ok(`ffmpeg (${ffmpeg})`); else bad('FFmpeg missing: winget install Gyan.FFmpeg (then open a new terminal)');
  const python = findPython();
  if (python) ok(`python (${python})`); else bad('Python 3.10+ missing: https://www.python.org/downloads/ (tick "Add to PATH")');
  if (lib.works('claude', ['--version'])) ok('Claude Code CLI');
  else bad('Claude Code CLI missing: needed by "npm run edit" (https://claude.com/claude-code)');

  if (python) {
    console.log('Python packages');
    const missing = spawnSync(python, ['-c', 'import faster_whisper, PIL, numpy'], { windowsHide: true }).status !== 0;
    if (missing && !flags.check) {
      const r = spawnSync(python, ['-m', 'pip', 'install', '-r', path.join(ROOT, 'requirements.txt')], { stdio: 'inherit', windowsHide: true });
      if (r.status === 0) ok('installed requirements.txt'); else bad('pip install -r requirements.txt failed');
    } else if (missing) bad('run without --check to install requirements.txt');
    else ok('faster-whisper, Pillow, numpy');
    const cv = spawnSync(python, ['-c', 'import cv2'], { windowsHide: true }).status === 0;
    console.log(cv ? '  ok  opencv (face finding)' : '  --  optional: python -m pip install opencv-python-headless (auto face finding for vertical crops)');
  }

  console.log('Fonts');
  for (const [name, url] of Object.entries(FONTS)) {
    const dest = path.join(ROOT, 'assets', 'fonts', name);
    if (fs.existsSync(dest)) { ok(name); continue; }
    if (flags.check) { bad(`${name} missing`); continue; }
    try { await download(url, dest); ok(`${name} downloaded`); } catch (e) { bad(`${name}: ${e.message}`); }
  }

  if (python) {
    console.log('Sound effects');
    if (fs.existsSync(path.join(ROOT, 'assets', 'sfx', 'whoosh.wav'))) ok('assets/sfx');
    else if (!flags.check) {
      const r = spawnSync(python, ['-m', 'studio', 'sfx'], { cwd: ROOT, stdio: ['ignore', 'ignore', 'inherit'], windowsHide: true });
      if (r.status === 0) ok('generated whoosh, swoosh, pop, ding, click'); else bad('could not generate sound effects');
    } else bad('sound effects missing');
  }

  if (!flags['no-music']) {
    console.log('Music (royalty-free starter pack, CC BY 4.0, credits added automatically)');
    const index = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets', 'music', 'library.json'), 'utf8'));
    let have = 0;
    for (const track of index.tracks.filter((t) => !t.file)) {
      const dest = path.join(ROOT, 'assets', 'music', 'library', `${track.title}.mp3`);
      if (fs.existsSync(dest)) { have++; continue; }
      if (flags.check) continue;
      const url = `https://incompetech.com/music/royalty-free/mp3-royaltyfree/${encodeURIComponent(track.title)}.mp3`;
      try { await download(url, dest); have++; process.stdout.write(`  ..  ${track.title}\n`); } catch (e) { bad(`${track.title}: ${e.message}`); }
    }
    ok(`${have} starter tracks; add your own songs to assets/music/own/`);
  }

  console.log(problems ? `\n${problems} problem(s) above.` : '\nAll set. Try: npm run edit -- "C:\\path\\to\\video.mp4" --review');
  process.exit(problems ? 1 : 0);
}

main().catch((e) => lib.die(e.message));
