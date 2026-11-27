/**
 * Fills the deep dive "Search the policies" from the site's data files: the question, the
 * facts of its recording, the pictures that show the recorded search, and the board.
 *
 * The page's worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads:
 * - the question and the 32 ranked chunks, from the recording's search step;
 * - each chunk's name, status and summary line, from policies.json;
 * - the chunks the answer cites, from the recording's answer;
 * - the chunk the test expects, from answer-keys.json;
 * - the number of chunks in the search index, from manifest.json.
 *
 * Every word on the page is in its HTML, apart from a chunk's name and the labels of "This
 * recording", which come from words.js so that they read as on the home page.
 *
 * What a test can read on the element the page marks data-source-page:
 * - data-page-state: "ready" once the pictures are drawn, or "failed" when the data
 *   couldn't load. It is not set while the page loads.
 * And inside it:
 * - data-question: the question's words; data-chunks-in-index: the count of chunks;
 * - data-run-date, data-run-model, data-run-prompt and data-run-data: the recording's facts;
 * - in the list marked data-handover: each card's data-chunk, and its marks' data-mark;
 * - data-ranking-rows: the table's rows, each marked data-chunk;
 * - what search-board.js sets on the board.
 */
import {dataFile} from "./data.js";
import {facts, words} from "./parts.js";
import {runBoard} from "./search-board.js";
import {copy, fill} from "./templates.js";
import {appendText, setText, textElement} from "./text.js";
import {WORDS, count} from "./words.js";

const page = document.querySelector("[data-source-page]");

/**
 * Takes the recording, the policy documents and the answer keys. Returns {chunks, handed}.
 *
 * `chunks` holds the chunks the search ranked, in their order after the move. Each has:
 * - `id`, `title`, `number`, `name`, `numberWords`, `summary` and `text`, from policies.json;
 * - `policy`: its policy document, and `replaced`: whether a newer policy replaced that one;
 * - its four places: `byMeaning`, `byWords`, `merged`, and `moved` for the place after the move;
 * - `cited` and `expected`: whether the answer cites it, and whether the test expects it;
 * - `kind`: "old" for an archived policy's chunk, "new" for a chunk of the current policy
 *   of the example, and "other";
 * - `code`: a short name for a narrow tile, such as R1, or "" for a chunk of another policy.
 * `handed` is how many chunks the search handed to the answer model.
 *
 * Throws an Error when the recording holds no ranked search, or names a chunk that
 * policies.json doesn't hold.
 */
function readExample(recording, policies, answerKeys) {
  const finished = recording.events.find(event => event.event === "step_finished" && event.step === "search");
  const rankings = finished?.result.search_rankings;
  if (!rankings?.length) throw new Error("The recording holds no search with its rankings.");
  const held = new Map(policies.flatMap(policy => policy.chunks.map((chunk, index) => [chunk.id, {policy, chunk, number: index + 1}])));
  const cited = new Set(recording.answer.citations.map(citation => citation.chunk_id));
  const expected = new Set(answerKeys.find(key => key.id === recording.question.id)?.expected_chunk_ids ?? []);
  const chunks = rankings.map(row => {
    const found = held.get(row.chunk_id);
    if (!found) throw new Error("The recording names a chunk that the policy documents don't hold.");
    const {policy, chunk, number} = found;
    return {
      id: chunk.id, title: policy.title, number, summary: chunk.summary, text: chunk.text,
      name: WORDS.chunk(policy.title, number), numberWords: WORDS.chunkNumber(number),
      policy, replaced: policy.status !== "active",
      byMeaning: row.place_by_meaning, byWords: row.place_by_words, merged: row.base_rank, moved: row.rank,
      cited: cited.has(chunk.id), expected: expected.has(chunk.id),
    };
  }).sort((a, b) => a.moved - b.moved);
  // The example's archived policy is the one whose chunk ranked highest after merging. The
  // policy that replaced it is the example's current policy.
  const [first] = chunks.filter(chunk => chunk.replaced).sort((a, b) => a.merged - b.merged);
  for (const chunk of chunks) {
    chunk.kind = chunk.replaced ? "old" : chunk.policy.id === first?.policy.replaced_by ? "new" : "other";
    // A tile's code is its title's first letter and its chunk's number. The legend shows
    // the same letter.
    chunk.letter = chunk.kind === "other" ? "" : chunk.title.trim()[0].toUpperCase();
    chunk.code = chunk.letter && `${chunk.letter}${chunk.number}`;
  }
  return {chunks, handed: recording.trace.retrieval_steps[finished.pass - 1].hits.length};
}

