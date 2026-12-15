/** Check the live status through the Worker's home page and the browser's own policy. */

import {withPolicy} from "./browser.mjs";

const OFF = "The gateway did not report live mode on";

const status = withPolicy(async page => {
  const result = await page.evaluate(async () => {
    const response = await fetch("/live/status");
    return {ok: response.ok, live: (await response.json()).live};
  });
  return result.ok && result.live === true ? [] : [OFF];
});

/** Prove the status check reports a successful reply that says live mode is off. */
export async function proveLive(browser, url, withPage) {
  const problems = await withPage(browser, url, {}, async (page, seen) => {
    await page.setRequestInterception(true);
    page.on("request", request => request.url() === new URL("/live/status", url).href
      ? request.respond({contentType: "application/json", body: '{"live":false}'})
      : request.continue());
    return status(page, seen);
  });
  if (problems.length !== 1 || problems[0] !== OFF) {
    throw new Error(`The planted live status failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
  }
  console.log(`The planted live status failed as expected: ${OFF}.`);
}

/** Visit the real Worker and return whether the status or policy check found any problems. */
export async function checkLive(browser, url, withPage) {
  const problems = await withPage(browser, url, {}, status);
  if (problems.length) console.error(`Live status: ${problems.join(" | ")}`);
  else console.log("Live status and browser policy passed.");
  return problems.length > 0;
}
