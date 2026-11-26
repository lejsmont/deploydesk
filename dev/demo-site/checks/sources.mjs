/**
 * The browser checks of the Policies page and the Account records page, where a visitor
 * checks an answer against its sources:
 * - each link the home page makes to a chunk or a record lands on that chunk or record;
 * - the Policies page's counts are the counts in manifest.json;
 * - every document, chunk and record has one address, and shows what the data files hold.
 *
 * Each check returns a list of problems, and an empty list means it passed. `proveSources`
 * first shows that each check fails on a page planted to break it. `checkSources` then runs
 * them on the site.
 *
 * The checks read what a page must show from the files in site/data/, never from the
 * page's own code. They take two things from site/js/words.js: the function that turns a
 * field's name into words, and the days after which a record is out of date.
 */
import {readFile} from "node:fs/promises";

import {MAX_RECORD_AGE_DAYS, RECORD_WORDS, keyWords} from "../../../site/js/words.js";
import {accessibility, withPolicy} from "./browser.mjs";
import {offeredBy, ready} from "./home.mjs";

const DATA = new URL("../../../site/data/", import.meta.url);
const PAGE = "[data-source-page]";
const POLICIES = "/policies/";
const RECORDS = "/account-records/";
// The two kinds of record that the home page links to. An address starts with the kind, as
// in subscription-<customer id>. Each kind names its file in fixtures.json, and the field
// that holds a record's id.
const LOOKED_UP = {
  subscription: {file: "subscriptions.json", idField: "customer_id"},
  invoice: {file: "invoices.json", idField: "invoice_id"},
};
// The folder of records that tests use for a look-up that stops on an out-of-date record.
// The page says of each one how many days older it is than the newest record in its file.
const OUT_OF_DATE = "tool-failures/stale/";
const MS_IN_A_DAY = 24 * 60 * 60 * 1000;
const MODES = ["light", "dark"];

/** Return what site/data/ holds: {policies, fixtures, manifest}. */
export async function readData() {
  const read = async name => JSON.parse(await readFile(new URL(name, DATA), "utf8"));
  return {policies: await read("policies.json"), fixtures: await read("fixtures.json"), manifest: await read("manifest.json")};
}

/**
 * Return the text a page must show for a value from a data file: a string as it is, and
 * anything else as its JSON text, indented by two spaces.
 * why: the check states this itself, without site/js/text.js, so the two can be compared.
 */
const shown = value => typeof value === "string" ? value : JSON.stringify(value, null, 2);

/** Return what a page must show for a record: each field's name in words, and its value. */
const recordShown = record => ({names: Object.keys(record).map(keyWords), values: Object.values(record).map(shown)});

/**
 * Return what the address of a link names in the data files, or null when it names nothing.
 * `href` is a link's address, such as /policies/#<chunk id>. `data` comes from `readData`.
 *
 * Returns {chunk} for a chunk's id on the Policies page, {policy} for a document's id
 * there, and {record} for subscription-<customer id> or invoice-<invoice id> on the
 * Account records page.
 */
export function namedBy(href, {policies, fixtures}) {
  const address = new URL(href, "http://site.invalid");
  const id = decodeURIComponent(address.hash.slice(1));
  if (address.pathname === POLICIES) {
    const chunk = policies.flatMap(policy => policy.chunks).find(held => held.id === id);
    const policy = policies.find(held => held.id === id);
    return chunk ? {chunk} : policy ? {policy} : null;
  }
  if (address.pathname !== RECORDS) return null;
  const [, start, recordId] = /^([a-z]+)-(.+)$/.exec(id) ?? [];
  const kind = LOOKED_UP[start];
  const record = kind && fixtures[kind.file]?.find(held => held[kind.idField] === recordId);
  return record ? {record} : null;
}

/**
 * Wait until the page on show has filled itself from its data files. Throws an Error that
 * quotes the page when its data couldn't load.
 */
async function filled(page) {
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.pageState, {}, PAGE);
  const shows = await page.$eval(PAGE, element => ({state: element.dataset.pageState, text: element.textContent.trim().slice(0, 200)}));
  if (shows.state !== "ready") throw new Error(`The page couldn't fill itself at ${page.url()}: "${shows.text}"`);
}

