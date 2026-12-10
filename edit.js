#!/usr/bin/env node
// One command from raw footage to finished videos.
//
//   npm run edit -- "<video|folder>" [more files] [options]
//
//   --review           stop after the plan so you can read it first
//   --go               continue from an existing plan (after --review)
//   --notes "..."      instructions for the editor ("max 8 min", "no shorts", "make it funny")
//   --fix "..."        feedback on an edit already made ("drop the intro", "music too loud"):
//                      applies it, re-renders only what changed, delivers it, and learns from it
//   --length RANGE     main video length in minutes: 5-8 (between), 8 (about), -8 (at most),
//                      5- (at least); default: the content decides
//   --format NAME      builder | thinker | tutorial | vlog | highlights | music
//   --shorts N         number of shorts to make (default: Claude decides, 0-3)
//   --name NAME        project name (default: file or folder name)
//   --language CODE    force transcription language (en, pt)
//   --model NAME       Claude model for the editor (default: your Claude Code default)
//   --no-deliver       keep results in output/ only
//   --with LIST        turn optional features on for this video: plates, bubble (comma-separated)
//   --without LIST     turn them off for this video (e.g. --without plates)
//   --default-features forget this video's --with/--without and use profile/style.json again
//
// Steps: prepare (transcribe) -> Claude plans + writes EDLs -> render + QA ->
// Claude reviews renders and fixes EDLs (up to 2 rounds) -> thumbnails,
// publish notes -> copy finished files beside the source. Every note and fix
// is saved in profile/feedback.md, so the next edit already follows it.

const { spawn, spawnSync } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const readline = require('readline');
const lib = require('./lib');

const ROOT = __dirname;
const VALUE_FLAGS = ['notes', 'fix', 'length', 'format', 'shorts', 'name', 'language', 'model', 'with', 'without'];
const FEATURES = ['plates', 'bubble'];
const ALLOWED_TOOLS = ['Read', 'Write', 'Edit', 'Glob', 'Grep', 'Bash(python -m studio *)'];
const MAX_REVIEW_ROUNDS = 2;

function python() {
  for (const cmd of [process.env.PYTHON, 'python', 'python3', 'py'].filter(Boolean)) {
    const r = spawnSync(cmd, ['--version'], { windowsHide: true });
    if (!r.error && r.status === 0) return cmd;
  }
  lib.die('Python 3.10+ is required (set PYTHON to its path).');
}

function studio(args, { quiet = false } = {}) {
  // stdout is the JSON result; progress (stderr) streams straight to the console.
  const r = spawnSync(python(), ['-m', 'studio', ...args], {
    cwd: ROOT, encoding: 'utf8', windowsHide: true, maxBuffer: 64 << 20,
    stdio: ['ignore', 'pipe', quiet ? 'pipe' : 'inherit'], env: { ...process.env, PYTHONUTF8: '1' },
  });
  if (r.status !== 0) {
    if (quiet && r.stderr) process.stderr.write(r.stderr);
    if (r.stdout) process.stderr.write(r.stdout);
    throw new Error(`python -m studio ${args[0]} failed`);
  }
  return JSON.parse(r.stdout);
}

function claude(prompt, { label, model, logFile }) {
  console.log(`\n== Claude: ${label} ==`);
  const args = ['-p', prompt, '--output-format', 'stream-json', '--verbose',
    '--permission-mode', 'acceptEdits', '--allowedTools', ...ALLOWED_TOOLS];
  if (model) args.push('--model', model);
  return new Promise((resolve, reject) => {
    const child = spawn('claude', args, { cwd: ROOT, windowsHide: true, stdio: ['ignore', 'pipe', 'inherit'] });
    child.on('error', (e) => reject(new Error(`Could not start Claude Code (${e.message}). Is "claude" installed and logged in?`)));
    const log = fs.createWriteStream(logFile, { flags: 'a' });
    let result = null;
    readline.createInterface({ input: child.stdout }).on('line', (line) => {
      log.write(line + '\n');
      let event;
      try { event = JSON.parse(line); } catch { return; }
      if (event.type === 'assistant') {
        for (const item of event.message?.content || []) {
          if (item.type === 'text' && item.text.trim()) console.log(indent(item.text.trim()));
          if (item.type === 'tool_use') console.log(`  > ${describeTool(item)}`);
        }
      } else if (event.type === 'result') {
        result = event;
      }
    });
    child.on('close', (code) => {
      log.end();
      if (code !== 0 || !result || result.is_error) reject(new Error(`Claude ${label} pass failed (see ${logFile})`));
      else resolve(result.result);
    });
  });
}

