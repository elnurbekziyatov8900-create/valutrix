// Regenerates public/Elnur-Ziyatov-CV.pdf from the /cv page.
// Usage: start the dev server (npm run dev), then: npm run cv:pdf
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const url = process.argv[2] ?? 'http://localhost:5173/cv';
const out = resolve('public/Elnur-Ziyatov-CV.pdf');
const browsers = [
  process.env.CHROME_PATH,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].filter(Boolean);
const browser = browsers.find((b) => existsSync(b));
if (!browser) throw new Error('Chrome/Edge not found — set CHROME_PATH');

execFileSync(browser, [
  '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=8000',
  `--user-data-dir=${mkdtempSync(join(tmpdir(), 'cvpdf-'))}`,
  `--print-to-pdf=${out}`, url,
], { stdio: 'ignore' });
console.log(`CV written to ${out}`);
