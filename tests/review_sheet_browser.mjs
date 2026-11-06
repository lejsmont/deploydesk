// Browser behavior checks run by pytest through the standard make test target.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import fs from 'node:fs/promises';

// why: Puppeteer is installed inside the diagram skill, not at the repository root.
const requireSkill = createRequire(new URL('../dev/skills/mermaid-c4/package.json', import.meta.url));
const puppeteer = requireSkill('puppeteer');

const [sample, sheet, directory, rebuilt, ordinary, mismatchSheet, commit] = process.argv.slice(2);
const options = {args: ['--no-sandbox', '--disable-setuid-sandbox']};
if (process.env.CHROME_PATH) options.executablePath = process.env.CHROME_PATH;
const browser = await puppeteer.launch(options);
try {
  const page = await browser.newPage();
  // why: Direct mouse clicks avoid a page.click hang seen with this review sheet.
  async function click(selector) {
    const box = await (await page.$(selector)).boundingBox();
    assert.ok(box, `Clickable element must be visible: ${selector}`);
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  }
  await page.setViewport({width: 1440, height: 900});
  await page.setOfflineMode(true);
  await page.setRequestInterception(true);
  const remote = [];
  const errors = [];
  page.on('request', request => {
    if (/^https?:/.test(request.url())) { remote.push(request.url()); request.abort(); }
    else request.continue();
  });
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(pathToFileURL(rebuilt).href);
  let tools = await page.$eval('#question-tools', el => el.textContent);
  assert.match(tools, /Rebuilt from fixture files at commit/);
  assert.ok(tools.includes(commit));
  assert.match(tools, /not saved by the run/);
  assert.match(tools, /12345/);
  assert.equal(await page.$eval('#claims', el => el.value), '');
  assert.equal(await page.$eval('#escalation', el => el.value), '');
  await page.goto(pathToFileURL(ordinary).href);
  tools = await page.$eval('#question-tools', el => el.textContent);
  assert.match(tools, /Tool result values were not saved in this artifact/);
  assert.doesNotMatch(tools, /12345/);
  await page.goto(pathToFileURL(mismatchSheet).href);
  tools = await page.$eval('#question-tools', el => el.textContent);
  assert.match(tools, /Rebuilt outcome differs from saved outcome: saved not_found; rebuilt ok/);
  assert.match(tools, /No record shown/);
  assert.doesNotMatch(tools, /12345/);
  await page.goto(pathToFileURL(sample).href);
  assert.match(await page.$eval('#case-title', el => el.textContent), /sample-renewal-refund/);
  assert.match(await page.$eval('#chunks', el => el.textContent), /Exact chunk text was not saved/);
  await page.goto(pathToFileURL(sheet).href);
  assert.match(await page.$eval('#case-title', el => el.textContent), /0\/2 decided/);
  assert.equal(await page.evaluate(() => window.pwned), undefined);
  assert.equal(await page.$$eval('.chunk', els => els.length), 2);
  assert.equal(await page.$$eval('.cited', els => els.length), 1);
  assert.match(await page.$eval('#question-tools', el => el.textContent), /12345/);
  assert.match(await page.$eval('#answer-evidence', el => el.textContent), /Stored critique/);
  assert.match(await page.$eval('#answer-evidence', el => el.textContent), /Initial answerer draft/);
  assert.match(await page.$eval('#answer-evidence', el => el.textContent), /Final delivered answer/);
  assert.equal(await page.$$eval('.review-card', els => els.length), 2);
  assert.doesNotMatch(await page.$eval('#answer-evidence', el => el.textContent), /reviewed_draft/);
  assert.deepEqual(await page.evaluate(() => {
    const main = document.querySelector('main').getBoundingClientRect();
    const panes = [...document.querySelectorAll('.pane')].map(el => el.getBoundingClientRect());
    return [panes.length, panes.every(rect => rect.top === panes[0].top),
      main.bottom <= innerHeight, document.documentElement.scrollHeight <= innerHeight];
  }), [3, true, true, true]);
  await page.setViewport({width: 1280, height: 720});
  assert.equal(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight), true);
  await page.setViewport({width: 1440, height: 900});
  const note = '  Browser note\n"quoted" & < >  ';
  await page.select('#initial-claims', 'unsupported');
  await page.select('#claims', 'supported');
  await page.select('#reviewer-effect', 'helped');
  await page.type('#note', note);
  assert.match(await page.$eval('#case-title', el => el.textContent), /0\/2 decided/);
  await click('#export');
  assert.match(await page.$eval('#status', el => el.textContent), /Complete final support/);
  await page.select('#escalation', 'necessary');
  assert.match(await page.$eval('#case-title', el => el.textContent), /1\/2 decided/);
  await page.select('#escalation', '');
  assert.match(await page.$eval('#case-title', el => el.textContent), /0\/2 decided/);
  await page.select('#escalation', 'necessary');
  await page.focus('#note');
  await page.keyboard.press('ArrowRight');
  assert.match(await page.$eval('#case-title', el => el.textContent), /sample-renewal-refund/);
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.press('ArrowRight');
  assert.match(await page.$eval('#case-title', el => el.textContent), /fresh/);
  assert.equal(await page.$eval('#review-judgments', el => el.hidden), true);
  assert.equal(await page.$eval('#reviewer-effect-judgment', el => el.hidden), true);
  await page.keyboard.press('ArrowRight');
  assert.match(await page.$eval('#case-title', el => el.textContent), /fresh/);
  await page.keyboard.press('ArrowLeft');
  assert.equal(await page.$eval('#initial-claims', el => el.value), 'unsupported');
  assert.equal(await page.$eval('#claims', el => el.value), 'supported');
  assert.equal(await page.$eval('#reviewer-effect', el => el.value), 'helped');
  assert.equal(await page.$eval('#note', el => el.value), note);
  const client = await page.createCDPSession();
  await client.send('Browser.setDownloadBehavior', {behavior: 'allow', downloadPath: directory});
  await click('#export');
  let downloaded;
  for (let attempt = 0; attempt < 40; attempt++) {
    const files = await fs.readdir(directory);
    downloaded = files.find(file => /^review-decisions-.*\.jsonl$/.test(file));
    if (downloaded) break;
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  assert.ok(downloaded, 'Export must download a JSONL file');
  const exported = await fs.readFile(`${directory}/${downloaded}`, 'utf8');
  assert.equal(JSON.parse(exported).note, note);
  await page.evaluate(() => importJsonl(''));
  assert.match(await page.$eval('#case-title', el => el.textContent), /0\/2 decided/);
  assert.equal(await page.$eval('#claims', el => el.value), '');
  await (await page.$('#import-file')).uploadFile(`${directory}/${downloaded}`);
  await page.waitForFunction(() => document.querySelector('#status').textContent.startsWith('Imported 1'));
  assert.match(await page.$eval('#case-title', el => el.textContent), /1\/2 decided/);
  assert.equal(await page.$eval('#initial-claims', el => el.value), 'unsupported');
  assert.equal(await page.$eval('#claims', el => el.value), 'supported');
  assert.equal(await page.$eval('#escalation', el => el.value), 'necessary');
  assert.equal(await page.$eval('#reviewer-effect', el => el.value), 'helped');
  assert.equal(await page.$eval('#note', el => el.value), note);
  const bad = JSON.parse(exported);
  bad.artifact_sha256 = '0'.repeat(64);
  const mismatch = await page.evaluate(source => {
    try { importJsonl(source); return ''; } catch (error) { return error.message; }
  }, JSON.stringify(bad));
  assert.match(mismatch, /SHA-256 mismatch/);
  assert.equal(await page.$eval('#note', el => el.value), note);
  const row = JSON.parse(exported);
  for (const invalid of [null, [], {...row, case_id: 'absent'}, {...row, claims_supported: ''},
    {...row, escalation_necessary: true}, {...row, initial_claims_supported: 'wrong'},
    {...row, reviewer_effect: 'good'}, {...row, note: null}, {...row, passed: true}]) {
    assert.ok(await page.evaluate(source => {
      try { importJsonl(source); return ''; } catch (error) { return error.message; }
    }, JSON.stringify(invalid)), 'Malformed imports must be rejected');
  }
  assert.ok(await page.evaluate(source => {
    try { importJsonl(source + source); return ''; } catch (error) { return error.message; }
  }, exported), 'Duplicate decisions must be rejected');
  assert.equal(await page.$eval('#note', el => el.value), note);
  await page.type('#note', ' unsaved');
  assert.match(await page.evaluate(source => {
    try { importJsonl(source); return ''; } catch (error) { return error.message; }
  }, exported), /Export your edits/);
  assert.deepEqual(remote, [], 'The sheet must render without network requests');
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
