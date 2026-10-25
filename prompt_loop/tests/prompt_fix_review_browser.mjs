// Check page 2's immediate saves and a return visit in Chrome.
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
  await page.type('textarea', 'This instruction is too broad.');
  await page.click('input[value="false"]');
  await page.waitForFunction(() => document.querySelector('.save-status').textContent === 'Saved.');
  await page.waitForFunction(() => !document.querySelector('textarea').disabled);
  await page.$eval('textarea', el => { el.value = 'Reason sent with the next choice.'; });
  await page.focus('textarea');
  await page.click('input[value="true"]');
  await page.waitForFunction(() => !document.querySelector('textarea').disabled);
  await page.reload();
  assert.equal(await page.$eval('input[value="true"]', el => el.checked), true);
  assert.equal(await page.$eval('textarea', el => el.value), 'Reason sent with the next choice.');
  await page.click('input[value="false"]');
  await page.waitForFunction(() => !document.querySelector('textarea').disabled);
  await page.$eval('textarea', el => { el.value = 'A revised reason after choosing.'; });
  await page.focus('textarea');
  const reasonSaved = page.waitForResponse(response => response.url().endsWith('/fix') &&
    JSON.parse(response.request().postData()).reason === 'A revised reason after choosing.');
  await page.click('h1');
  assert.equal((await reasonSaved).status(), 200);
  await page.waitForFunction(() => document.querySelector('.save-status').textContent === 'Saved.');
  await page.waitForFunction(() => !document.querySelector('textarea').disabled);
  await page.waitForFunction(() => document.querySelector('#progress').textContent.includes('Decided: 1 of 1.'));
  await page.close();
  page = await browser.newPage();
  await page.goto(address);
  assert.equal(await page.$eval('input[value="false"]', el => el.checked), true);
  assert.equal(await page.$eval('textarea', el => el.value), 'A revised reason after choosing.');
  assert.equal(await page.$$eval('input:checked', els => els.length), 1);
  await page.click('a[href$="/test-token/"]');
  assert.equal(await page.$$eval('input:disabled', els => els.length), 4);
  assert.equal(await page.$$eval('input:checked', els => els.length), 0);
} finally {
  await browser.close();
}