/** Returns the element that holds the picture named `name`. */
const picture = name => page.querySelector(`[data-picture="${name}"]`);

/**
 * Writes the question as the recording holds it, and marks in it each phrase that the page
 * picks out: the words of the elements marked data-question-words.
 */
function drawQuestion(question) {
  const phrases = [...page.querySelectorAll("[data-question-words]")].map(chip => chip.textContent).filter(Boolean);
  const box = page.querySelector("[data-question]");
  box.replaceChildren();
  let rest = question;
  for (;;) {
    // The phrase that comes first in what is left of the question.
    const [next] = phrases.map(phrase => ({phrase, at: rest.indexOf(phrase)})).filter(found => found.at >= 0).sort((a, b) => a.at - b.at);
    if (!next) break;
    appendText(box, rest.slice(0, next.at)).append(textElement("mark", next.phrase));
    rest = rest.slice(next.at + next.phrase.length);
  }
  appendText(box, rest);
}

/** Shows the facts of the recording under the question, with the home page's labels. */
function drawRecording(header) {
  const part = page.querySelector("[data-this-recording]");
  part.replaceChildren(words("h3", WORDS.thisRun), facts([
    [WORDS.runDate, header.run_at.slice(0, 10), "data-run-date"],
    [WORDS.runModel, header.answer_model.name, "data-run-model"],
    [WORDS.runPrompt, header.prompt_version, "data-run-prompt"],
    [WORDS.runData, header.data_version, "data-run-data"],
  ]));
  part.hidden = false;
}

/**
 * Returns a chunk's stored text as its paragraphs, each {heading, text}. A blank line ends a
 * paragraph. A paragraph that starts with "#" is a heading, and loses that mark.
 */
function paragraphsOf(text) {
  return text.split(/\n\s*\n/).map(part => part.trim()).filter(Boolean).map(part => {
    const mark = /^#+\s*/.exec(part);
    return {heading: Boolean(mark), text: mark ? part.slice(mark[0].length) : part};
  });
}

/** Returns one block for each paragraph of `text` that isn't a heading, as tall as the paragraph is long. */
function paragraphBlocks(text) {
  return paragraphsOf(text).filter(paragraph => !paragraph.heading).map(paragraph => {
    const drawn = document.createElement("i");
    drawn.className = "para";
    drawn.style.setProperty("--words", paragraph.text.split(/\s+/).length);
    return drawn;
  });
}

/**
 * Draws the first two stops of "How a policy is loaded" from one real chunk: the chunk that
 * the test expects. The first stop shows that chunk's policy as one page, cut into its
 * chunks. The second shows the chunk's summary line, then the policy's own words.
 */
function drawLoading(example) {
  const cut = fill(copy("cut"), {title: example.title});
  const whole = cut.querySelector('[data-slot="page"]'), list = cut.querySelector('[data-slot="chunks"]');
  example.policy.chunks.forEach((chunk, index) => {
    if (index) whole.append(copy("cut-line"));
    whole.append(...paragraphBlocks(chunk.text));
    const piece = fill(copy("cut-chunk"), {number: index + 1});
    piece.querySelector('[data-slot="paragraphs"]').append(...paragraphBlocks(chunk.text));
    list.append(piece);
  });
  picture("cut").replaceChildren(cut);

  const card = fill(copy("chunk"), {summary: example.summary});
  setText(card.querySelector('[data-slot="name"]'), example.name);
  const own = card.querySelector('[data-slot="paragraphs"]');
  for (const paragraph of paragraphsOf(example.text)) {
    const line = textElement("p", paragraph.text);
    if (paragraph.heading) line.className = "policy-heading";
    own.append(line);
  }
  picture("chunk").replaceChildren(card);
}

/**
 * Draws the last two stops of the picture "The question uses an old policy's words". The
 * first shows the three places of the archived chunk that ranked highest after merging. The
 * second shows the merged list before and after the move: the chunks handed over and the
 * archived chunks that moved, each at its place, with a count of the chunks left out between
 * them.
 */
