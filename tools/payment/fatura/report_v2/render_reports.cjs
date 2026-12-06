#!/usr/bin/env node
'use strict';

const fs = require('node:fs/promises');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { randomUUID } = require('node:crypto');
const { parseArgs } = require('node:util');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '../../../..');
const FAMILY = path.join('Finance_Security', 'payment', 'payments-and-funds');
const EDITION = 'fatura-report-v2';
const TASKS = ['pay-docs', 'pay-initiate', 'transfer-funds', 'refund-reverse', 'reconcile-settle'];

async function main() {
  const { positionals, values } = parseArgs({
    options: {
      trial: { type: 'string', default: '1' },
      'out-root': { type: 'string' },
    },
    allowPositionals: true,
  });
  const [kind] = positionals;
  if (positionals.length !== 1 || !['reference', 'model'].includes(kind)) {
    throw new Error('Usage: node render_reports.cjs reference|model [--trial 1] [--out-root DIR]');
  }
  if (!/^[1-9][0-9]*$/.test(values.trial)) {
    throw new Error('Use a positive integer trial number.');
  }
  const trial = `trial-${values.trial}`;
  const targetRoot = path.resolve(values['out-root'] || path.join(ROOT, 'reports'));
  const pairs = [];
  for (const slug of TASKS) {
    const key = path.join(FAMILY, slug, EDITION);
    try {
      await fs.access(path.join(ROOT, 'task', key, 'task.toml'));
    } catch (error) {
      if (error.code === 'ENOENT') continue;
      throw error;
    }
    const source = kind === 'reference'
      ? path.join(ROOT, 'task', key, 'solution', 'reference.html')
      : path.join(ROOT, 'traj_and_artifacts', key, trial, 'artifacts', 'report.html');
    const filename = kind === 'reference' ? 'reference.pdf' : `model-${trial}.pdf`;
    pairs.push({ source, target: path.join(targetRoot, key, filename) });
  }
  if (!pairs.length) throw new Error('No registered payment report tasks found.');
  for (const { source } of pairs) {
    const stat = await fs.lstat(source);
    if (!stat.isFile() || stat.size === 0) {
      throw new Error(`Missing ordinary HTML report: ${source}`);
    }
  }

  const executablePath = process.env.CHROME_PATH;
  const browser = await chromium.launch({
    headless: true,
    ...(executablePath ? { executablePath } : { channel: 'chrome' }),
  });
  try {
    const context = await browser.newContext({ javaScriptEnabled: false, offline: true });
    const page = await context.newPage();
    await page.emulateMedia({ media: 'print' });
    for (const { source, target } of pairs) {
      await fs.mkdir(path.dirname(target), { recursive: true });
      const temporary = `${target}.${randomUUID()}.tmp`;
      try {
        await page.goto(pathToFileURL(source).href);
        await page.pdf({
          path: temporary,
          format: 'A4',
          landscape: true,
          preferCSSPageSize: true,
          printBackground: true,
          margin: { top: '10mm', bottom: '10mm', left: '10mm', right: '10mm' },
        });
        await fs.rename(temporary, target);
        console.log(path.relative(ROOT, source), '→', target);
      } finally {
        await fs.rm(temporary, { force: true });
      }
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