/**
 * Check the place that the page's address names, on a page that has just loaded.
 *
 * `wanted` says what the place must hold, as `namedBy` returns it. The check reports a
 * problem when:
 * - no element has the address;
 * - the element's top isn't in the window, below the menu that stays in view;
 * - the element isn't marked: it is painted as another element of its kind is;
 * - it doesn't hold the chunk's words and summary line, the document's title, or the
 *   record's field names and values, as the data files have them;
 * - a value made an element, as it would if the page read it as markup;
 * - the mark stays after the visitor follows another link on the page. The check follows
 *   the skip link, which every page has.
 * `whileMarked` is a check to run while the place is marked. Its problems are added.
 */
export async function landed(page, wanted, whileMarked = async () => []) {
  await filled(page);
  const address = decodeURIComponent(new URL(page.url()).hash);
  /**
   * Read the place that the address named when the page loaded, or return null when no
   * element has that address.
   * why: the place is found by the address the check began with. Once the check follows
   * another link, the page's own address names another element.
   */
  const read = () => page.evaluate(id => {
    const target = document.getElementById(id);
    if (!target) return null;
    // What sets an element apart to the eye: its outline, its edge, its shadow and its colours.
    const painted = element => ["outlineStyle", "outlineWidth", "outlineColor", "borderTopWidth", "borderTopColor",
      "boxShadow", "backgroundColor", "color"].map(name => getComputedStyle(element)[name]).join(" ");
    // An element and its name, which is its first child, are painted together.
    const paint = element => [element, element.firstElementChild].filter(Boolean).map(painted).join(" | ");
    // Another place of the same kind, which the address doesn't name.
    // why: places are told apart by the page's marks, never by their classes, because a
    // page may mark the place it lands on with a class.
    const kind = ["data-chunk", "data-document", "data-record"].find(mark => target.hasAttribute(mark));
    const other = kind ? [...document.querySelectorAll(`[${kind}]`)].find(element => element !== target) : null;
    const texts = selector => [...target.querySelectorAll(selector)].map(element => element.textContent);
    return {
      top: Math.round(target.getBoundingClientRect().top),
      menuBottom: Math.round(document.querySelector("body > header")?.getBoundingClientRect().bottom ?? 0),
      windowHeight: innerHeight,
      paint: paint(target),
      otherPaint: other ? paint(other) : null,
      words: texts("[data-policy-words]"),
      summaries: texts("[data-summary-line]"),
      title: target.querySelector(":scope > h2")?.textContent ?? null,
      names: texts(":scope > dl > dt"),
      values: texts(":scope > dl > dd"),
      made: target.querySelectorAll("[data-policy-words] *, [data-summary-line] *, :scope > dl > dd *").length,
      blocked: window.sitePolicyErrors ?? [],
    };
  }, address.slice(1));
  const found = await read();
  if (!found) return [`No element has the address ${address}`];
  const problems = [...found.blocked];
  if (found.top < found.menuBottom - 1 || found.top >= found.windowHeight) {
    problems.push(`Not brought into view: ${address}. Its top is at ${found.top} px, and the window shows ${found.menuBottom} to ${found.windowHeight} px`);
  }
  if (found.otherPaint === null) problems.push(`No other chunk, document or record to tell a mark by: ${address}`);
  else if (found.paint === found.otherPaint) problems.push(`Not marked: ${address}`);
  const same = (first, second) => JSON.stringify(first) === JSON.stringify(second);
  if (wanted.chunk) {
    if (!same(found.words, [wanted.chunk.text])) problems.push(`Doesn't hold the chunk's words as policies.json has them: ${address}`);
    if (!same(found.summaries, [wanted.chunk.summary])) problems.push(`Doesn't hold the chunk's summary line as policies.json has it: ${address}`);
  } else if (wanted.policy) {
    if (found.title !== wanted.policy.title) problems.push(`Doesn't hold the document's title as policies.json has it: ${address}`);
  } else {
    const {names, values} = recordShown(wanted.record);
    if (!same(found.names, names) || !same(found.values, values)) {
      problems.push(`Doesn't hold the record's field names and values as fixtures.json has them: ${address}`);
    }
  }
  if (found.made) problems.push(`A value made an element: ${address}`);
  problems.push(...await whileMarked());
  await page.focus("a.skip-link");
  await page.keyboard.press("Enter");
  const later = await read();
  if (later && later.otherPaint !== null && later.paint !== later.otherPaint) {
    problems.push(`The mark stayed after another link was followed: ${address}`);
  }
  return problems;
}