function drawMove(chunks, handed) {
  const moved = chunks.filter(chunk => chunk.replaced && chunk.moved !== chunk.merged);
  if (!moved.length) return;
  const [first] = [...moved].sort((a, b) => a.merged - b.merged);
  const firsts = fill(copy("firsts"), first);
  setText(firsts.querySelector('[data-slot="name"]'), first.name);
  picture("firsts").replaceChildren(firsts);

  const drawn = chunks.filter(chunk => chunk.moved <= handed || moved.includes(chunk));
  const lists = copy("move");
  for (const [slot, field] of [["before", "merged"], ["after", "moved"]]) {
    const list = lists.querySelector(`[data-slot="${slot}"]`);
    const skip = left => list.append(fill(copy("move-skip"), {count: left}));
    let last = 0;
    for (const chunk of [...drawn].sort((a, b) => a[field] - b[field])) {
      if (chunk[field] - last > 1) skip(chunk[field] - last - 1);
      const up = chunk.merged - chunk.moved;
      const row = fill(copy("move-row"), {place: chunk[field], by: Math.abs(up)});
      row.firstElementChild.dataset.kind = chunk.kind;
      setText(row.querySelector('[data-slot="name"]'), chunk.name);
      // Only the list after the move says how far each chunk moved.
      if (slot === "after" && up) row.querySelector(`[data-way="${up > 0 ? "up" : "down"}"]`).hidden = false;
      list.append(row);
      last = chunk[field];
    }
    if (last < chunks.length) skip(chunks.length - last);
  }
  picture("move").replaceChildren(lists);
}

/**
 * Fills Step E's cards: the chunks handed to the answer model, in the recording's order.
 * The page's HTML holds one card for each, with a line on what the chunk covers. This
 * writes each chunk's name, and adds the marks to the chunks the answer cites and to the
 * chunk the test expects. A card for a chunk that wasn't handed over is left out.
 *
 * Throws an Error when the page has no card for a chunk that was handed over.
 */
function drawHandover(chunks, handed) {
  const list = page.querySelector("[data-handover]");
  const cards = new Map([...list.children].map(card => [card.dataset.chunk, card]));
  list.replaceChildren(...chunks.filter(chunk => chunk.moved <= handed).map(chunk => {
    const card = cards.get(chunk.id);
    if (!card) throw new Error("The page has no card for a chunk that the recording handed over.");
    setText(card.querySelector('[data-slot="name"]'), chunk.name);
    card.dataset.kind = chunk.kind;
    const marks = copy("card-marks");
    for (const mark of marks.querySelectorAll("[data-mark]")) {
      if (!chunk[mark.dataset.mark]) mark.remove();
    }
    if (marks.querySelector("[data-mark]")) card.append(" ", marks);
    return card;
  }));
}

/** Fills the table under the board: one row for each chunk, with its name and its four places. */
function drawTable(chunks) {
  page.querySelector("[data-ranking-rows]").replaceChildren(...chunks.map(chunk => {
    const row = document.createElement("tr"), head = textElement("th", chunk.name);
    head.scope = "row";
    row.dataset.chunk = chunk.id;
    row.append(head, ...["byMeaning", "byWords", "merged", "moved"].map(place => textElement("td", chunk[place])));
    return row;
  }));
}

try {
  const recordingFile = `/data/recordings/${encodeURIComponent(page.dataset.recording)}.json`;
  const [manifest, policies, answerKeys, recording] = await Promise.all(
    ["/data/manifest.json", "/data/policies.json", "/data/answer-keys.json", recordingFile].map(dataFile));
  const {chunks, handed} = readExample(recording, policies, answerKeys);
  const example = chunks.find(chunk => chunk.expected);
  if (!example) throw new Error("The search found no chunk that the answer key expects.");
  drawQuestion(recording.question.question);
  drawRecording(recording.header);
  setText(page.querySelector("[data-chunks-in-index]"), count(manifest.chunks));
  drawLoading(example);
  drawMove(chunks, handed);
  drawHandover(chunks, handed);
  drawTable(chunks);
  runBoard(page.querySelector("[data-board-picture]"), chunks, handed);
  page.dataset.pageState = "ready";
} catch (error) {
  // Without the data, each picture keeps the words that describe it.
  page.dataset.pageState = "failed";
  page.querySelector("[data-load-error]").hidden = false;
  throw error;
}
