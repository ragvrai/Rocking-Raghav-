// Parse (without running) every inline <script> in the HTML files given as arguments.
// Usage: node .github/scripts/check-inline-js.mjs firefly-jar/*.html
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import vm from 'node:vm';

// Comments are matched too, so that a script inside one is skipped.
const SCRIPT = /<!--[\s\S]*?-->|<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi;
const CLASSIC = ['', 'text/javascript', 'application/javascript'];

function parseModule(code) {
  const dir = mkdtempSync(join(tmpdir(), 'inline-js-'));
  try {
    const file = join(dir, 'script.mjs');
    writeFileSync(file, code);
    const run = spawnSync(process.execPath, ['--check', file], { encoding: 'utf8' });
    if (run.status !== 0) throw new Error(run.stderr || String(run.error));
  } finally {
    rmSync(dir, { recursive: true });
  }
}

const files = process.argv.slice(2);
let failed = files.length === 0;
if (failed) console.log('ERROR no HTML files given');

for (const file of files) {
  const html = readFileSync(file, 'utf8');
  let parsed = 0;
  for (const match of html.matchAll(SCRIPT)) {
    const [, attrs, code] = match;
    if (attrs === undefined) continue;
    if (/\ssrc\s*=/i.test(attrs)) continue;
    const type = (attrs.match(/\stype\s*=\s*["']?([^"'\s>]*)/i)?.[1] ?? '').toLowerCase();
    const codeStart = match.index + match[0].indexOf('>') + 1;
    const lineOffset = html.slice(0, codeStart).split('\n').length - 1;
    try {
      if (CLASSIC.includes(type)) new vm.Script(code, { filename: file, lineOffset });
      else if (type === 'module') parseModule('\n'.repeat(lineOffset) + code);
      else if (type.endsWith('json') || type === 'importmap') JSON.parse(code);
      else throw new Error(`unknown script type "${type}"; teach this check about it`);
      parsed++;
    } catch (error) {
      failed = true;
      console.log(`ERROR ${file}: script starting on line ${lineOffset + 1}\n${error.stack}`);
    }
  }
  if (/<script\b/i.test(html.replace(SCRIPT, ''))) {
    failed = true;
    console.log(`ERROR ${file}: a <script> tag is never closed`);
  } else if (parsed === 0) {
    failed = true;
    console.log(`ERROR ${file}: no inline script parsed`);
  }
  console.log(`${file}: ${parsed} inline script(s) parse`);
}
process.exit(failed ? 1 : 0);