/**
 * Follow a link as a visitor does, from another page: load the address `url` afresh, then
 * check its place with `landed`.
 * why: the page fills itself after the browser has looked for the address's place. A visit
 * that only changed the #part of a page already on show would skip that.
 */
export async function lands(page, url, wanted, whileMarked) {
  await page.goto("about:blank");
  await page.goto(url, {waitUntil: "load"});
  return landed(page, wanted, whileMarked);
}

/**
 * Follow every link that the home page makes to a chunk or a record, for the question on
 * the page: in every step panel, the answer, its sources and the answer key.
 *
 * `page` shows the home page. `followed` is a Map from each address already followed to its
 * problems, so an address that several links or questions share is loaded once.
 * Returns {problems, links, places}: how many links the page makes, and to how many places.
 */
export async function follows(page, data, followed) {
  await ready(page);
  const home = page.url();
  const links = await page.$$eval("main a[href]", (anchors, pages) => anchors.map(anchor => anchor.getAttribute("href"))
    .filter(href => pages.some(start => href.startsWith(start))), [POLICIES, RECORDS]);
  const problems = [];
  for (const href of new Set(links)) {
    if (!followed.has(href)) {
      const wanted = namedBy(href, data);
      followed.set(href, wanted ? await lands(page, new URL(href, home).href, wanted)
        : [`A link names no chunk and no record in the data files: ${href}`]);
    }
    problems.push(...followed.get(href));
  }
  return {problems, links: links.length, places: new Set(links).size};
}

/** Return a problem for each address that more than one element on the page has. */
const repeats = ids => [...new Set(ids.filter((id, index) => ids.indexOf(id) !== index))].map(id => `An address repeats: ${id}`);

/**
 * Compare the Policies page's counts with manifest.json: the documents and the chunks
 * counted from the page, the two numbers the page says, and the links in its list of
 * documents. Returns {problems, documents, chunks}.
 */
export async function counts(page, manifest) {
  await filled(page);
  const on = await page.evaluate(() => {
    const said = mark => Number(document.querySelector(`[${mark}]`)?.textContent.replaceAll(",", ""));
    const sections = [...document.querySelectorAll("[data-document]")];
    return {
      documents: sections.length,
      chunks: document.querySelectorAll("[data-chunk]").length,
      saidDocuments: said("data-documents-count"),
      saidChunks: said("data-chunks-count"),
      // The sections that the list of documents links to.
      listed: sections.filter(section => [...document.querySelectorAll("[data-document-list] a")]
        .some(link => decodeURIComponent(link.hash.slice(1)) === section.id)).length,
    };
  });
  const problems = [];
  for (const [name, counted, said, inManifest] of [
    ["Documents", on.documents, on.saidDocuments, manifest.policy_documents],
    ["Chunks", on.chunks, on.saidChunks, manifest.chunks],
  ]) {
    if (counted !== inManifest) problems.push(`${name} on the page: ${counted}. In manifest.json: ${inManifest}`);
    if (said !== counted) problems.push(`The page says ${name}: ${said}. On the page: ${counted}`);
  }
  if (on.listed !== on.documents) problems.push(`Documents that the list links to: ${on.listed}. On the page: ${on.documents}`);
  return {problems, documents: on.documents, chunks: on.chunks};
}

/**
 * Compare the Policies page with policies.json. Every document and every chunk must have
 * one address, its own id, and no address may repeat. The documents and each one's chunks
 * must be in the file's order. Each document must show its title, and each chunk its words
 * and its summary line, as the file has them. Returns {problems, addresses}.
 */
