#!/usr/bin/env node
// Transcript only (no editing): npm run transcribe -- "<video>" [--language pt]
// Saves "<video> - transcript.txt" beside the video, timestamped by paragraph.
const { spawnSync } = require('child_process');
const lib = require('./lib');

const { flags, positional } = lib.parseArgs(process.argv.slice(2), ['language', 'name']);
if (!positional.length) lib.die('Usage: npm run transcribe -- "<video>" [--language pt]');
const python = process.env.PYTHON || 'python';
const run = (args) => {
  const r = spawnSync(python, ['-m', 'studio', ...args], { cwd: __dirname, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true });
  if (r.status !== 0) lib.die(`python -m studio ${args[0]} failed`);
  return JSON.parse(r.stdout);
};
const prepareArgs = ['prepare', ...positional];
if (flags.language) prepareArgs.push('--language', flags.language);
if (flags.name) prepareArgs.push('--name', flags.name);
const { project } = run(prepareArgs);
for (const file of run(['transcript', project]).transcripts) console.log(`Transcript: ${file}`);
