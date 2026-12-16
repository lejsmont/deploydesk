/**
 * Builds what the home page says about one run, a recording or a live run: the step panel
 * for each visit, the caption and tag for each arrow taken, and the answer with its sources.
 * For a live run whose steps are still arriving, `describeStream` builds the panels and
 * captions that show meanwhile.
 *
 * Every value from a data file reaches the page through text.js, so it shows as text and is
 * never read as markup. A chunk shows as its document's title and its number, never as its
 * id.
 */
import {block, chunkLink as linkToChunk, citedChunk, data, facts, labelled, marked, recordFacts, recordLink, words} from "./parts.js";
import {appendText, setText} from "./text.js";
import {costOf, pricesFor, runCost, searchParts} from "./run.js";
import {WORDS, count, dollars, keyWords, ordinal, runTimeTaken, sayTheSame, timeTaken} from "./words.js";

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
 * Says whether a recording's `draft` value holds a draft: its text, its citations and its
 * handoff choice. The other value it can hold is {issue}, which names what happened when no
 * draft could be read: the reply was unreadable, was cut off or cited no chunk, the call
 * failed, or no time was left to start it.
 */
const isDraft = value => typeof value?.text === "string";

/** Returns an amount of dollars from the gateway as the page shows it, or null when it isn't one. */
function gatewayDollars(amount) {
  return typeof amount === "number" && amount >= 0 && amount < 1e21 ? dollars(amount) : null;
}

/**
 * Makes the facts of a live run, marked data-this-run. `finished` is the stream's
 * `run_finished` line and `gateway` its `gateway_finished` line, each null when it didn't
 * come. `visits` are the run's visits, and `reviewOn` says whether the run was sent with
 * answer review on. `allowance` is the allowance left as the page shows it, or null.
 *
 * The time is the steps' times added up, as for a recording. The cost and the prices' date
 * are the gateway's. A run that stopped shows only what arrived.
 */
export function liveFacts({finished, gateway, visits, reviewOn, allowance}) {
  const cost = gateway ? gatewayDollars(gateway.cost_usd) : null;
  const pairs = [
    ...finished ? [
      [WORDS.runModel, finished.answer_model || WORDS.noModel],
      [WORDS.runReview, reviewOn ? WORDS.on : WORDS.off],
      [WORDS.runPrompt, finished.prompt_version],
      [WORDS.runData, finished.data_version],
      [WORDS.runTook, runTimeTaken(visits.reduce((sum, visit) => sum + visit.tookMs, 0)), "data-run-time"],
    ] : [],
    ...cost === null ? [] : [[WORDS.liveRunCost, cost, "data-run-cost"]],
    ...allowance === null ? [] : [[WORDS.allowanceLeft, allowance, "data-run-allowance"]],
    ...typeof gateway?.prices_date === "string" ? [[WORDS.pricesDate, gateway.prices_date]] : [],
  ];
  const costPage = marked(words("a", WORDS.costPage), "data-cost-page");
  costPage.href = "/cost/";
  return marked(block("div", "stack gap-s-2", words("h2", WORDS.thisLiveRun), pairs.length && facts(pairs),
    gateway && gateway.cost_measured !== true && marked(words("p", WORDS.costUnmeasured), "data-cost-unmeasured"),
    block("p", "", costPage)), "data-this-run");
}

/**
 * Makes what the step panel and the caption under the loop show while a live run's steps
 * arrive. `board` is the loop from loop.js.
 *
 * Returns {before, panels, captions, panelOf, captionOf, stopped}:
 * - `before`: the panel shown until the first step arrives;
 * - `panels` and `captions`: every block that the two parts can show during the run. All
 *   of them go into the page before the first step arrives, so each part is as tall as its
 *   tallest block from the start, and nothing moves as the steps arrive;
 * - `panelOf(visit, skipped)`: fills the panel for a visit, and returns it. `visit` is a
 *   visit from `visitReader` in run.js, and `skipped` says that answer review is off;
 * - `captionOf(visit)`: returns the caption for the arrow into a visit, or the caption
 *   shown before the first step when `visit` is null;
 * - `stopped()`: changes every panel's notes to say that the run stopped.
 *
 * A panel names the step and says what it does. What the step found needs the run's last
 * line, so it shows only once the run has ended.
 */