export async function policyAddresses(page, policies) {
  await filled(page);
  const on = await page.evaluate(() => {
    const texts = (root, selector) => [...root.querySelectorAll(selector)].map(element => element.textContent);
    return {
      ids: [...document.querySelectorAll("[id]")].map(element => element.id),
      documents: [...document.querySelectorAll("[data-document]")].map(section => ({
        id: section.id,
        title: section.querySelector(":scope > h2")?.textContent ?? null,
        chunks: [...section.querySelectorAll("[data-chunk]")].map(chunk => chunk.id),
      })),
      chunks: [...document.querySelectorAll("[data-chunk]")].map(chunk => ({
        id: chunk.id,
        words: texts(chunk, "[data-policy-words]"),
        summaries: texts(chunk, "[data-summary-line]"),
        made: chunk.querySelectorAll("[data-policy-words] *, [data-summary-line] *").length,
      })),
    };
  });
  const same = (first, second) => JSON.stringify(first) === JSON.stringify(second);
  const problems = repeats(on.ids);
  /** Report the first place where a list of ids on the page differs from the file's list. */
  const inOrder = (what, onPage, inFile) => {
    if (same(onPage, inFile)) return;
    let place = 0;
    while (onPage[place] === inFile[place]) place += 1;
    problems.push(`${what} on the page differ from policies.json at place ${place + 1}: `
      + `${onPage[place] ?? "none"}, not ${inFile[place] ?? "none"}`);
  };
  inOrder("Documents", on.documents.map(section => section.id), policies.map(policy => policy.id));
  for (const policy of policies) {
    const section = on.documents.find(held => held.id === policy.id);
    if (!section) continue;
    if (section.title !== policy.title) problems.push(`A document doesn't show its title as policies.json has it: ${policy.id}`);
    inOrder(`Chunks of ${policy.id}`, section.chunks, policy.chunks.map(chunk => chunk.id));
    for (const chunk of policy.chunks) {
      const held = on.chunks.filter(box => box.id === chunk.id);
      if (held.length !== 1) continue;
      if (!same(held[0].words, [chunk.text])) problems.push(`A chunk doesn't show its words as policies.json has them: ${chunk.id}`);
      if (!same(held[0].summaries, [chunk.summary])) problems.push(`A chunk doesn't show its summary line as policies.json has it: ${chunk.id}`);
      if (held[0].made) problems.push(`A value made an element: ${chunk.id}`);
    }
  }
  return {problems, addresses: on.documents.length + on.chunks.length};
}

/**
 * Compare the Account records page with fixtures.json. Every record in every file, and the
 * ticket template, must be on the page once, with its field names and values as the file
 * has them. Each must have an address, and no address may repeat. A subscription or an
 * invoice that a look-up reads must have the address the home page links to.
 *
 * Under each record that tests use for an out-of-date look-up, the page must say how many
 * days older it is than the newest record in its file, and whether that is more than the
 * days in site/js/words.js. The page must name that number, and no other record may carry
 * such a line. Returns {problems, records}.
 */