function describeTool(item) {
  const input = item.input || {};
  if (item.name === 'Bash') return input.command;
  if (input.file_path) return `${item.name.toLowerCase()} ${path.relative(ROOT, input.file_path)}`;
  if (input.pattern) return `${item.name.toLowerCase()} ${input.pattern}`;
  return item.name;
}

function indent(text) {
  const lines = text.split('\n');
  const shown = lines.slice(0, 12).map((l) => '  ' + l).join('\n');
  return lines.length > 12 ? shown + '\n  ...' : shown;
}

function edits(projectDir) {
  const dir = path.join(projectDir, 'edits');
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter((f) => f.endsWith('.json')).sort().map((f) => path.join(dir, f));
}

function hash(file) {
  return crypto.createHash('sha1').update(fs.readFileSync(file)).digest('hex');
}

function rel(file) {
  return path.relative(ROOT, file).split(path.sep).join('/');
}

function lengthRule(value) {
  // "5-8" between, "8" about, "-8" at most, "5-" at least (minutes, decimals allowed).
  const m = /^\s*(\d+(?:\.\d+)?)?\s*(-)?\s*(\d+(?:\.\d+)?)?\s*$/.exec(String(value));
  if (!m || (!m[1] && !m[3]) || (!m[2] && m[3])) {
    lib.die(`--length "${value}" not understood. Use minutes: 5-8 (between), 8 (about), -8 (at most), 5- (at least).`);
  }
  const [low, high] = [m[1], m[3]].map((v) => (v === undefined ? null : Number(v)));
  if (low !== null && high !== null && low > high) lib.die(`--length "${value}": the minimum is above the maximum.`);
  if (!m[2]) return `about ${low} minutes (within ~15%)`;
  if (low !== null && high !== null) return `between ${low} and ${high} minutes`;
  return high !== null ? `at most ${high} minutes` : `at least ${low} minutes`;
}

function featureFlags(flags) {
  // --with plates,bubble / --without plates -> { plates: true, bubble: true } ...
  const chosen = {};
  for (const [flag, value] of [['with', true], ['without', false]]) {
    if (!(flag in flags)) continue;
    if (!flags[flag] || flags[flag] === true || String(flags[flag]).startsWith('--')) {
      lib.die(`--${flag} needs a feature: ${FEATURES.join(', ')}`);
    }
    for (const name of String(flags[flag]).split(',').map((s) => s.trim().toLowerCase()).filter(Boolean)) {
      if (!FEATURES.includes(name)) lib.die(`--${flag} ${name}: unknown feature (known: ${FEATURES.join(', ')})`);
      chosen[name] = value;
    }
  }
  return chosen;
}

function saveFeatures(projectDir, flags, chosen) {
  // Stored per project, so --go and --fix runs of the same video keep them. The studio applies them to every EDL.
  const file = path.join(projectDir, 'features.json');
  if (flags['default-features'] && fs.existsSync(file)) fs.unlinkSync(file);
  const saved = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
  const merged = { ...saved, ...chosen };
  if (Object.keys(chosen).length) fs.writeFileSync(file, JSON.stringify(merged, null, 2) + '\n');
  return merged;
}