export function describeStream(board) {
  const note = text => words("p", text, "small muted");
  const notes = [];
  let hasStopped = false;
  function panel(step, key, does) {
    const later = note(WORDS.foundLater), newTab = note(WORDS.newTab);
    notes.push({later, newTab});
    const link = words("a", WORDS.deepDive);
    link.dataset.deepDive = step.deepDive;
    link.href = step.deepDive;
    // why: every line that the status can show lies in the panel from the start, in one
    // place. So the panel keeps the room of the longest, and doesn't grow when the line
    // changes. The lines, in order: running, took, unfinished, and skipped for the review step.
    const status = marked(block("div", "panel-status", words("p", WORDS.stepRunning), words("p", WORDS.stepTook(timeTaken(0))),
      words("p", WORDS.stepUnfinished), step.id === "review" && words("p", WORDS.reviewOff)), "data-panel-status");
    const element = block("div", "stack gap-s-1",
      // why: the place holds a step's number from the start. An empty line would take no
      // room, and the panel would grow when its step came.
      marked(words("p", WORDS.stepPlace(1), "panel-place"), "data-panel-place"), words("h2", step.name), words("p", does),
      status, later, block("p", "", link), newTab);
    element.dataset.visit = key;
    return element;
  }
  const steps = new Map([...board.steps.values()].map(step => [step.id, panel(step, step.id, step.does)]));
  const before = block("div", "stack gap-s-1",
    words("p", WORDS.liveWaiting, "panel-place"), words("h2", WORDS.liveBefore), words("p", WORDS.liveBeforeBody));
  before.dataset.visit = 0;

  // Every caption a visit can get, by its words.
  const lines = new Map();
  const line = text => {
    if (!lines.has(text)) lines.set(text, words("p", text));
    return lines.get(text);
  };
  /** Returns the words of the caption for the arrow into a visit. */
  function captionWords(visit) {
    if (!visit) return WORDS.captionBefore;
    if (!visit.arrow) return WORDS.captionFirst;
    const arrow = board.arrows.get(visit.arrow.arrow);
    if (arrow.leftOut) return WORDS.captionLeftOut;
    return arrow.label || WORDS.tagDraft;
  }
  // why: each caption is made now, so that the part keeps room for its tallest one.
  for (const text of [WORDS.captionBefore, WORDS.captionFirst, WORDS.captionLeftOut, WORDS.tagDraft,
    ...[...board.arrows.values()].filter(arrow => !arrow.leftOut && arrow.label).map(arrow => arrow.label)]) line(text);

  return {
    before,
    panels: [before, ...steps.values()],
    captions: [...lines.values()],
    panelOf(visit, skipped) {
      const element = steps.get(visit.step);
      setText(element.querySelector("[data-panel-place]"), WORDS.stepPlace(visit.place));
      const [running, took, unfinished, off] = element.querySelector("[data-panel-status]").children;
      const line = skipped && off ? off : visit.tookMs !== null ? setText(took, WORDS.stepTook(timeTaken(visit.tookMs)))
        : hasStopped ? unfinished : running;
      for (const other of [running, took, unfinished, off]) other?.toggleAttribute("data-status-now", other === line);
      return element;
    },
    captionOf: visit => line(captionWords(visit)),
    stopped() {
      hasStopped = true;
      for (const {later, newTab} of notes) {
        setText(later, WORDS.foundNever);
        newTab.hidden = true;
      }
    },
  };
}