export async function recordAddresses(page, fixtures) {
  await filled(page);
  const on = await page.evaluate(() => {
    const texts = (root, selector) => [...root.querySelectorAll(selector)].map(element => element.textContent);
    return {
      ids: [...document.querySelectorAll("[id]")].map(element => element.id),
      rule: document.querySelector("[data-out-of-date-rule]")?.textContent ?? "",
      records: [...document.querySelectorAll("[data-record]")].map(record => ({
        id: record.id,
        names: texts(record, ":scope > dl > dt"),
        values: texts(record, ":scope > dl > dd"),
        made: record.querySelectorAll(":scope > dl > dd *").length,
        age: record.querySelector("[data-days-older]")
          ? [...texts(record, "[data-days-older]"), ...texts(record, "[data-age-verdict]")] : null,
      })),
    };
  });
  const problems = repeats(on.ids);
  if (!new RegExp(`\\b${MAX_RECORD_AGE_DAYS}\\b`).test(on.rule)) {
    problems.push(`The page doesn't name the days after which a record is out of date: ${MAX_RECORD_AGE_DAYS}`);
  }
  // What the page must show for each record: its fields, its age line if it has one, where
  // it is in fixtures.json, and its address if the home page links to it.
  const wanted = [];
  for (const [file, held] of Object.entries(fixtures)) {
    const records = Array.isArray(held) ? held : [held];
    const kind = Object.entries(LOOKED_UP).find(([, looked]) => looked.file === file);
    const newest = Math.max(...records.map(record => Date.parse(record.as_of)));
    records.forEach((record, index) => {
      const days = (newest - Date.parse(record.as_of)) / MS_IN_A_DAY;
      wanted.push({
        fields: JSON.stringify(recordShown(record)),
        age: file.startsWith(OUT_OF_DATE)
          ? [String(days), days > MAX_RECORD_AGE_DAYS ? RECORD_WORDS.isOutOfDate : RECORD_WORDS.notOutOfDate] : null,
        where: Array.isArray(held) ? `${file}, record ${index + 1}` : file,
        address: kind ? `${kind[0]}-${record[kind[1].idField]}` : null,
      });
    });
  }
  const unseen = [...wanted];
  for (const record of on.records) {
    const name = record.id || "a record with no address";
    if (!record.id) problems.push("A record on the page has no address");
    if (record.made) problems.push(`A value made an element: ${name}`);
    const fields = JSON.stringify({names: record.names, values: record.values});
    const matches = unseen.filter(held => held.fields === fields);
    // Two records can hold the same fields, so the one with this record's age line is taken first.
    const match = matches.find(held => JSON.stringify(held.age) === JSON.stringify(record.age)) ?? matches[0];
    if (!match) {
      problems.push(`A record on the page isn't in fixtures.json as shown, or is on the page twice: ${name}`);
      continue;
    }
    unseen.splice(unseen.indexOf(match), 1);
    if (JSON.stringify(match.age) !== JSON.stringify(record.age)) {
      const said = age => age ? age.join(". ") : "no such line";
      problems.push(`Days older than the newest record in its file, for ${name}: "${said(record.age)}". From the dates in ${match.where}: "${said(match.age)}"`);
    }
    if (match.address && match.address !== record.id) {
      problems.push(`The record in ${match.where} has the address ${name}, not ${match.address}, which the home page links to`);
    }
  }
  problems.push(...unseen.map(held => `A record in fixtures.json isn't on the page as stored: ${held.where}`));
  return {problems, records: on.records.length};
}

/**
 * Check, without a browser, what `namedBy` makes of an address. Throws an Error on the
 * first address it gets wrong.
 */
function proveNamedBy(data) {
  const insist = (condition, message) => {
    if (!condition) throw new Error(`The check's reading of an address: ${message}`);
  };
  const policy = data.policies[0], chunk = policy.chunks[0];
  const subscription = data.fixtures[LOOKED_UP.subscription.file][0], invoice = data.fixtures[LOOKED_UP.invoice.file][0];
  insist(namedBy(`${POLICIES}#${encodeURI(chunk.id)}`, data)?.chunk === chunk, "a chunk's id names that chunk");
  insist(namedBy(`${POLICIES}#${encodeURI(policy.id)}`, data)?.policy === policy, "a document's id names that document");
  insist(namedBy(`${RECORDS}#subscription-${subscription.customer_id}`, data)?.record === subscription, "a customer's id names their subscription");
  insist(namedBy(`${RECORDS}#invoice-${invoice.invoice_id}`, data)?.record === invoice, "an invoice's id names that invoice");
  insist(namedBy(`${POLICIES}#subscription-${subscription.customer_id}`, data) === null, "a record's address names nothing on the Policies page");
  insist(namedBy(`${RECORDS}#invoice-${subscription.customer_id}`, data) === null, "a customer's id names no invoice");
  insist(namedBy(`${POLICIES}#no-such-chunk`, data) === null && namedBy(POLICIES, data) === null, "an unknown id, or none, names nothing");
  insist(namedBy(`/steps/search/#${encodeURI(chunk.id)}`, data) === null, "an address on another page names nothing");
  console.log("Reading of an address: passed. Addresses that name nothing refused: 5.");
}

/**
 * Show that each check above fails on its plant, and throw an Error if one passes.
 *
 * `withPage(browser, url, settings, check)` opens a page and runs `check(page, seen)`, and
 * `expectFailure` throws unless the plant's problems start with the expected words. Both
 * come from check.mjs.
 */
