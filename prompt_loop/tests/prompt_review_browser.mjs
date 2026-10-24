// Check choices through the local server in a real browser, including a closed page.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';

const requireSkill = createRequire(new URL('../../dev/skills/mermaid-c4/package.json', import.meta.url));
const puppeteer = requireSkill('puppeteer');
const options = {args: ['--no-sandbox', '--disable-setuid-sandbox']};
if (process.env.CHROME_PATH) options.executablePath = process.env.CHROME_PATH;
const browser = await puppeteer.launch(options);
try {
  const address = process.argv[2];
  let page = await browser.newPage();
  await page.goto(address);
  assert.equal(await page.$$eval('input:checked', els => els.length), 0);
  await page.click('#failure-0 input[value="false"]');
  await page.waitForFunction(() => document.querySelector('#failure-0 .save-status').textContent === 'Saved.');
  await page.waitForFunction(() => document.querySelector('#progress').textContent.includes('Answered: 1 of 2.'));
  assert.match(await page.$eval('#progress', el => el.textContent), /Answered: 1 of 2\./);
  await page.close();
  page = await browser.newPage();
  await page.goto(address);
  assert.equal(await page.$eval('#failure-0 input[value="false"]', el => el.checked), true);
  assert.equal(await page.$$eval('#failure-1 input:checked', els => els.length), 0);
  // why: Counts can fail to refresh after the history write succeeds.
  let mode = 'count-fail';
  await page.setRequestInterception(true);
  page.on('request', request => {
    if (request.url().endsWith('/choice') && mode === 'refuse') {
      request.respond({status: 400, contentType: 'application/json', body: JSON.stringify({error: 'Choose yes or no.'})});
    } else if (request.url().endsWith('/choice') && mode === 'offline') {
      request.abort();
    } else if (request.url().endsWith('/choice') && mode === 'not-json') {
      request.respond({status: 404, contentType: 'text/plain', body: 'Not found.'});
    } else if (request.method() === 'GET' && mode === 'count-fail') {
      request.abort();
    } else request.continue();
  });
  await page.click('#failure-0 input[value="true"]');
  await page.waitForFunction(() => [...document.querySelectorAll('#failure-0 input')].every(el => !el.disabled));
  assert.equal(await page.$eval('#failure-0 .save-status', el => el.textContent), 'Saved.');
  mode = 'normal';
  await page.click('#failure-0 input[value="false"]');
  await page.waitForFunction(() => [...document.querySelectorAll('#failure-0 input')].every(el => !el.disabled));
  mode = 'refuse';
  await page.click('#failure-0 input[value="true"]');
  await page.waitForFunction(() => document.querySelector('#failure-0 .save-status').textContent === 'Not saved: Choose yes or no.');
  assert.equal(await page.$eval('#failure-0 input[value="false"]', el => el.checked), true);
  mode = process.argv[3];
  await page.click('#failure-0 input[value="true"]');
  await page.waitForFunction(() => [...document.querySelectorAll('#failure-0 input')].every(el => !el.disabled));
  assert.equal(await page.$eval('#failure-0 .save-status', el => el.textContent),
    "Not saved: the server isn't answering at this address. Run make loop-review again, and open the address it prints.");
  assert.equal(await page.$eval('#failure-0 input[value="false"]', el => el.checked), true);
} finally {
  await browser.close();
}
