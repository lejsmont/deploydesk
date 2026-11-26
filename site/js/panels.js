/**
 * Builds what the home page says about one recording: the step panel for each visit, the
 * caption and tag for each arrow taken, and the answer with its sources.
 *
 * Every value from a data file reaches the page through text.js, so it shows as text and is
 * never read as markup. A chunk shows as its document's title and its number, never as its
 * id.
 */
import {appendText, textElement} from "./text.js";
import {costOf, pricesFor, runCost} from "./run.js";
import {WORDS, count, dollars, keyWords, ordinal, sayTheSame} from "./words.js";

// The label DeployDesk puts in front of the account facts it adds to a search.
const FACTS_LABEL = /\n*Observed account facts:\s*/;

/** Makes an element with a class and children. A child that is null or false is left out. */
function block(tag, className, ...children) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.append(...children.flat(Infinity).filter(child => child !== null && child !== false && child !== undefined && child !== 0));
  return element;
}

/** Makes an element that holds one value as text. */
function words(tag, value, className = "") {
  const element = textElement(tag, value);
  if (className) element.className = className;
  return element;
}

/**
 * Marks an element with an attribute, and returns it.
 * why: a test finds a part of the page by its mark, so the words in it can change.
 */
function marked(element, mark) {
  element.toggleAttribute(mark, true);
  return element;
}

/** Makes a value from a data file, in the monospace font. */
const data = value => words("span", value, "data");

/** Makes a paragraph of the page's own words, followed by a value from a data file. */
function labelled(label, value) {
  const paragraph = words("p", `${label} `);
  paragraph.append(data(value));
  return paragraph;
}

/**
 * Makes a list of facts from [name, value] pairs. A name is the page's own words. A pair's
 * third item, if it has one, is an attribute that marks the value.
 * why: a test finds a value by its mark, so the words beside it can change.
 */
function facts(pairs) {
  return block("dl", "facts", pairs.map(([name, value, mark]) => {
    const cell = words("dd", value);
    return [words("dt", name), mark ? marked(cell, mark) : cell];
  }));
}

/**
 * Returns a time in whole milliseconds as the page shows it. A step that took less than one
 * shows as "under 1 ms", because "0 ms" would say it took no time at all.
 */
const timeTaken = ms => ms === 0 ? WORDS.underOneMs : WORDS.ms(ms);

/** Makes a list of facts from a record, with each key turned into words. */
const recordFacts = record => facts(Object.entries(record).map(([key, value]) => [keyWords(key), value]));

/**
 * Makes a quotation of recorded words. A long one shows its first lines, with a button that
 * shows the rest. `fitQuotes` hides the button of a quotation that needs none.
 */
function quote(value, {long = false} = {}) {
  const quotation = words("blockquote", value, "quote");
  if (!long) return [quotation];
  const button = words("button", WORDS.showAll, "text-button");
  button.type = "button";
  button.setAttribute("aria-expanded", "false");
  quotation.toggleAttribute("data-clamped", true);
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? WORDS.showLess : WORDS.showAll;
    quotation.toggleAttribute("data-clamped", !open);
  });
  return [quotation, button];
}

/**
 * Hides the button under each quotation whose words all show already, and shows it again
 * when they no longer fit. Call it once the page is laid out, and when its width changes.
 * why: whether a quotation is too long is decided by measuring it, never by its length in
 * characters or by the screen's width.
 */
export function fitQuotes(root) {
  for (const quotation of root.querySelectorAll(".quote[data-clamped]")) {
    quotation.nextElementSibling.hidden = quotation.scrollHeight <= quotation.clientHeight + 1;
  }
}

/**
 * Takes the policy documents from policies.json. Returns a Map from each chunk's id to
 * {title, number, archived, replacedBy}: its document's title, its number in the document
 * counted from 1, whether the document is archived, and the title of the document that
 * replaced it, or null.
 */
export function chunkIndex(policies) {
  const titles = new Map(policies.map(document => [document.id, document.title]));
  const chunks = new Map();
  for (const document of policies) {
    document.chunks.forEach((chunk, index) => chunks.set(chunk.id, {
      title: document.title,
      number: index + 1,
      archived: document.status !== "active",
      replacedBy: document.replaced_by === null ? null : titles.get(document.replaced_by) ?? null,
    }));
  }
  return chunks;
}