export async function proveSources(browser, base, withPage, expectFailure) {
  const data = await readData();
  proveNamedBy(data);
  const [policy] = data.policies, [chunk] = policy.chunks;
  const wanted = {chunk}, place = `#${encodeURI(chunk.id)}`;
  // The landing plants: a chunk that arrives late and is never landed on, a mark that
  // stays, and words inside an element that the script made.
  await expectFailure(browser, base, "landing", withPolicy(page => landed(page, wanted)),
    ["Not brought into view:", "Not marked:", "Doesn't hold the chunk's words", "Doesn't hold the chunk's summary line"], {}, place);
  for (const [variant, problem] of [["stuck", "The mark stayed after another link was followed:"], ["element", "A value made an element:"]]) {
    const problems = await withPage(browser, `${base}/__plants__/landing.html?${variant}${place}`, {}, withPolicy(page => landed(page, wanted)));
    if (problems.length !== 1 || !problems[0].startsWith(problem)) {
      throw new Error(`Plant landing.html?${variant} passed or failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
    }
    console.log(`Plant landing.html?${variant} failed as expected: ${problems.join(" | ")}`);
  }
  /**
   * Run `check` on one of the site's pages, after `plant` has changed the page in the
   * browser. Throw an Error unless a problem starts with each of the `expected` words.
   */
  async function expectOnSite(name, address, plant, check, expected) {
    const problems = await withPage(browser, `${base}${address}`, {}, withPolicy(async page => {
      await filled(page);
      await page.evaluate(plant);
      const result = await check(page);
      return Array.isArray(result) ? result : result.problems;
    }));
    if (!expected.every(start => problems.some(problem => problem.startsWith(start)))) {
      throw new Error(`${name} passed or failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
    }
    console.log(`${name} failed as expected: ${problems.join(" | ")}`);
  }
  // why: no planted page holds the site's data. So each of these checks runs on the site's
  // own page, after a script has broken the page in the browser.
  await expectOnSite("Policies page with an address that no element has", `${POLICIES}#no-such-chunk`, () => {},
    page => landed(page, wanted), ["No element has the address #no-such-chunk"]);
  await expectOnSite("Policies page with a document taken out", POLICIES, () => document.querySelector("[data-document]").remove(),
    page => counts(page, data.manifest),
    [`Documents on the page: ${data.manifest.policy_documents - 1}. In manifest.json: ${data.manifest.policy_documents}`,
      `Chunks on the page: ${data.manifest.chunks - policy.chunks.length}. In manifest.json: ${data.manifest.chunks}`,
      `The page says Documents: ${data.manifest.policy_documents}. On the page:`, `The page says Chunks: ${data.manifest.chunks}. On the page:`]);
  await expectOnSite("Policies page with a link taken out of its list of documents", POLICIES,
    () => document.querySelector("[data-document-list] li").remove(), page => counts(page, data.manifest), ["Documents that the list links to:"]);
  const [, second, third] = data.policies;
  await expectOnSite("Policies page with a chunk shown twice, another address, changed words and a made element", POLICIES, () => {
    const [first, next] = document.querySelectorAll("[data-chunk]");
    const [, other, last] = [...document.querySelectorAll("[data-document]")].map(section => section.querySelector("[data-chunk]"));
    first.after(first.cloneNode(true));
    next.querySelector("[data-policy-words]").append(" More words.");
    other.id = "another-address";
    // The summary line keeps its words, but they now sit inside an element.
    const line = last.querySelector("[data-summary-line]"), made = document.createElement("b");
    made.textContent = line.textContent;
    line.replaceChildren(made);
  }, page => policyAddresses(page, data.policies),
  [`An address repeats: ${chunk.id}`, `Chunks of ${policy.id} on the page differ from policies.json at place 2: ${chunk.id}, not ${policy.chunks[1].id}`,
    `Chunks of ${second.id} on the page differ from policies.json at place 1: another-address, not ${second.chunks[0].id}`,
    `A chunk doesn't show its words as policies.json has them: ${policy.chunks[1].id}`, `A value made an element: ${third.chunks[0].id}`]);
  await expectOnSite("Policies page with two documents in the wrong order", POLICIES, () => {
    const [first, second] = document.querySelectorAll("[data-document]");
    second.after(first);
    first.querySelector(":scope > h2").textContent = "Another title";
  }, page => policyAddresses(page, data.policies),
  [`Documents on the page differ from policies.json at place 1: ${second.id}, not ${policy.id}`,
    `A document doesn't show its title as policies.json has it: ${policy.id}`]);
  const stale = Object.keys(data.fixtures).find(file => file.startsWith(OUT_OF_DATE));
  if (!stale) throw new Error(`The proof of the record check needs a file of records under ${OUT_OF_DATE} in fixtures.json`);
  await expectOnSite("Account records page with a record taken out, one shown twice, and changed values", RECORDS, () => {
    const [first, second, third, fourth] = document.querySelectorAll("[data-record]");
    first.remove();
    second.after(second.cloneNode(true));
    third.querySelector("dd").textContent = "another value";
    fourth.id = "another-address";
    document.querySelector("[data-age-verdict]").textContent = "Another verdict.";
    document.querySelector("[data-out-of-date-rule]").textContent = "A look-up stops on an old record.";
    const made = document.createElement("b");
    document.querySelectorAll("[data-record]")[5].querySelector("dd").append(made);
  }, page => recordAddresses(page, data.fixtures),
  ["An address repeats:", "The page doesn't name the days after which a record is out of date:",
    "A record on the page isn't in fixtures.json as shown, or is on the page twice:", "A record in fixtures.json isn't on the page as stored:",
    "Days older than the newest record in its file, for ", "The record in subscriptions.json, record 4 has the address another-address,",
    "A value made an element:"]);
}

/**
 * Run the checks of the two pages, print one line for each, and return true if any failed.
 * Each line holds the check's problems and the policy check's for that visit: each console
 * error, failed request and blocked file.
 *
 * The links are followed on a phone's screen, where the menu takes the most room over the
 * place a link lands on. `withPage` comes from check.mjs.
 */
export async function checkSources(browser, base, withPage) {
  const data = await readData();
  let failed = false;
  /** Open a page, run `check` on it, and print one line. Returns what the check returned. */
  const visit = (name, address, settings, check, detail = () => "passed") =>
    withPage(browser, `${base}${address}`, settings, async (page, seen) => {
      const result = await withPolicy(check)(page, seen);
      const problems = Array.isArray(result) ? result : result.problems;
      if (problems.length) {
        failed = true;
        console.error(`${name}: FAILED. ${problems.join(" | ")}`);
      } else {
        console.log(`${name}: ${detail(result)}.`);
      }
      return result;
    });
  await visit("Policies — Counts", POLICIES, {}, page => counts(page, data.manifest),
    result => `passed. Documents: ${result.documents}. Chunks: ${result.chunks}`);
  await visit("Policies — Addresses", POLICIES, {}, page => policyAddresses(page, data.policies),
    result => `passed. Addresses: ${result.addresses}`);
  await visit("Account records — Addresses", RECORDS, {}, page => recordAddresses(page, data.fixtures),
    result => `passed. Records: ${result.records}`);
  const followed = new Map();
  const offered = await withPage(browser, `${base}/`, {}, async page => {
    await ready(page);
    return offeredBy(page);
  });
  for (const id of offered) {
    await visit(`Home — ${id}, links to chunks and records`, `/?question=${id}`, {}, page => follows(page, data, followed),
      result => `passed. Links: ${result.links}. Places: ${result.places}`);
  }
  // A place of each page that a link led to. It is landed on again in each mode, and the
  // accessibility checks run while its mark shows.
  // why: the mark has colours of its own, and a pair that reads in one mode can fail in the other.
  for (const [name, start] of [["Policies", POLICIES], ["Account records", RECORDS]]) {
    const href = [...followed.keys()].find(address => address.startsWith(start) && namedBy(address, data));
    if (!href) {
      failed = true;
      console.error(`${name} — A marked place: FAILED. The home page links to no place on this page, so no link was followed`);
      continue;
    }
    for (const mode of MODES) {
      await visit(`${name} — A marked place, ${mode}`, href, {mode},
        page => landed(page, namedBy(href, data), () => accessibility(page)));
    }
  }
  return failed;
}
