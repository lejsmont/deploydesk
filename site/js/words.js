/**
 * Every word the site's scripts put on a page, apart from the words of a data file and of
 * the page's own HTML. They are all here so that they can be read and reworded in one
 * place. Each page has a section: `WORDS` for the home page, `POLICY_WORDS` for the Policies
 * page, `RECORD_WORDS` for the Account records page, and `SOURCE_WORDS` for what those two
 * pages share. A deep dive's words are in its own HTML. Its script takes from here only
 * what must read as on the home page: a chunk's name, the labels of "This recording", a
 * step's name, the time a step took, what a question's model calls cost, and the labels of
 * a look-up and of a ticket request.
 *
 * A name ending in a colon is a label: the script puts a value after it. A function takes
 * the values and returns the whole sentence.
 */

const NUMBER = new Intl.NumberFormat("en-GB");

/** Returns a whole number with commas between its thousands: 3403 gives "3,403". */
export function count(number) {
  return NUMBER.format(number);
}

/** Returns a place in a ranking as a word: 1 gives "1st", 30 gives "30th". */
export function ordinal(number) {
  const lastTwo = number % 100;
  const ending = lastTwo >= 11 && lastTwo <= 13 ? "th" : {1: "st", 2: "nd", 3: "rd"}[number % 10] ?? "th";
  return `${number}${ending}`;
}

/**
 * Turns a record's key into words: "signed_order_form" gives "Signed order form".
 * why: a key joined by underscores is a name from the code, which a visitor shouldn't have to read.
 */
