/**
 * Fills the Account records page from fixtures.json: the subscriptions, the invoices, the
 * ticket template, and the records that make a look-up fail. The page's own files hold none
 * of a record's values.
 *
 * Every record has an address:
 * - a subscription: /account-records/#subscription-<customer id>;
 * - an invoice: /account-records/#invoice-<invoice id>;
 * - the ticket template: /account-records/#ticket-template;
 * - a record that makes a look-up fail: #<part>-<kind>-<id>-<n>, where <part> is "one-id"
 *   or "out-of-date", <kind> is "subscription" or "invoice", and <n> is the record's place
 *   in its file, counted from 1. Two of those records share an id on purpose, so the place
 *   keeps their addresses apart.
 * The section that holds the records that make a look-up fail has an address too:
 * /account-records/#look-up-fails.
 * The home page and the deep dives link to the first two, and the deep dive "Look up the
 * account" links to that section. So those three must stay as they are.
 *
 * What a test can read on the page, besides what sources.js sets:
 * - data-record: each record, and the ticket template;
 * - data-out-of-date-rule: the sentence that names the days after which a record is out of
 *   date;
 * - data-days-older and data-age-verdict: under a record in "Out of date", how many days
 *   older it is than the newest record in its file, and whether that makes it out of date.
 */
import {block, data, marked, recordFacts, words} from "./parts.js";
import {fillPage} from "./sources.js";
import {MAX_RECORD_AGE_DAYS, RECORD_WORDS, WORDS, count} from "./words.js";

// The two kinds of record a look-up reads: the file that holds each kind, the field that
// holds a record's id, the start of its address, and the words before its id in its name.
// why: this list stays in code, because a new kind of record needs a heading and a name
// that a person has reviewed. A new record of either kind is a line in the data file.
const KINDS = [
  {file: "subscriptions.json", idField: "customer_id", address: "subscription", name: WORDS.subscriptionOf},
  {file: "invoices.json", idField: "invoice_id", address: "invoice", name: WORDS.invoice},
];
const TICKET_TEMPLATE = "ticket-create.json";
// The address of the section that holds the records that make a look-up fail.
const FAILURES_ADDRESS = "look-up-fails";
// The folders of records that make a look-up fail, and the start of each one's addresses.
const ONE_ID = {folder: "tool-failures/ambiguous/", address: "one-id"};
const OUT_OF_DATE = {folder: "tool-failures/stale/", address: "out-of-date"};

const MS_IN_A_DAY = 24 * 60 * 60 * 1000;

/**
 * Returns what fixtures.json holds for one file of account records: a list of records, or
 * the ticket template. Throws an Error that names the file when fixtures.json lacks it.
 */
function heldIn(fixtures, file) {
  if (!Object.hasOwn(fixtures, file)) throw new Error(RECORD_WORDS.noFile(file));
  return fixtures[file];
}

/**
 * Takes the records of one file. Returns a function from a record to the whole days
 * between its date and the newest date in that file.
 * why: a look-up measures a record's age against the newest record in its own file, never
 * against today, so the same records give the same result on any day.
 * Throws an Error for a record whose date can't be read.
 */
function daysOlderIn(records) {
  // why: a date written as year-month-day is read as midnight UTC, so two dates are always
  // a whole number of days apart.
  const dates = records.map(record => Date.parse(record.as_of));
  if (!dates.every(Number.isFinite)) throw new Error(RECORD_WORDS.noDate);
  const newest = Math.max(...dates);
  return record => (newest - Date.parse(record.as_of)) / MS_IN_A_DAY;
}

/**
 * Makes one record: its name, an optional note, then its fields as the home page's step
 * panel shows them. `heading` is the tag of the name, which depends on the section.
 */
function recordBox(kind, record, address, heading, note = null) {
  const box = block("div", "box stack gap-s-1 place",
    block(heading, "place-name", `${kind.name} `, data(record[kind.idField])), note, recordFacts(record));
  box.id = address;
  return marked(box, "data-record");
}

/** Lays records side by side where the page has the room. */
const side = boxes => block("div", "grid grid-wide", boxes);

/** Takes what fixtures.json holds, and returns the blocks that show it. */
function build(fixtures) {
  const ordinary = KINDS.map(kind => heldIn(fixtures, kind.file).map(record =>
    recordBox(kind, record, `${kind.address}-${record[kind.idField]}`, "h3")));

  const ticket = marked(block("div", "box place", recordFacts(heldIn(fixtures, TICKET_TEMPLATE))), "data-record");
  ticket.id = "ticket-template";

  /** Makes the records of one failure folder, with the note that `noteFor` gives each one. */
  const failing = (part, noteFor = () => () => null) => KINDS.flatMap(kind => {
    const records = heldIn(fixtures, `${part.folder}${kind.file}`), note = noteFor(records);
    return records.map((record, index) => recordBox(kind, record,
      `${part.address}-${kind.address}-${record[kind.idField]}-${index + 1}`, "h4", note(record)));
  });

  /** Says how many days older a record is than the newest in its file, and what follows. */
  const ageNote = records => {
    const daysOlder = daysOlderIn(records);
    return record => {
      const days = daysOlder(record);
      return block("p", "small",
        `${RECORD_WORDS.daysOlder} `, marked(words("span", count(days)), "data-days-older"), ". ",
        marked(words("span", days > MAX_RECORD_AGE_DAYS ? RECORD_WORDS.isOutOfDate : RECORD_WORDS.notOutOfDate), "data-age-verdict"));
    };
  };

  const failures = block("section", "stack gap-s1",
    block("div", "stack gap-s-1", words("h2", RECORD_WORDS.failures), words("p", RECORD_WORDS.failuresIntro)),
    block("section", "stack gap-s0",
      words("h3", RECORD_WORDS.oneId), words("p", RECORD_WORDS.oneIdIntro), side(failing(ONE_ID))),
    block("section", "stack gap-s0",
      words("h3", RECORD_WORDS.outOfDate),
      marked(words("p", RECORD_WORDS.outOfDateIntro(MAX_RECORD_AGE_DAYS)), "data-out-of-date-rule"),
      side(failing(OUT_OF_DATE, ageNote))));
  failures.id = FAILURES_ADDRESS;

  return [
    block("section", "stack gap-s0", words("h2", RECORD_WORDS.subscriptions), side(ordinary[0])),
    block("section", "stack gap-s0", words("h2", RECORD_WORDS.invoices), side(ordinary[1])),
    block("section", "stack gap-s0",
      words("h2", RECORD_WORDS.ticketTemplate), words("p", RECORD_WORDS.ticketTemplateIntro), side(ticket)),
    failures,
  ];
}

fillPage(document.querySelector("[data-source-page]"), ["/data/fixtures.json"], build);