/**
 * Makes everything the page shows for one run. `recording` is the recording, `visits`
 * its visits from run.js, `board` the loop from loop.js, `chunks` the Map from `chunkIndex`
 * in parts.js, `titles` a Map from each policy document's id to its title, and `answerKey`
 * the question's answer key, or undefined.
 *
 * For a live run, `recording` holds the stream's events, with the answer, the trace and the
 * account records of its `run_finished` line, and `live` is the element from `liveFacts`.
 * A live run has no prices and no date, so its panels show no cost. Its facts are `live`.
 * A chunk that the policy documents don't hold shows as its id, and nothing throws: the
 * live service may hold newer documents than this site.
 *
 * Returns {before, captionBefore, panels, captions, tags, answerText, answerSources, runFacts}:
 * - `before` and `captionBefore`: the panel and the caption shown until the question starts;
 * - `panels`, `captions` and `tags`: one for each visit, in order. A tag is the short text
 *   for the arrow that led to the visit, or null for the first visit;
 * - `answerText`: the answer's words, and whether it is a handoff or a decline;
 * - `answerSources`: the blocks that list the answer's sources;
 * - `runFacts`: the blocks that go under the player: the question's answer key, if it has
 *   one, marked data-answer-key, and the facts of the run, marked data-this-recording. The
 *   facts end with a link to the page "Limits and cost", marked data-cost-page.
 *
 * Throws an Error when the search's chunks, the answer's citations or the answer key name a
 * chunk that policies.json doesn't hold. A draft may cite such an id, and its panel says so.
 */