export function keyWords(key) {
  const words = key.replaceAll(/[_-]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * Says whether two phrases say the same thing: they hold the same words once capital letters
 * and a leading "A", "An" or "The" are set aside. "A question" and "The question" do.
 */
export function sayTheSame(first, second) {
  const bare = phrase => phrase.trim().toLowerCase().replace(/^(?:an?|the)\s+/, "");
  return bare(first) === bare(second);
}

/** Returns an amount of dollars as the page shows it: 0.009216 gives "$0.009216". */
export function dollars(amount) {
  // why: one model call costs a fraction of a cent. Six decimal places show one millionth of
  // a dollar, which is what a single token costs at these prices.
  return amount === 0 ? "$0" : `$${amount.toFixed(6)}`;
}

/**
 * Returns the time a step took as every page shows it: 108 gives "108 ms". A step that
 * took less than one millisecond gives "under 1 ms", because "0 ms" would say it took no
 * time at all.
 */
export function timeTaken(ms) {
  return ms === 0 ? WORDS.underOneMs : WORDS.ms(ms);
}

/**
 * Returns the time that all the steps of a run took together, as every page shows it:
 * 9,314 gives "9,314 ms". A total of 0 gives "under 1 ms each".
 * why: a recording notes when each event happened, in whole milliseconds since the run
 * began, rounded down. A step whose start and finish fall in the same millisecond took
 * under 1 ms. So a total of 0 says only that each step did. Together the steps may have
 * taken more.
 */
export function runTimeTaken(ms) {
  return ms === 0 ? WORDS.underOneMsEach : WORDS.ms(ms);
}

// ---------------------------------------------------------------------------------------
// The loop's 11 steps, for a deep dive: each step's id in a recording, its kind and its
// name. A deep dive draws the path that a recorded question took from this list. The kind
// sets a step's colour: "plan", "work", "check" or "end".
// why: the home page's HTML holds the same names, and a deep dive can't read another page.
// A test holds both to the design's storyboard, so a step is renamed in all three or the
// test fails. Each line is JSON, so that the test can read the list.
export const LOOP_STEPS = [
  {"id": "read", "kind": "check", "name": "Read the question"},
  {"id": "plan", "kind": "plan", "name": "Plan the next step"},
  {"id": "account", "kind": "work", "name": "Look up the account"},
  {"id": "search", "kind": "work", "name": "Search the policies"},
  {"id": "draft", "kind": "work", "name": "Write a draft"},
  {"id": "check", "kind": "check", "name": "Check the result"},
  {"id": "review", "kind": "check", "name": "Review, if switched on"},
  {"id": "answer", "kind": "end", "name": "Answer, or a handoff that the draft wrote"},
  {"id": "decline", "kind": "end", "name": "Decline"},
  {"id": "handoff", "kind": "end", "name": "Hand off"},
  {"id": "ticket", "kind": "end", "name": "Hand off, with a ticket request"}
];

// ---------------------------------------------------------------------------------------
// The home page.

/** Returns the end of a chunk's name, after its policy's title: 1 gives ", chunk 1". */
const chunkNumber = number => `, chunk ${number}`;

export const WORDS = {
  // The controls.
  place: (place, total) => `Step ${place} of ${total}`,
  notStarted: "Not started",
  // The live region, read out by a screen reader.
  liveStep: (place, total, name) => `Step ${place} of ${total}: ${name}.`,
  liveSkipped: (place, total, name) => `Step ${place} of ${total}: ${name}. Answer review was off, so this step was skipped.`,

  // The caption under the loop, and the tags on the arrows.
  captionBefore: "Nothing has moved yet.",
  captionFirst: "The question arrives.",
  captionLabel: label => `${label}:`,
  tagQuestion: "The question",
  tagTicket: "Ticket request saved",
  tagRecord: "The record of",
  tagLookUpFailed: "Look-up failed:",
  tagChunks: "Chunks:",
  tagRecords: "Account records:",
  tagDraft: "The draft",
  tagNoDraft: "No draft",
  // What a draft's arrow carries when it carries no draft: the answer model's reply couldn't
  // be used, or the call for it never returned one. Each key is a value a recording can hold.
  tagDraftIssue: {
    unreadable: "A reply that can't be read",
    cut_off: "A reply that was cut off",
    missing_citations: "A reply that cites no chunk",
    no_time_left: "No time left for the call",
    model_call_failed: "The call failed",
  },
  tagCitations: "Citations:",
  tagDraftHandsOff: "hands off",
  tagAnswer: "The answer",
  tagHandoffDraft: "The handoff that the draft wrote",
  tagReason: "Reason:",

  // The step panel.
  panelBefore: "The question is ready",
  panelBeforeBody: "Press Play to watch DeployDesk answer this question. Press Continue to move one step at a time.",
  found: "What this step found",
  deepDive: "How does this step work?",
  took: "Took",
  underOneMs: "under 1 ms",
  underOneMsEach: "under 1 ms each",
  ms: number => `${count(number)} ms`,
  modelCalls: "Model calls",
  tokens: "Tokens",
  tokensInOut: (input, output) => `${count(input)} in, ${count(output)} out`,
  tokensUnknown: "not known",
  cost: "Cost",
  costUnknown: "not known",
  priceNote: (date, input, output) =>
    `Cost is the tokens times the model's prices on ${date}: $${input} for a million tokens in, $${output} for a million out.`,
  showAll: "Show all of it",
  showLess: "Show less",

  // What each step found.
  readTicket: "It found a request for a change. So it saved a ticket request, and handed the question off.",
  readHandsOff: "It found a reason to hand the question off at once.",
  readBlank: "It found a blank question. So DeployDesk declines at once, before any search or model call.",
  readOrdinary: "It found a question that isn't blank, with no request for a change and no hostile wording. So the loop goes on.",
  planNext: "It chose the next step:",
  planEnds: "It ended the question here.",
  // Under "It chose the next step: Decline.": the sentence that the recording kept.
  planDeclineReason: "The reason it recorded:",
  lookUp: "Look-up:",
  outcome: "Outcome",
  record: "The record it returned",
  noRecord: "It returned no record.",
  // Why a look-up failed. Each key is a value a recording can hold.
  lookUpFailed: {
    not_found: "It returned no record: the account records hold none with this id.",
    ambiguous: "It returned no record: more than one record has this id, and it can't tell which one is meant.",
    stale: "It returned no record: the record with this id is out of date.",
    unavailable: "It returned no record: the account records couldn't be read.",
    timeout: "It returned no record: the look-up took too long.",
  },
  seeRecord: "See this record among the account records",
  searchedFor: "It searched for:",
  searchedQuestion: "It searched for the question as asked.",
  searchedWithFacts: "It searched for the question, with these account facts added:",
  chunksToModel: "Chunks handed to the answer model:",
  chunk: (title, number) => `${title}${chunkNumber(number)}`,
  // The end of a chunk's name alone. A tile of the deep dive's board cuts a long title
  // short, and still shows the number after it.
  chunkNumber,
  places: (meaning, words) => `${meaning} by meaning, ${words} by words`,
  noPlace: "not ranked",
  archived: "Archived.",
  replacedBy: "Replaced by:",
  archivedMoved: "Archived chunks that DeployDesk moved below the current ones:",
  moved: (from, to) => `Search ranked it ${ordinal(from)}. DeployDesk moved it to ${ordinal(to)}.`,
  noChunks: "The search found no chunks.",
  theDraft: "The draft:",
  noDraft: "The answer model returned no draft.",
  // What happened when the step holds no draft. Each key is a value a recording can hold.
  draftIssue: {
    unreadable: "The answer model replied, but its reply can't be read as a draft.",
    cut_off: "The answer model's reply was cut off at its length limit, so it holds no whole draft.",
    missing_citations: "The answer model's reply cites no chunk, and doesn't hand the question off, so it fails the check.",
    no_time_left: "No time was left to start the answer model's call, so no draft was written.",
    model_call_failed: "The call to the answer model failed, so no draft was written.",
  },
  cites: "Chunks it cites:",
  // Beside an id that a draft cites, when the policy documents hold no chunk with that id.
  noSuchChunk: "The policy documents hold no chunk with this id.",
  draftHandsOff: "The draft says that a billing specialist must answer.",
  draftAnswers: "The draft doesn't hand the question off.",
  checkVerdict: "The check's verdict:",
  nothingToCheck: "It had no draft to check.",
  repairAsked: "It asked the answer model for a repair. Reason:",
  repairNoTime: "A repair was due, but no time was left to start it. Reason:",
  // Under a reply with the verdict "rejected": the check asks for no repair after it.
  failedAfterLastRepair: "The reply failed the check. Reason:",
  // Under the same reply: where the check sends the question, and the reason it recorded.
  checkDeclines: "So the check sent the question to Decline. Recorded reason:",
  handoffReason: "Code handed the question off. Recorded reason:",
  reviewOff: "Answer review was off for this run, so the checked draft went straight out.",
  reviewVerdict: "Answer review's verdict:",
  reviewReason: "Its reason:",
  reviewFailed: "Answer review failed. Recorded reason:",
  reviewNone: "The recording holds no answer review for this step.",
  answerOut: "The checked draft went out as the answer. It shows under \"The answer\".",
  handoffOut: "The checked draft went out as a handoff. It shows under \"The answer\".",
  // After either: the reply ends with one sentence for each of these look-ups.
  failedLookUpsNamed: "At its end, the reply names each look-up that failed. Failed look-ups:",
  declined: "DeployDesk declined. Recorded reason:",
  // Over the decline's detail, when the reply doesn't hold it.
  declineReviewWords: "What answer review said about the draft:",
  declineDetail: "The detail it recorded:",
  reply: "The reply:",
  recordedReason: "Recorded reason:",
  ticketSaved: "The ticket request it saved:",
  ticketId: "Ticket request id",
  ticketAction: "Action",

  // The answer.
  isHandoff: "DeployDesk handed this question off: a billing specialist must answer it.",
  isDecline: "DeployDesk declined: it couldn't answer this question.",
  sources: "Its sources",
  citedChunks: "Chunks it cites:",
  recordsRead: "Account records it read:",
  subscriptionOf: "The subscription of",
  invoice: "Invoice",
  answerKey: "The answer key",
  answerKeyIntro: "This question is one of the frozen 53 eval questions, which never change. Its answer key says what a good answer must do.",
  keyDocuments: "Use these documents",
  keyChunks: "Find these chunks",
  keyHandoff: "Hand off",
  keyLookUps: "Make these look-ups",
  yes: "Yes",
  no: "No",
  none: "None",
  thisRun: "This recording",
  runDate: "Recorded on",
  runModel: "Answer model",
  runReviewModel: "Answer-review model",
  runPrompt: "Prompt version",
  runData: "Data version",
  runTook: "All steps took",
  runCost: "All steps cost",
  // The link under the facts of a run, to the page "Limits and cost". The menu leads to that
  // page too, with its link "Cost".
  costPage: "See the limits on one question, and what each recorded question cost",

  // When the page can't play.
  failed: "The recording could not load",

  // A live run, while its steps arrive. The step panel then names the step on screen, and
  // shows what each step found only once the whole run is on the page.
  stepPlace: place => `Step ${place}`,
  liveWaiting: "Waiting",
  liveStepNow: (place, name) => `Step ${place}: ${name}.`,
  liveSkippedNow: (place, name) => `Step ${place}: ${name}. Answer review is off, so this step is skipped.`,
  liveBefore: "The run has started",
  liveBeforeBody: "DeployDesk has the question. Its first step shows here as soon as it starts.",
  // The player's name for a screen reader while it plays a live run.
  livePlayer: "The loop, playing one live question",
  // What a screen reader says when a live run's answer shows.
  liveEnded: "The run has ended. Its answer shows under \"The answer\".",
  stepRunning: "This step is running now.",
  stepUnfinished: "The run stopped before this step finished.",
  stepTook: time => `This step took ${time}.`,
  foundLater: "What this step found shows here when the run ends.",
  foundNever: "The run stopped, so the page can't show what this step found.",
  newTab: "Until the run ends, a link to a step opens in a new tab, so that the run stays on this page.",
  // The caption for a path that the picture draws only when a question takes it.
  captionLeftOut: "A path that the picture shows only when a question takes it. When the run ends, this caption says why this question took it.",
  // A request for a change in live mode. The live service writes its ticket request and
  // keeps it nowhere, so these stand where a recording's words say "saved".
  tagTicketUnkept: "Ticket request, kept nowhere",
  readTicketUnkept: "It found a request for a change. So it wrote a ticket request, and handed the question off. Live mode keeps no ticket requests, so this one is kept nowhere.",
  ticketUnkept: "The ticket request that DeployDesk wrote, which is not saved in live mode to reduce cost:",
  reviewNoneLive: "This run holds no answer review for this step.",

  // The facts of a live run.
  thisLiveRun: "This run",
  runReview: "Answer review",
  on: "On",
  off: "Off",
  noModel: "None was called",
  liveRunCost: "The run cost",
  allowanceLeft: "Allowance left",
  pricesDate: "Model prices as of",
  costUnmeasured: "The run's tokens couldn't all be measured, so it was charged the amount set aside for it.",
  // Under "The answer", when a live run stopped before its answer.
  noAnswer: "This run gave no answer.",

  // On a deep dive's path: the tag on "Review, if switched on" when answer review was off.
  // The home page's HTML holds the same word.
  stepOff: "off",
};

// ---------------------------------------------------------------------------------------
// The Policies page. It also uses the home page's `chunk`, `archived` and `replacedBy`, so
// a chunk and an archived document read the same on both pages.

export const POLICY_WORDS = {
  // The counts at the top read "Documents: 30. Chunks: 79."
  documents: "Documents:",
  chunks: "Chunks:",
  // The name a screen reader gives the list of links to the documents.
  documentList: "The policy documents",
  replaces: "Replaces:",
  summaryLine: "Summary line:",
};

// ---------------------------------------------------------------------------------------
// The Account records page. It also uses the home page's `subscriptionOf` and `invoice`, so
// a record has the same name on both pages.

// The days after which a record is out of date: older than the newest record in its file by
// more than this, and a look-up stops.
// why: DeployDesk's code sets this number, and the page can't read the code. A test fails
// when the two differ. Change it only there, then here.
export const MAX_RECORD_AGE_DAYS = 90;

export const RECORD_WORDS = {
  subscriptions: "Subscriptions",
  invoices: "Invoices",
  ticketTemplate: "Ticket template",
  ticketTemplateIntro: "When a billing specialist approves a ticket request, DeployDesk makes the ticket from these fields, the request and, if the question names one, the customer's id.",
  failures: "Records that make a look-up fail",
  failuresIntro: "Tests point a look-up at these records, to check what DeployDesk does when a look-up fails. DeployDesk's own look-ups never read them.",
  oneId: "Two records with one id",
  oneIdIntro: "A look-up that finds two records stops, because it can't tell which one is meant. Ids match whatever their capital letters.",
  outOfDate: "Out of date",
  outOfDateIntro: days => `A look-up stops when its record is more than ${count(days)} days older than the newest record in its file.`,
  // Under each record in "Out of date": "Days older than the newest record in its file: 91. Out of date."
  daysOlder: "Days older than the newest record in its file:",
  isOutOfDate: "Out of date.",
  notOutOfDate: "Not out of date.",
  // When the page can't show a record.
  noFile: file => `The account records hold no file named ${file}.`,
  noDate: "A record's date could not be read.",
};

// ---------------------------------------------------------------------------------------
// What the Policies page and the Account records page share.

export const SOURCE_WORDS = {
  // The lines that end each page.
  dataVersion: version => `Data version: ${version}.`,
  sameData: "The home page's recordings were made from this same data.",
  newestRecording: date => `Newest recording: ${date}.`,
  // When the page can't fill itself.
  failed: "The page's data could not load",
};
