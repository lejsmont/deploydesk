// Check page 3's blank choices, checked save, and a return visit in Chrome.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const requireSkill = createRequire(new URL('../../dev/skills/mermaid-c4/package.json', import.meta.url));
const puppeteer = requireSkill('puppeteer');
const options = {args: ['--no-sandbox', '--disable-setuid-sandbox']};
if (process.env.CHROME_PATH) options.executablePath = process.env.CHROME_PATH;
const browser = await puppeteer.launch(options);
try {
  const address = process.argv[2];
  const choice = process.argv[3] || "reject";
  let page = await browser.newPage();
  await page.goto(address);
  assert.equal(await page.$$eval('input:checked', els => els.length), 0);
  await page.click('#save');
  assert.equal(await page.$eval('#status', el => el.textContent), 'Choose one of the choices this page offers.');
  await page.type('textarea', 'Please narrow the edit.');
  await page.click(`input[value="${choice}"]`);
  assert.equal(await page.$eval('#status', el => el.textContent), 'Choose one of the choices this page offers.');
  await page.click('#save');
  await page.waitForFunction(() => document.querySelector('#commands').textContent.includes('git commit'));
  assert.equal(await page.$eval('#status', el => el.textContent), choice === 'accept'
    ? 'Saved.' : 'Saved. The prompt file and the snapshots are back as they were.');
  assert.ok(await page.$eval('#commands', el => el.textContent.includes('git commit')));
  assert.equal(await page.$$eval('input:disabled', els => els.length), 2);
  await page.close();
  page = await browser.newPage();
  await page.goto(address);
  assert.ok(await page.$eval('main', el => el.textContent.includes('A decision is already saved for this retest.')));
  assert.equal(await page.$$eval('input', els => els.length), 0);
} finally {
  await browser.close();
}
