/**
 * The browser check of the deep dive "Search the policies". The page explains the search on
 * one recorded question, and this check holds what it shows of that question to the files
 * in site/data/:
 * - each chunk's four places on the board: by meaning, by rare matching words, merged, and
 *   after the move. The check steps through the board's views and reads every tile;
 * - the tiles of a column, which must stand in the order of their places;
 * - the 8 chunks on Step E's cards, in order, each under its name;
 * - the marks of the chunks the answer cites and of the chunk the test expects, on the
 *   board's last view and on the cards;
 * - the table under the board, the question, the count of chunks in the search index, and
 *   the recording's facts.
 *
 * The check returns a list of problems, and an empty list means it passed. `proveSearch`
 * first shows that it fails on the page given planted data. `checkSearch` then runs it on
 * the site.
 *
 * The check reads what the page must show from the files in site/data/, never from the
 * page's own code. It takes one thing from site/js/words.js: the function that names a chunk.
 */
import {readFile} from "node:fs/promises";

import {WORDS} from "../../../site/js/words.js";
import {accessibility, withPolicy} from "./browser.mjs";

const DATA = new URL("../../../site/data/", import.meta.url);
const ADDRESS = "/steps/search/";
const PAGE = "[data-source-page]";
const CONTINUE = "[data-board-continue]";
// The four places of a chunk. The page marks a tile data-shows with the first name, a
// recording's search step holds the place under the second, and a problem says the third.
const PLACES = [
  ["byMeaning", "place_by_meaning", "Place by meaning"],
  ["byWords", "place_by_words", "Place by words"],
  ["merged", "base_rank", "Merged place"],
  ["moved", "rank", "Place after the move"],
];
const COLUMNS = ["meaning", "merged", "words"];
// The recording's facts that the page shows under the question: the page's mark for each,
// and what a problem calls it.
const FACTS = [["data-run-date", "Recorded on"], ["data-run-model", "Answer model"], ["data-run-prompt", "Prompt version"], ["data-run-data", "Data version"]];
// The most views the check steps through before it gives up on a board whose Continue never ends.
const MOST_VIEWS = 20;
const MODES = ["light", "dark"];

/**
 * Return what the page must show for the recorded question `id`, read from site/data/:
 * {question, rankings, handed, cited, expected, names, chunksInIndex, facts}.
 *
 * `rankings` is the search step's list, in its order after the move. `handed`, `cited` and
 * `expected` are lists of chunk ids: the chunks the answer model read, in order, the chunks
 * the answer cites, and the chunks the answer key expects. `names` is a Map from each
 * chunk's id to its name. `facts` lists the recording's facts in the order of FACTS.
 *
 * Throws an Error when the recording's search step and its trace disagree on the chunks
 * handed over, because the check could then not say which the page must show.
 */
export async function readExample(id) {
  const read = async name => JSON.parse(await readFile(new URL(name, DATA), "utf8"));
  const [recording, policies, answerKeys, manifest] = await Promise.all(
    [`recordings/${id}.json`, "policies.json", "answer-keys.json", "manifest.json"].map(read));
  const search = recording.events.find(event => event.event === "step_finished" && event.step === "search");
  const rankings = [...search.result.search_rankings].sort((a, b) => a.rank - b.rank);
  const handed = recording.trace.retrieved_chunk_ids;
  if (JSON.stringify(rankings.slice(0, handed.length).map(row => row.chunk_id)) !== JSON.stringify(handed)) {
    throw new Error(`The recording of ${id} disagrees with itself: its search step's first ${handed.length} chunks aren't the chunks its trace handed over`);
  }
  const {header} = recording;
  return {
    question: recording.question.question,
    rankings,
    handed,
    cited: recording.answer.citations.map(citation => citation.chunk_id),
    expected: answerKeys.find(key => key.id === id)?.expected_chunk_ids ?? [],
    names: new Map(policies.flatMap(policy => policy.chunks.map((chunk, index) => [chunk.id, WORDS.chunk(policy.title, index + 1)]))),
    chunksInIndex: manifest.chunks,
    facts: [header.run_at.slice(0, 10), header.answer_model.name, header.prompt_version, header.data_version],
  };
}

/**
 * Wait until the page on show has drawn its pictures, and return the id of the recorded
 * question it names. Throws an Error that quotes the page when its data couldn't load.
 */
async function filled(page) {
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.pageState, {}, PAGE);
  const shows = await page.$eval(PAGE, element => ({state: element.dataset.pageState, recording: element.dataset.recording}));
  if (shows.state !== "ready") throw new Error(`The page couldn't draw its pictures at ${page.url()}: its state is "${shows.state}"`);
  return shows.recording;
}