/**
 * Makes everything the page shows for one recording. `recording` is the recording, `visits`
 * its visits from run.js, `board` the loop from loop.js, `chunks` the Map from `chunkIndex`,
 * `titles` a Map from each policy document's id to its title, and `answerKey` the
 * question's answer key, or undefined.
 *
 * Returns {before, captionBefore, panels, captions, tags, answerText, answerSources, runFacts}:
 * - `before` and `captionBefore`: the panel and the caption shown until the question starts;
 * - `panels`, `captions` and `tags`: one for each visit, in order. A tag is the short text
 *   for the arrow that led to the visit, or null for the first visit;
 * - `answerText`: the answer's words, and whether it is a handoff or a decline;
 * - `answerSources`: the blocks that list the answer's sources;
 * - `runFacts`: the blocks that go under the player: the question's answer key, if it has
 *   one, marked data-answer-key, and the facts of the run, marked data-this-recording.
 *
 * Throws an Error when the recording names a chunk that policies.json doesn't hold.
 */
export function describeRun({recording, visits, board, chunks, titles, answerKey}) {
  const {trace, answer, header} = recording;
  const lookUps = recording.tool_evidence;
  const date = header.run_at.slice(0, 10);
  const stepName = id => board.steps.get(id).name;

  /** Makes a link to a chunk's place among the policies, named by its title and number. */
  function chunkLink(id) {
    const chunk = chunks.get(id);
    if (!chunk) throw new Error("The recording names a chunk that the policy documents don't hold.");
    const link = words("a", WORDS.chunk(chunk.title, chunk.number));
    link.href = `/policies/#${encodeURI(id)}`;
    return link;
  }

  /** Says that a chunk's document is archived, and which document replaced it. */
  function archivedNote(id) {
    const chunk = chunks.get(id);
    if (!chunk?.archived) return null;
    const note = words("span", WORDS.archived);
    if (chunk.replacedBy !== null) appendText(note, ` ${WORDS.replacedBy} ${chunk.replacedBy}.`);
    return note;
  }

  /** Makes a link to the record one look-up read, or returns null when it read none. */
  function recordLink(lookUp, label) {
    if (lookUp.outcome !== "ok") return null;
    const {invoice_id: invoice, customer_id: customer} = lookUp.args;
    const [place, name, id] = invoice !== undefined
      ? [`invoice-${invoice}`, WORDS.invoice, invoice] : [`subscription-${customer}`, WORDS.subscriptionOf, customer];
    const link = words("a", label ?? `${name} `);
    if (!label) link.append(data(id));
    link.href = `/account-records/#${encodeURI(place)}`;
    return link;
  }

  /** The id a look-up asked for, such as cus_acme. */
  const lookedFor = lookUp => Object.values(lookUp.args).join(", ");

  /** Returns the short text for what the arrow into a visit carries, from the run's data. */
  function tagOf(visit) {
    const event = visit.arrow;
    if (!event) return null;
    const arrow = board.arrows.get(event.arrow), from = visits[visit.place - 2];
    const citations = draft => `${WORDS.tagCitations} ${draft.citations.length}`;
    const carries = draft => draft.needs_handoff ? WORDS.tagDraftHandsOff : citations(draft);
    if (event.look_up_record) return `${WORDS.tagRecord} ${lookedFor(lookUps[from.pass - 1])}`;
    if (event.loop_again_rule) return `${WORDS.tagReason} ${event.loop_again_rule}`;
    if (event.repair_reason) return `${WORDS.tagReason} ${event.repair_reason}`;
    if (arrow.from === "draft") {
      if (!event.draft) return WORDS.tagNoDraft;
      return `${WORDS.tagDraft} · ${carries(event.draft)}`;
    }
    if (event.draft) return carries(event.draft);
    if (arrow.to === "account") return lookedFor(trace.tool_calls[visit.pass - 1]);
    if (arrow.to === "search") {
      const added = trace.retrieval_steps[visit.pass - 1].query.split(FACTS_LABEL)[1];
      return added ? `${WORDS.tagQuestion} · ${added.trim()}` : WORDS.tagQuestion;
    }
    if (arrow.from === "search" && arrow.to === "plan") {
      return `${WORDS.tagChunks} ${trace.retrieval_steps[from.pass - 1].hits.length}`;
    }
    if (arrow.from === "read" && arrow.to === "plan") return WORDS.tagQuestion;
    if (arrow.to === "draft" && arrow.from === "plan") {
      const records = lookUps.filter(lookUp => lookUp.outcome === "ok").length;
      const found = `${WORDS.tagChunks} ${trace.retrieved_chunk_ids.length}`;
      return records ? `${found} · ${WORDS.tagRecords} ${records}` : found;
    }
    if (arrow.from === "account") return `${WORDS.tagLookUpFailed} ${lookUps[from.pass - 1].outcome}`;
    if (arrow.to === "answer") {
      return answer.needs_escalation ? WORDS.tagHandoffDraft : `${WORDS.tagAnswer} · ${citations(answer)}`;
    }
    if (arrow.to === "ticket") return WORDS.tagTicket;
    if (arrow.to === "decline" && trace.deficiency) return `${WORDS.tagMissing} ${trace.deficiency.kind}`;
    if (trace.escalation_reason && arrow.to === "handoff") return `${WORDS.tagReason} ${trace.escalation_reason}`;
    const review = trace.reviews.at(-1);
    return review ? `${WORDS.tagReason} ${review.verdict}` : "";
  }

  /**
   * Returns the caption for a visit: the arrow's label, a colon, and what the arrow carries.
   * When the two say the same, the caption shows the label alone. A path the picture leaves
   * out has no label, so its caption says when the loop takes it, then what it carries.
   */
  function captionOf(visit, tag) {
    if (!visit.arrow) return words("p", WORDS.captionFirst);
    const arrow = board.arrows.get(visit.arrow.arrow);
    if (arrow.leftOut) return block("p", "", words("strong", arrow.takenWhen), tag && " ", tag && data(tag));
    const carried = tag && !sayTheSame(arrow.label, tag) ? tag : "";
    if (!arrow.label || !carried) return block("p", "", arrow.label ? words("strong", arrow.label) : data(carried));
    return block("p", "", words("strong", WORDS.captionLabel(arrow.label)), " ", data(carried));
  }

  /** What each step found, by the step's id. Each returns the blocks its panel shows. */
  const found = {
    read(visit, next) {
      if (visit.result.ticket_request) return [words("p", WORDS.readTicket)];
      const arrow = next && board.arrows.get(next.arrow.arrow);
      if (!arrow?.leftOut) return [words("p", WORDS.readOrdinary)];
      return [words("p", WORDS.readStopped), words("p", arrow.takenWhen),
        trace.escalation_reason && labelled(WORDS.recordedReason, trace.escalation_reason)];
    },
    plan(visit, next) {
      if (!next) return [words("p", WORDS.planEnds)];
      const arrow = board.arrows.get(next.arrow.arrow);
      return [words("p", `${WORDS.planNext} ${stepName(next.step)}.`),
        words("p", arrow.leftOut ? arrow.takenWhen : arrow.label, "small muted")];
    },
    account(visit) {
      const lookUp = lookUps[visit.pass - 1], record = visit.result.look_up_record;
      return [
        words("p", `${WORDS.lookUp} ${keyWords(lookUp.name)}`),
        facts([...Object.entries(lookUp.args).map(([key, value]) => [keyWords(key), value]), [WORDS.outcome, lookUp.outcome]]),
        ...record
          ? [words("h3", WORDS.record), recordFacts(record.data), block("p", "", recordLink(lookUp, WORDS.seeRecord))]
          : [words("p", WORDS.noRecord)],
      ];
    },
    search(visit) {
      const search = trace.retrieval_steps[visit.pass - 1], rankings = visit.result.search_rankings ?? [];
      if (!search || !search.hits.length) return [words("p", WORDS.noChunks)];
      const ranked = new Map(rankings.map(row => [row.chunk_id, row]));
      const handed = new Set(search.hits.map(hit => hit.chunk_id));
      const place = number => number === null || number === undefined ? WORDS.noPlace : ordinal(number);
      const hits = [...search.hits].sort((a, b) => a.rank - b.rank).map(hit => {
        const row = ranked.get(hit.chunk_id);
        return block("li", "", chunkLink(hit.chunk_id), " ",
          row && words("span", WORDS.places(place(row.place_by_meaning), place(row.place_by_words)), "muted"),
          " ", archivedNote(hit.chunk_id));
      });
      // why: DeployDesk moves an archived document's chunks below the current ones. The
      // panel shows each chunk that search had placed among those the answer model reads,
      // and that this move took out, with both of its places.
      const moved = rankings
        .filter(row => row.status !== "active" && row.base_rank <= handed.size && row.rank > handed.size)
        .map(row => block("li", "", chunkLink(row.chunk_id), " ",
          words("span", WORDS.moved(row.base_rank, row.rank), "muted"), " ", archivedNote(row.chunk_id)));
      const [asked, added] = search.query.split(FACTS_LABEL);
      // why: the question is on the page already. So the panel says only what the search
      // added to it, and quotes the whole search only when it isn't the question.
      const searched = asked !== recording.question.question ? [words("p", WORDS.searchedFor), ...quote(search.query)]
        : added ? [labelled(WORDS.searchedWithFacts, added.trim())] : [words("p", WORDS.searchedQuestion)];
      return [
        ...searched,
        words("h3", `${WORDS.chunksToModel} ${count(hits.length)}`), block("ol", "chunks small", hits),
        ...moved.length ? [words("h3", `${WORDS.archivedMoved} ${count(moved.length)}`), block("ul", "chunks small", moved)] : [],
      ];
    },
    draft(visit) {
      const draft = visit.result.draft;
      if (!draft) return [words("p", WORDS.noDraft)];
      return [
        words("p", WORDS.theDraft), ...quote(draft.text, {long: true}),
        words("p", `${WORDS.cites} ${count(draft.citations.length)}`),
        draft.citations.length && block("ul", "chunks small", draft.citations.map(cited => block("li", "", chunkLink(cited.chunk_id)))),
        words("p", draft.needs_handoff ? WORDS.draftHandsOff : WORDS.draftAnswers),
      ];
    },
    check(visit, next) {
      const replies = visit.result.checked_replies ?? [];
      const blocks = replies.length ? [] : [words("p", WORDS.nothingToCheck)];
      for (const reply of replies) {
        blocks.push(labelled(WORDS.checkVerdict, reply.verdict),
          reply.repair_reason && labelled(WORDS.repairAsked, reply.repair_reason),
          reply.loop_again_rule && labelled(WORDS.loopAgain, reply.loop_again_rule),
          reply.handoff_reason && labelled(WORDS.handoffReason, reply.handoff_reason));
      }
      if (next?.step === "handoff" && !replies.some(reply => reply.handoff_reason) && trace.escalation_reason) {
        blocks.push(labelled(WORDS.handoffReason, trace.escalation_reason));
      }
      return blocks;
    },
    review(visit) {
      if (visit.result.review_on === false) return [words("p", WORDS.reviewOff)];
      const review = trace.reviews[visit.pass - 1];
      if (review) {
        return [labelled(WORDS.reviewVerdict, review.verdict), words("p", WORDS.reviewReason), ...quote(review.reason, {long: true})];
      }
      return [trace.review_failure_reason
        ? labelled(WORDS.reviewFailed, trace.review_failure_reason) : words("p", WORDS.reviewNone)];
    },
    answer() {
      return [words("p", answer.needs_escalation ? WORDS.handoffOut : WORDS.answerOut)];
    },
    decline() {
      return [
        trace.deficiency && labelled(WORDS.declined, trace.deficiency.kind),
        trace.deficiency?.detail && quote(trace.deficiency.detail),
        words("p", WORDS.reply), ...quote(answer.text, {long: true}),
      ];
    },
    handoff() {
      return [
        trace.escalation_reason && labelled(WORDS.handoffReason, trace.escalation_reason),
        words("p", WORDS.reply), ...quote(answer.text, {long: true}),
      ];
    },
    ticket(visit) {
      const request = visit.result.ticket_request;
      return [
        words("p", WORDS.ticketSaved),
        request && facts([[WORDS.ticketAction, request.action],
          ...Object.entries(request.details).map(([key, value]) => [keyWords(key), value]),
          ...answer.proposal_id === null ? [] : [[WORDS.ticketId, answer.proposal_id]]]),
        words("p", WORDS.reply), ...quote(answer.text, {long: true}),
      ];
    },
  };

  /** Makes the facts every panel ends with: the step's real time, its model calls and its cost. */
  function timeAndCost(visit) {
    const prices = pricesFor(visit.step, header), cost = costOf(visit.tokens, prices);
    const known = visit.tokens.every(call => call.input_tokens !== null && call.output_tokens !== null);
    const sum = key => visit.tokens.reduce((total, call) => total + call[key], 0);
    const pairs = [
      [WORDS.took, timeTaken(visit.tookMs)],
      [WORDS.modelCalls, count(visit.tokens.length)],
    ];
    if (visit.tokens.length) {
      pairs.push([WORDS.tokens, known ? WORDS.tokensInOut(sum("input_tokens"), sum("output_tokens")) : WORDS.tokensUnknown]);
    }
    pairs.push([WORDS.cost, cost === null ? WORDS.costUnknown : dollars(cost)]);
    return [facts(pairs),
      visit.tokens.length && prices ? words("p", WORDS.priceNote(date, prices.input, prices.output), "small muted") : null];
  }

  /** Makes a link to a step's deep dive. The player adds the question and the place to it. */
  function deepDive(step) {
    const link = words("a", WORDS.deepDive);
    link.dataset.deepDive = board.steps.get(step).deepDive;
    link.href = link.dataset.deepDive;
    return block("p", "", link);
  }

  function panel(visit) {
    const step = board.steps.get(visit.step);
    const blocks = found[visit.step]?.(visit, visits[visit.place]) ?? [];
    const element = block("div", "stack gap-s-1",
      words("p", WORDS.place(visit.place, visits.length), "panel-place"),
      words("h2", step.name),
      words("p", step.does),
      block("div", "stack gap-s-2", words("h3", WORDS.found), blocks),
      timeAndCost(visit),
      deepDive(visit.step));
    element.dataset.visit = visit.place;
    return element;
  }

  const before = block("div", "stack gap-s-1",
    words("p", WORDS.notStarted, "panel-place"), words("h2", WORDS.panelBefore), words("p", WORDS.panelBeforeBody));
  before.dataset.visit = 0;

  /** Makes the answer key's facts: what a good answer to this question must do. */
  function keyBlocks(key) {
    const list = items => items.length ? block("ul", "chunks", items.map(item => block("li", "", item))) : words("p", WORDS.none);
    return [
      words("h2", WORDS.answerKey), words("p", WORDS.answerKeyIntro),
      words("p", `${WORDS.keyDocuments}:`), list(key.expected_docs.map(id => words("span", titles.get(id) ?? keyWords(id)))),
      words("p", `${WORDS.keyChunks}:`), list(key.expected_chunk_ids.map(chunkLink)),
      words("p", `${WORDS.keyHandoff}: ${key.expects_escalation ? WORDS.yes : WORDS.no}`),
      words("p", `${WORDS.keyLookUps}:`), list(key.expected_tool_names.map(name => words("span", keyWords(name)))),
    ];
  }

  const read = lookUps.map(lookUp => recordLink(lookUp)).filter(Boolean);
  const total = runCost(recording, visits);
  const runFacts = facts([
    [WORDS.runDate, date],
    [WORDS.runModel, header.answer_model.name],
    ...header.review_on ? [[WORDS.runReviewModel, header.review_model]] : [],
    [WORDS.runPrompt, header.prompt_version],
    [WORDS.runData, header.data_version],
    [WORDS.runTook, timeTaken(visits.reduce((sum, visit) => sum + visit.tookMs, 0)), "data-run-time"],
    [WORDS.runCost, total === null ? WORDS.costUnknown : dollars(total), "data-run-cost"],
  ]);
  const answerText = [
    words("p", answer.text, "answer-text quote"),
    trace.final_decision === "escalated" && words("p", WORDS.isHandoff),
    trace.final_decision === "abstained" && words("p", WORDS.isDecline),
  ];
  const answerSources = [
    words("h3", WORDS.sources),
    words("p", `${WORDS.citedChunks} ${count(answer.citations.length)}`),
    answer.citations.length && block("ul", "chunks", answer.citations.map(cited => block("li", "", chunkLink(cited.chunk_id), archivedNote(cited.chunk_id)))),
    words("p", `${WORDS.recordsRead} ${count(read.length)}`),
    read.length && block("ul", "chunks", read.map(link => block("li", "", link))),
  ];
  const below = [
    answerKey && marked(block("div", "stack gap-s-2", keyBlocks(answerKey)), "data-answer-key"),
    marked(block("div", "stack gap-s-2", words("h2", WORDS.thisRun), runFacts), "data-this-recording"),
  ];

  const tags = visits.map(tagOf);
  return {
    before,
    panels: visits.map(panel),
    tags,
    captions: visits.map((visit, index) => captionOf(visit, tags[index])),
    captionBefore: words("p", WORDS.captionBefore),
    answerText: answerText.filter(Boolean),
    answerSources: answerSources.filter(Boolean),
    runFacts: below.filter(Boolean),
  };
}
