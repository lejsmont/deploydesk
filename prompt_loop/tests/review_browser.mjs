// Check repeated answers through the real review page without a network connection.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const requireSkill = createRequire(new URL('../../dev/skills/mermaid-c4/package.json', import.meta.url));
const puppeteer = requireSkill('puppeteer');
const [sheet, exported] = process.argv.slice(2);
const options = {args: ['--no-sandbox', '--disable-setuid-sandbox']};
if (process.env.CHROME_PATH) options.executablePath = process.env.CHROME_PATH;
const browser = await puppeteer.launch(options);
try {
  const page = await browser.newPage();
  await page.setOfflineMode(true);
  await page.goto(pathToFileURL(sheet).href);
  assert.match(await page.$eval('#answer-evidence', el => el.textContent), /"escalation_direction": "missed"/);
  await page.select('#claims', 'unsupported');
  await page.select('#escalation', 'necessary');
  await page.evaluate(() => navigate(1));
  assert.match(await page.$eval('#case-title', el => el.textContent), /1\/2 decided/);
  assert.equal(await page.$eval('#claims', el => el.value), '');
  assert.match(await page.$eval('#answer-evidence', el => el.textContent), /"escalation_direction": "none"/);
  await page.select('#claims', 'supported');
  await page.select('#escalation', 'unnecessary');
  const source = await page.evaluate(() => exportJsonl());
  await fs.writeFile(exported, source);
  const session = await page.createCDPSession();
  await session.send('Browser.setDownloadBehavior', {behavior: 'allow', downloadPath: path.dirname(exported)});
  // why: A mouse click avoids the download hang seen with programmatic clicks on this page.
  const box = await (await page.$('#export')).boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await page.evaluate(() => importJsonl(''));
  await page.evaluate(text => importJsonl(text), source);
  assert.match(await page.$eval('#case-title', el => el.textContent), /2\/2 decided/);
  await page.evaluate(() => navigate(-1));
  assert.equal(await page.$eval('#claims', el => el.value), 'unsupported');
  assert.equal(await page.$eval('#escalation', el => el.value), 'necessary');
  await page.evaluate(() => navigate(1));
  assert.equal(await page.$eval('#claims', el => el.value), 'supported');
  assert.equal(await page.$eval('#escalation', el => el.value), 'unnecessary');
} finally {
  await browser.close();
}