/**
 * Compare the page on show with `wanted`, which `readExample` returns. The page must have
 * just loaded, with its board on its first view, and with reduced motion on.
 * why: with motion on, a tile takes most of a second to reach its place, and the check
 * would read it on the way.
 *
 * Returns {problems, chunks, places, cards, cited, expected}: the counts of what it
 * compared, for the line that reports a pass.
 */
export async function example(page, wanted) {
  await filled(page);
  const problems = [];
  const same = (first, second) => JSON.stringify(first) === JSON.stringify(second);
  const sorted = list => [...list].sort();
  const byId = new Map(wanted.rankings.map(row => [row.chunk_id, row]));
  const nameOf = id => wanted.names.get(id) ?? id;

  // What the page shows apart from the board.
  const on = await page.evaluate((facts, pageSelector) => {
    const root = document.querySelector(pageSelector);
    const text = selector => root.querySelector(selector)?.textContent ?? null;
    const marks = element => [...element.querySelectorAll("[data-mark]")].filter(mark => mark.checkVisibility()).map(mark => mark.dataset.mark);
    return {
      question: text("[data-question]"),
      chunksInIndex: text("[data-chunks-in-index]"),
      facts: facts.map(([mark]) => text(`[${mark}]`)),
      cards: [...root.querySelectorAll("[data-handover] > li")].map(card => ({
        chunk: card.dataset.chunk, name: card.querySelector('[data-slot="name"]')?.textContent ?? null, marks: marks(card),
      })),
      rows: [...root.querySelectorAll("[data-ranking-rows] > tr")].map(row => ({
        chunk: row.dataset.chunk, cells: [...row.children].map(cell => cell.textContent),
      })),
    };
  }, FACTS, PAGE);
  if (on.question !== wanted.question) problems.push(`The question on the page differs from its recording's: "${on.question}"`);
  if (Number(on.chunksInIndex?.replaceAll(",", "")) !== wanted.chunksInIndex) {
    problems.push(`Chunks in the search index, on the page: ${on.chunksInIndex}. In manifest.json: ${wanted.chunksInIndex}`);
  }
  FACTS.forEach(([, name], index) => {
    if (on.facts[index] !== wanted.facts[index]) problems.push(`${name} on the page: ${on.facts[index]}. In the recording's header: ${wanted.facts[index]}`);
  });

  // Step E's cards.
  const cards = on.cards.map(card => card.chunk);
  if (!same(cards, wanted.handed)) {
    let place = 0;
    while (cards[place] === wanted.handed[place]) place += 1;
    problems.push(`Step E's cards differ from the chunks the recording handed over at place ${place + 1}: `
      + `${cards[place] ?? "none"}, not ${wanted.handed[place] ?? "none"}`);
  }
  for (const card of on.cards) {
    if (wanted.names.has(card.chunk) && card.name !== nameOf(card.chunk)) {
      problems.push(`A card names its chunk "${card.name}", and policies.json names it "${nameOf(card.chunk)}"`);
    }
  }
  for (const [mark, name, source] of [["cited", "cited", "The recording's answer cites"], ["expected", "expected", "The answer key expects"]]) {
    const marked = on.cards.filter(card => card.marks.includes(mark)).map(card => card.chunk);
    const due = wanted[mark].filter(id => wanted.handed.includes(id));
    if (!same(sorted(marked), sorted(due))) problems.push(`Cards marked as ${name}: ${marked.join(", ") || "none"}. ${source}: ${due.join(", ") || "none"}`);
  }

  // The table under the board: a row for each chunk, in the order after the move.
  if (!same(on.rows.map(row => row.chunk), wanted.rankings.map(row => row.chunk_id))) {
    problems.push(`The table's rows aren't the recording's ${wanted.rankings.length} chunks in their order after the move`);
  }
  for (const row of on.rows) {
    const held = byId.get(row.chunk);
    if (!held) continue;
    const due = [nameOf(row.chunk), ...PLACES.map(([, field]) => String(held[field]))];
    if (!same(row.cells, due)) problems.push(`The table's row for ${row.chunk} shows ${row.cells.join(" | ")}. From the data files: ${due.join(" | ")}`);
  }

  // The board. Each view is read, then Continue is pressed, until Continue can do no more.
  const read = () => page.evaluate(() => {
    const board = document.querySelector("[data-board]");
    return {
      view: board.dataset.view,
      last: document.querySelector("[data-board-continue]").getAttribute("aria-disabled") === "true",
      tiles: [...board.querySelectorAll("button[data-chunk]")].map(tile => ({
        chunk: tile.dataset.chunk, column: tile.dataset.column, shows: tile.dataset.shows ?? null,
        number: tile.querySelector("[data-place]")?.textContent ?? null,
        top: tile.getBoundingClientRect().top,
        marks: [...tile.querySelectorAll("[data-mark]")].filter(mark => mark.checkVisibility()).map(mark => mark.dataset.mark),
      })),
    };
  });
  const shown = new Set();
  let board = await read();
  for (const column of COLUMNS) {
    const held = board.tiles.filter(tile => tile.column === column).map(tile => tile.chunk);
    if (!same(sorted(held), sorted([...byId.keys()]))) {
      problems.push(`Tiles in the column "${column}": ${held.length}. They aren't the recording's ${byId.size} chunks, each once`);
    }
  }
  for (let views = 1; ; views += 1) {
    for (const [shows, field, name] of PLACES) {
      const tiles = board.tiles.filter(tile => tile.shows === shows);
      for (const tile of tiles) {
        const held = byId.get(tile.chunk);
        if (!held) continue;
        shown.add(`${shows} ${tile.chunk}`);
        if (tile.number !== String(held[field])) {
          problems.push(`${name} of ${tile.chunk} on the board, in view ${board.view}: ${tile.number}. In the recording: ${held[field]}`);
        }
      }
      // The tiles of a column stand in the order of the places they show.
      for (const column of COLUMNS) {
        const numbers = tiles.filter(tile => tile.column === column).sort((a, b) => a.top - b.top).map(tile => Number(tile.number));
        if (numbers.some((number, index) => index && number < numbers[index - 1])) {
          problems.push(`Tiles out of the order of their places, in the column "${column}" in view ${board.view}: ${numbers.join(" ")}`);
        }
      }
    }
    if (board.last) break;
    if (views === MOST_VIEWS) {
      problems.push(`Continue still moves the board after ${MOST_VIEWS} views`);
      break;
    }
    await page.click(CONTINUE);
    board = await read();
  }
  const never = PLACES.flatMap(([shows, , name]) => [...byId.keys()].filter(id => !shown.has(`${shows} ${id}`)).map(id => `${name} of ${id}`));
  if (never.length) problems.push(`Places that no view of the board showed: ${never.length}. The first: ${never[0]}`);
  // The marks of the board's last view.
  for (const [mark, name, source] of [["cited", "cited", "The recording's answer cites"], ["expected", "expected", "The answer key expects"]]) {
    const marked = [...new Set(board.tiles.filter(tile => tile.marks.includes(mark)).map(tile => tile.chunk))];
    if (!same(sorted(marked), sorted(wanted[mark]))) {
      problems.push(`Chunks marked as ${name} on the board's last view: ${marked.join(", ") || "none"}. ${source}: ${wanted[mark].join(", ") || "none"}`);
    }
  }
  return {problems, chunks: byId.size, places: shown.size, cards: on.cards.length, cited: wanted.cited.length, expected: wanted.expected.length};
}