export function describeRun({recording, visits, board, chunks, titles, answerKey, live = null}) {
  const {trace, answer, header} = recording;
  const lookUps = recording.tool_evidence;
  const date = live ? null : header.run_at.slice(0, 10);
  const stepName = id => board.steps.get(id).name;

  /** Makes a link to a chunk's place among the policies, named by its title and number. */
  const chunkLink = id => live ? citedChunk(chunks, id) : linkToChunk(chunks, id);

  /** Says that a chunk's document is archived, and which document replaced it. */
  function archivedNote(id) {
    const chunk = chunks.get(id);
    if (!chunk?.archived) return null;
    const note = words("span", WORDS.archived);
    if (chunk.replacedBy !== null) appendText(note, ` ${WORDS.replacedBy} ${chunk.replacedBy}.`);
    return note;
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
    if (event.repair_reason) return `${WORDS.tagReason} ${event.repair_reason}`;
    if (arrow.from === "draft") {
      if (!event.draft) return WORDS.tagNoDraft;
      // The arrow carries no draft, only what happened to the reply or to the call.
      if (!isDraft(event.draft)) return WORDS.tagDraftIssue[event.draft.issue] ?? WORDS.tagNoDraft;
      return `${WORDS.tagDraft} · ${carries(event.draft)}`;
    }
    if (event.draft) return isDraft(event.draft) ? carries(event.draft) : WORDS.tagDraftIssue[event.draft.issue] ?? WORDS.tagNoDraft;
    if (arrow.to === "account") return lookedFor(trace.tool_calls[visit.pass - 1]);
    if (arrow.to === "search") {
      const [, added] = searchParts(trace.retrieval_steps[visit.pass - 1].query);
      return added ? `${WORDS.tagQuestion} · ${added}` : WORDS.tagQuestion;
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
    if (arrow.from === "account") return `${WORDS.tagLookUpFailed} ${event.look_up_failure ?? lookUps[from.pass - 1].outcome}`;
    if (arrow.to === "answer") {
      return answer.needs_escalation ? WORDS.tagHandoffDraft : `${WORDS.tagAnswer} · ${citations(answer)}`;
    }
    // why: the live service keeps no ticket request, so a live run's arrow can't say "saved".
    if (arrow.to === "ticket") return live ? WORDS.tagTicketUnkept : WORDS.tagTicket;
    // why: a recording made before every decline kept its reason holds only the decline's kind.
    const reason = trace.escalation_reason ?? (arrow.to === "decline" ? trace.deficiency?.kind : null);
    if (reason && (arrow.to === "decline" || arrow.to === "handoff")) return `${WORDS.tagReason} ${reason}`;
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
      // why: the words follow the arrow the question took next, by its id. Whether the picture
      // draws that arrow says nothing about what this step found.
      const arrow = next && board.arrows.get(next.arrow.arrow);
      const reason = trace.escalation_reason && labelled(WORDS.recordedReason, trace.escalation_reason);
      // why: a recording's ticket request was saved. The live service keeps none, so a live
      // run's ticket request was only written.
      const ticket = live ? WORDS.readTicketUnkept : WORDS.readTicket;
      const byArrow = {
        "read-plan": () => [words("p", WORDS.readOrdinary)],
        "read-ticket": () => [words("p", ticket)],
        "read-handoff": () => [words("p", WORDS.readHandsOff), words("p", arrow.takenWhen), reason],
        "blank-question": () => [words("p", WORDS.readBlank), reason],
      };
      if (!arrow) return [words("p", visit.result.ticket_request ? ticket : WORDS.readOrdinary)];
      return byArrow[arrow.id]?.() ?? [words("p", arrow.takenWhen), reason];
    },
    plan(visit, next) {
      if (!next) return [words("p", WORDS.planEnds)];
      const arrow = board.arrows.get(next.arrow.arrow);
      // why: two arrows lead from here to "Decline", for three reasons. The sentence that the
      // recording kept says which one applied.
      const why = next.step === "decline" && (trace.deficiency?.detail ?? trace.escalation_reason);
      return [words("p", `${WORDS.planNext} ${stepName(next.step)}.`),
        words("p", arrow.leftOut ? arrow.takenWhen : arrow.label, "small muted"),
        why && labelled(WORDS.planDeclineReason, why)];
    },
    account(visit) {
      const lookUp = lookUps[visit.pass - 1], record = visit.result.look_up_record;
      // why: a recording made before a step's result named the failure holds it only as the
      // look-up's outcome.
      const failure = visit.result.look_up_failure ?? lookUp.outcome;
      return [
        words("p", `${WORDS.lookUp} ${keyWords(lookUp.name)}`),
        facts([...Object.entries(lookUp.args).map(([key, value]) => [keyWords(key), value]), [WORDS.outcome, lookUp.outcome]]),
        ...record
          ? [words("h3", WORDS.record), recordFacts(record.data), block("p", "", recordLink(lookUp, WORDS.seeRecord))]
          : [words("p", WORDS.lookUpFailed[failure] ?? WORDS.noRecord)],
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
      const [asked, added] = searchParts(search.query);
      // why: the question is on the page already. So the panel says only what the search
      // added to it, and quotes the whole search only when it isn't the question.
      const searched = asked !== recording.question.question ? [words("p", WORDS.searchedFor), ...quote(search.query)]
        : added ? [labelled(WORDS.searchedWithFacts, added)] : [words("p", WORDS.searchedQuestion)];
      return [
        ...searched,
        words("h3", `${WORDS.chunksToModel} ${count(hits.length)}`), block("ol", "chunks small", hits),
        ...moved.length ? [words("h3", `${WORDS.archivedMoved} ${count(moved.length)}`), block("ul", "chunks small", moved)] : [],
      ];
    },
    draft(visit) {
      const draft = visit.result.draft;
      if (!draft) return [words("p", WORDS.noDraft)];
      if (!isDraft(draft)) return [words("p", WORDS.draftIssue[draft.issue] ?? WORDS.noDraft)];
      return [
        words("p", WORDS.theDraft), ...quote(draft.text, {long: true}),
        words("p", `${WORDS.cites} ${count(draft.citations.length)}`),
        // why: the answer model wrote these ids, and one of them may name no chunk.
        draft.citations.length && block("ul", "chunks small", draft.citations.map(cited => block("li", "", citedChunk(chunks, cited.chunk_id)))),
        words("p", draft.needs_handoff ? WORDS.draftHandsOff : WORDS.draftAnswers),
      ];
    },
    check(visit) {
      const replies = visit.result.checked_replies ?? [];
      const blocks = replies.length ? [] : [words("p", WORDS.nothingToCheck)];
      for (const reply of replies) {
        // why: the recording can give a reason even when the time check stops the call.
        const reasonLabel = {
          repair: WORDS.repairAsked,
          no_time_left: WORDS.repairNoTime,
          rejected: WORDS.failedAfterLastRepair,
        }[reply.verdict] ?? WORDS.tagReason;
        blocks.push(labelled(WORDS.checkVerdict, reply.verdict),
          reply.repair_reason && labelled(reasonLabel, reply.repair_reason),
          reply.handoff_reason && labelled(WORDS.checkDeclines, reply.handoff_reason));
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
        ? labelled(WORDS.reviewFailed, trace.review_failure_reason) : words("p", live ? WORDS.reviewNoneLive : WORDS.reviewNone)];
    },
    answer() {
      const failed = lookUps.filter(lookUp => lookUp.outcome !== "ok").length;
      return [words("p", answer.needs_escalation ? WORDS.handoffOut : WORDS.answerOut),
        failed && words("p", `${WORDS.failedLookUpsNamed} ${count(failed)}`)];
    },
    decline() {
      const reason = trace.escalation_reason ?? trace.deficiency?.kind, detail = trace.deficiency?.detail;
      // why: the reply gives the decline's reason in a sentence, and the recording keeps the
      // same sentence as the decline's detail. After answer review the detail is answer
      // review's own words, which the reply leaves out. So the detail shows only then.
      const apart = detail && !answer.text.includes(detail);
      return [
        reason && labelled(WORDS.declined, reason),
        apart && words("p", reason === "review_rejected" ? WORDS.declineReviewWords : WORDS.declineDetail),
        ...apart ? quote(detail, {long: true}) : [],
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
        // why: the live service keeps no ticket request, so a live run's request has no id,
        // and the panel says that it was kept nowhere.
        words("p", live ? WORDS.ticketUnkept : WORDS.ticketSaved),
        request && facts([[WORDS.ticketAction, request.action],
          ...Object.entries(request.details).map(([key, value]) => [keyWords(key), value]),
          ...live || answer.proposal_id === null ? [] : [[WORDS.ticketId, answer.proposal_id]]]),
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
    // why: a live run's stream holds no prices. The gateway gives the whole run's cost.
    if (!live) pairs.push([WORDS.cost, cost === null ? WORDS.costUnknown : dollars(cost)]);
    return [facts(pairs),
      !live && visit.tokens.length && prices ? words("p", WORDS.priceNote(date, prices.input, prices.output), "small muted") : null];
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
  const total = live ? null : runCost(recording, visits);
  const runFacts = live ? null : facts([
    [WORDS.runDate, date],
    [WORDS.runModel, header.answer_model.name],
    ...header.review_on ? [[WORDS.runReviewModel, header.review_model]] : [],
    [WORDS.runPrompt, header.prompt_version],
    [WORDS.runData, header.data_version],
    [WORDS.runTook, runTimeTaken(visits.reduce((sum, visit) => sum + visit.tookMs, 0)), "data-run-time"],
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
  const costPage = marked(words("a", WORDS.costPage), "data-cost-page");
  costPage.href = "/cost/";
  const below = [
    answerKey && marked(block("div", "stack gap-s-2", keyBlocks(answerKey)), "data-answer-key"),
    live ?? marked(block("div", "stack gap-s-2", words("h2", WORDS.thisRun), runFacts, block("p", "", costPage)), "data-this-recording"),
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
