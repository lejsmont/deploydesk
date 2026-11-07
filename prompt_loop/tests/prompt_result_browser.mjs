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
  if (choice === 'against-verdict') {
    const summary = await page.$eval('#retest-summary', el => el.textContent);
    for (const line of [
      'Verdict: failed. Rule 2 broke.',
      'Rule 1 held: yes.', 'Rule 2 held: no.', 'Rule 3 held: yes.',
      'Target questions fixed: 1 of 1. Questions: fresh_14.',
      'Target questions not reproduced: none.',
      'Held-out questions that started failing: fresh_07.',
      'Frozen 53 eval questions that started failing: none.',
      'Frozen 53 eval questions that started passing: ans_plan_features.',
      'Answers whose first reply was cut off, without the prompt edit: 2. With the prompt edit: 3.',
      'Answers cut off twice, without the prompt edit: 1. With the prompt edit: 0.',
      'Answers whose first reply was cut off, without the prompt edit: 4. With the prompt edit: 1.',
      'Answers cut off twice, without the prompt edit: 2. With the prompt edit: 1.',
      'When the answer model reaches its reply limit, DeployDesk asks once more with a larger limit.',
      "If that reply is also cut off, DeployDesk's code hands off the question.",
      'The three rules do not read these counts.',
      'Cost of this retest: $0.875.'
    ]) assert.ok(summary.includes(line), `Summary is missing: ${line}`);
    assert.ok(await page.$eval('#retest-summary', el => !!(el.compareDocumentPosition(document.querySelector('h2')) & Node.DOCUMENT_POSITION_CONTAINED_BY)));
    assert.equal(await page.$eval('#against-verdict-warning', el => el.hidden), true);
    await page.click('input[value="accept"]');
    assert.equal(await page.$eval('#against-verdict-warning', el => el.hidden), false);
    const warning = await page.$eval('#against-verdict-warning', el => el.textContent);
    assert.ok(warning.includes('Rule 2: a held-out question started failing: fresh_07.'));
    assert.ok(warning.includes('Reject is suggested.'));
    await page.click('#save');
    await page.waitForFunction(() => document.querySelector('#status').textContent === 'Confirm the warning to accept against the verdict.');
    await page.click('#confirm-against-verdict');
    await page.click('#save');
    await page.waitForFunction(() => document.querySelector('#status').textContent === 'Write a reason to accept against the verdict.');
    await page.type('textarea', 'The fixes outweigh the failure.');
    await page.click('#confirm-against-verdict');
    await page.click('#save');
    await page.waitForFunction(() => document.querySelector('#status').textContent === 'Confirm the warning to accept against the verdict.');
    await page.click('#confirm-against-verdict');
    await page.click('#save');
    await page.waitForFunction(() => document.querySelector('#commands').textContent.includes('git commit'));
    assert.equal(await page.$eval('#status', el => el.textContent), 'Saved.');
    await page.reload();
    assert.ok(await page.$eval('main', el => el.textContent.includes('A decision is already saved for this retest.')));
  } else {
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
    assert.equal(await page.$$eval('input[type="radio"]:disabled', els => els.length), choice === 'keep' ? 3 : 2);
    await page.close();
    page = await browser.newPage();
    await page.goto(address);
    assert.ok(await page.$eval('main', el => el.textContent.includes('A decision is already saved for this retest.')));
    assert.equal(await page.$$eval('input', els => els.length), 0);
  }
} finally {
  await browser.close();
}