/**
 * Runs in the page before its scripts. It changes what the page reads from three data
 * files, so the page shows a search that the files in site/data/ don't hold:
 * - in the recording: two chunks swap their places, for each of the four places; the answer
 *   cites the chunk `plant.cite` alone; the question and the prompt version gain words;
 * - in the answer keys: the question expects the chunk `plant.expect`;
 * - in the manifest: the search index holds one chunk more.
 */
function plantData(plant) {
  const swap = (first, second, field) => { [first[field], second[field]] = [second[field], first[field]]; };
  const changes = [
    ["/data/recordings/", held => {
      const rows = [...held.events.find(event => event.event === "step_finished" && event.step === "search").result.search_rankings]
        .sort((a, b) => a.rank - b.rank);
      swap(rows[0], rows[1], "rank");
      swap(rows[2], rows[3], "base_rank");
      swap(rows[4], rows[5], "place_by_meaning");
      swap(rows[6], rows[7], "place_by_words");
      held.answer.citations = [{doc_id: plant.cite.split("::")[0], chunk_id: plant.cite}];
      held.question.question += " Planted words.";
      held.header.prompt_version = "planted";
    }],
    ["/data/answer-keys.json", held => { held.find(key => key.id === plant.id).expected_chunk_ids = [plant.expect]; }],
    ["/data/manifest.json", held => { held.chunks += 1; }],
  ];
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    const change = changes.find(([address]) => String(request[0]).includes(address));
    if (!change) return response;
    const held = await response.json();
    change[1](held);
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

/**
 * Show that the check fails on the page given planted data, and throw an Error if it passes
 * or misses a planted difference. `withPage(browser, url, settings, check)` comes from
 * check.mjs.
 *
 * why: no planted page holds the site's data or its board. So the check runs on the site's
 * own page, which is first given a recording, an answer key and a manifest that differ from
 * the files, and then tiles that a script keeps out of their order.
 */
export async function proveSearch(browser, base, withPage) {
  const planted = await withPage(browser, `${base}${ADDRESS}`, {reduced: true}, withPolicy(async page => {
    const id = await filled(page);
    const wanted = await readExample(id);
    await page.evaluateOnNewDocument(plantData, {id, cite: wanted.handed[6], expect: wanted.handed[0]});
    await page.reload({waitUntil: "load"});
    return (await example(page, wanted)).problems;
  }));
  const missed = [...PLACES.map(([, , name]) => `${name} of `), "Step E's cards differ", "Cards marked as cited:", "Cards marked as expected:",
    "The table's row for ", "Chunks marked as cited on the board's last view:", "Chunks marked as expected on the board's last view:",
    "The question on the page differs", "Chunks in the search index, on the page:", "Prompt version on the page:"]
    .filter(start => !planted.some(problem => problem.startsWith(start)));
  if (missed.length) {
    throw new Error(`The check of the deep dive "Search the policies" missed planted data: ${missed.join(" | ")}. It reported: ${planted.join(" | ") || "no failures"}`);
  }
  console.log(`Deep dive "Search the policies", given a planted recording, answer key and manifest, failed as expected: ${planted.join(" | ")}`);

  const unordered = await withPage(browser, `${base}${ADDRESS}`, {reduced: true}, withPolicy(async page => {
    const wanted = await readExample(await filled(page));
    // After the board draws each view, two tiles of a column swap their heights on the page.
    await page.evaluate(() => {
      const board = document.querySelector("[data-board]");
      new MutationObserver(() => {
        const [first, second] = [...board.querySelectorAll('button[data-column="meaning"]')]
          .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
        const [high, low] = [first, second].map(tile => tile.style.getPropertyValue("--y"));
        first.style.setProperty("--y", low);
        second.style.setProperty("--y", high);
      }).observe(board, {attributes: true, attributeFilter: ["data-view"]});
    });
    return (await example(page, wanted)).problems;
  }));
  if (!unordered.length || !unordered.every(problem => problem.startsWith('Tiles out of the order of their places, in the column "meaning"'))) {
    throw new Error(`The check of the deep dive "Search the policies" passed or failed for the wrong reason on tiles out of order: ${unordered.join(" | ") || "no failures"}`);
  }
  console.log(`Deep dive "Search the policies", with two tiles kept out of order, failed as expected: ${unordered.join(" | ")}`);
}

/**
 * Run the check on the site's page, print one line for each visit, and return true if any
 * failed. Each line holds the check's problems and the policy check's for that visit: each
 * console error, failed request and blocked file.
 *
 * The page is checked at the narrowest and the widest screen, because its tiles show codes
 * on the one and names on the other. Then the accessibility checks run on the board's last
 * view in each mode.
 * why: the last view has colours that the first lacks: the band behind the chunks handed
 * over, the marks, and the tiles that are dimmed. check.mjs reads the page as it opens.
 * `widths` are the widths check.mjs opens every page at, and `withPage` comes from it.
 */
export async function checkSearch(browser, base, withPage, widths) {
  let failed = false;
  const visit = (name, settings, check, detail = () => "passed") =>
    withPage(browser, `${base}${ADDRESS}`, {...settings, reduced: true}, async (page, seen) => {
      const result = await withPolicy(check)(page, seen);
      const problems = Array.isArray(result) ? result : result.problems;
      if (problems.length) {
        failed = true;
        console.error(`Search the policies — ${name}: FAILED. ${problems.join(" | ")}`);
      } else {
        console.log(`Search the policies — ${name}: ${detail(result)}.`);
      }
    });
  for (const width of [widths[0], widths.at(-1)]) {
    await visit(`The worked example, ${width} px`, {width}, async page => example(page, await readExample(await filled(page))),
      result => `passed. Chunks: ${result.chunks}. Places compared: ${result.places}. Cards: ${result.cards}. `
        + `Chunks cited: ${result.cited}. Chunks expected: ${result.expected}`);
  }
  for (const mode of MODES) {
    await visit(`Accessibility on the board's last view, ${mode}`, {mode, width: widths.at(-1)}, async page => {
      await filled(page);
      for (let views = 1; views < MOST_VIEWS; views += 1) {
        if (await page.$eval(CONTINUE, button => button.getAttribute("aria-disabled") === "true")) break;
        await page.click(CONTINUE);
      }
      return accessibility(page);
    });
  }
  return failed;
}