function options(flags, features = {}) {
  const lines = [];
  const named = Object.entries(features);
  if (named.length) {
    lines.push(`Features set by Adrian for this video (the studio enforces them in every EDL): ` +
      named.map(([name, on]) => `${name} ${on ? 'ON' : 'OFF'}`).join(', ') + '.');
  }
  if (flags.length) {
    lines.push(`Length of the main video (set by Adrian, a hard limit): ${lengthRule(flags.length)}. ` +
      'Stay inside it, choosing the best material that fits; if the footage cannot fill the minimum without padding, go shorter and flag it. Shorts keep their own rules.');
  }
  if (flags.format) lines.push(`Format: ${flags.format}.`);
  if (flags.shorts !== undefined) lines.push(`Make exactly ${flags.shorts} short(s).`);
  if (flags.notes) {
    lines.push(`Adrian's instructions (follow them): ${flags.notes}`);
    lines.push('Learn from these instructions too: do step 8 of the skill (log them in profile/feedback.md and file any standing preference).');
  }
  return lines.join('\n');
}

async function main() {
  const { flags, positional } = lib.parseArgs(process.argv.slice(2), VALUE_FLAGS);
  if (!positional.length || flags.help) {
    console.log(fs.readFileSync(__filename, 'utf8').split('\n').slice(1, 22).map((l) => l.replace(/^\/\/ ?/, '')).join('\n'));
    return;
  }
  if (flags['no-shorts']) flags.shorts = 0;
  const chosenFeatures = featureFlags(flags);   // check --with/--without before the long transcription
  const started = Date.now();

  console.log('== Preparing footage (transcription is cached after the first run) ==');
  const prepareArgs = ['prepare', ...positional];
  if (flags.name) prepareArgs.push('--name', flags.name);
  if (flags.language) prepareArgs.push('--language', flags.language);
  const prepared = studio(prepareArgs);
  const projectDir = prepared.project;
  const project = rel(projectDir);
  const logs = path.join(projectDir, 'logs');
  fs.mkdirSync(logs, { recursive: true });
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const logFile = path.join(logs, `claude-${stamp}.jsonl`);
  const planFile = path.join(projectDir, 'plan.md');
  const ask = { model: flags.model, logFile };
  const features = saveFeatures(projectDir, flags, chosenFeatures);

  // 1. Plan and EDLs.
  const base = `Use the edit-video skill (.claude/skills/edit-video/SKILL.md). Project: ${project} ` +
    `(already prepared: takes.md and overview sheets exist; do not run prepare).\n${options(flags, features)}\n`;
  const rendered = {};
  if (flags.fix) {
    // Feedback on finished edits: only the EDLs Claude changes are re-rendered and re-delivered.
    if (!edits(projectDir).length) lib.die(`Nothing to fix yet: no edits in ${project}/edits/. Run without --fix first.`);
    for (const f of edits(projectDir)) {
      if (fs.existsSync(path.join(projectDir, 'renders', path.basename(f, '.json'), 'render.json'))) rendered[f] = hash(f);
    }
    await claude(base + `Adrian watched the finished edits and gave this feedback: "${flags.fix}"\n` +
      'First do step 8 of the skill (log it in profile/feedback.md, file any standing preference, update style.json if it is a setting). ' +
      'Then apply it: edit the affected EDLs in edits/ (and plan.md) and run check on each until clean. If the thumbnail or titles ' +
      'should change, change them too (thumbnail command, publish block). Do not render: the pipeline re-renders changed EDLs. ' +
      `Finally update ${project}/report.md with what changed and why, and a "Learned" line.`, { ...ask, label: 'applying feedback' });
  } else if (flags.go) {
    if (!fs.existsSync(planFile)) lib.die(`No plan yet. Run without --go first (optionally with --review).`);
    await claude(base + `Adrian has read ${project}/plan.md and approved it${flags.notes ? ' with the instructions above (update plan.md accordingly)' : ''}. ` +
      'Do step 4 (write the EDLs and run check on each until clean). Do not render: the pipeline renders after you finish.', { ...ask, label: 'writing EDLs' });
  } else if (flags.review) {
    for (const f of edits(projectDir)) fs.renameSync(f, f + '.old');
    await claude(base + 'REVIEW MODE: do steps 0-3 only. Write plan.md and stop; do not write EDLs.', { ...ask, label: 'planning' });
    console.log(`\n${fs.readFileSync(planFile, 'utf8')}\n`);
    console.log(`Plan saved: ${planFile}\nTo go ahead:  npm run edit -- ${positional.map((p) => `"${p}"`).join(' ')} --go [--notes "changes"]`);
    return;
  } else {
    for (const f of edits(projectDir)) fs.renameSync(f, f + '.old');
    await claude(base + 'Do steps 0-4: write plan.md, then the EDLs, and run check on each until clean. ' +
      'Do not render: the pipeline renders after you finish.', { ...ask, label: 'planning and writing EDLs' });
  }
  const files = edits(projectDir);
  if (!files.length) lib.die(`Claude wrote no EDLs in ${project}/edits/.`);
  const untouched = new Set(files.filter((f) => rendered[f] === hash(f)));  // --fix: edits the feedback didn't change
  if (flags.fix && untouched.size === files.length) {
    console.log('\nNo edit needed re-rendering (the feedback was saved for future edits).');
    const report = path.join(projectDir, 'report.md');
    if (fs.existsSync(report)) console.log(`\n${fs.readFileSync(report, 'utf8')}`);
    return;
  }

  // 2. Render, QA, review: repeat while the reviewer changes EDLs.
  for (let round = 1; round <= MAX_REVIEW_ROUNDS; round++) {
    for (const file of edits(projectDir)) {
      if (rendered[file] === hash(file)) continue;
      console.log(`\n== Rendering ${path.basename(file, '.json')} ==`);
      studio(['render', file]);
      studio(['qa', file], { quiet: true });
      rendered[file] = hash(file);
    }
    const before = Object.fromEntries(edits(projectDir).map((f) => [f, hash(f)]));
    const last = round === MAX_REVIEW_ROUNDS;
    const toReview = edits(projectDir).filter((f) => !untouched.has(f) || rendered[f] !== hash(f));
    await claude(base + `Step 5 review, round ${round} of ${MAX_REVIEW_ROUNDS}. Renders and QA are done for: ` +
      toReview.map((f) => rel(f)).join(', ') + '. For each, read renders/<edit>/qa.json and look at every review sheet it lists. ' +
      'Fix real problems by editing the EDL and running check (do not render; the pipeline re-renders changed EDLs). ' +
      (last ? 'This is the final round: only fix clear defects. ' : '') +
      (flags.fix
        ? `This is a fix pass for Adrian's feedback ("${flags.fix}"): check that it is applied well. Remake thumbnail.jpg only if it ` +
          `should change. Keep the "what changed" and "Learned" lines in ${project}/report.md and update the rest of it.`
        : 'Then do step 6 except publish and deliver (the pipeline runs those): make thumbnail.jpg for the main long-form edit. ' +
          `Finally write ${project}/report.md with the step 7 report (deliverables, segment tables, title options, flags).`),
    { ...ask, label: `review round ${round}` });
    const changed = edits(projectDir).filter((f) => before[f] !== hash(f));
    if (!changed.length) break;
    if (last) {
      for (const file of changed) {
        console.log(`\n== Re-rendering ${path.basename(file, '.json')} after review ==`);
        studio(['render', file]);
        studio(['qa', file], { quiet: true });
      }
    }
  }

  // 3. Package and deliver.
  const delivered = [];
  for (const file of edits(projectDir).filter((f) => !untouched.has(f) || rendered[f] !== hash(f))) {
    studio(['publish', file], { quiet: true });
    if (!flags['no-deliver']) delivered.push(...Object.values(studio(['deliver', file], { quiet: true }).delivered));
  }
  const report = path.join(projectDir, 'report.md');
  if (fs.existsSync(report)) console.log(`\n${fs.readFileSync(report, 'utf8')}`);
  console.log(`\nDone in ${lib.fmtDuration((Date.now() - started) / 1000)}.`);
  if (delivered.length) console.log('Delivered:\n' + delivered.map((f) => `  ${f}`).join('\n'));
  console.log(`Working files: ${projectDir}`);
  console.log(`Want changes? npm run edit -- ${positional.map((p) => `"${p}"`).join(' ')} --fix "what to change"`);
  console.log('(Every fix is saved in profile/feedback.md, so future edits follow it.)');
}

main().catch((error) => lib.die(error.message));
