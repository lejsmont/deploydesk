/**
 * Builds the small parts that more than one page shows: a block with its children, a line of
 * words, a value from a data file, a record's fields as a list of facts, and a link to the
 * record that a look-up read.
 *
 * Every value from a data file reaches the page through text.js, so it shows as text and is
 * never read as markup.
 * why: the home page's step panel and the Account records page both show a record through
 * `recordFacts`. So one record reads the same on both pages.
 */
import {textElement} from "./text.js";
import {WORDS, keyWords} from "./words.js";

/** Makes an element with a class and children. A child that is null or false is left out. */
export function block(tag, className, ...children) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.append(...children.flat(Infinity).filter(child => child !== null && child !== false && child !== undefined && child !== 0));
  return element;
}

/** Makes an element that holds one value as text. */
export function words(tag, value, className = "") {
  const element = textElement(tag, value);
  if (className) element.className = className;
  return element;
}

/**
 * Marks an element with an attribute, and returns it.
 * why: a test finds a part of the page by its mark, so the words in it can change.
 */
export function marked(element, mark) {
  element.toggleAttribute(mark, true);
  return element;
}

/** Makes a value from a data file, in the monospace font. */
export const data = value => words("span", value, "data");

/** Makes a paragraph of the page's own words, followed by a value from a data file. */
export function labelled(label, value) {
  const paragraph = words("p", `${label} `);
  paragraph.append(data(value));
  return paragraph;
}

/**
 * Makes a list of facts from [name, value] pairs. A name is the page's own words. A pair's
 * third item, if it has one, is an attribute that marks the value.
 * why: a test finds a value by its mark, so the words beside it can change.
 */
export function facts(pairs) {
  return block("dl", "facts", pairs.map(([name, value, mark]) => {
    const cell = words("dd", value);
    return [words("dt", name), mark ? marked(cell, mark) : cell];
  }));
}

/**
 * Makes a list of facts from a record: each key turned into words, beside its value exactly
 * as the data file stores it. A list or a record inside the record shows as its JSON text.
 */
export const recordFacts = record => facts(Object.entries(record).map(([key, value]) => [keyWords(key), value]));

/**
 * Makes a link to the record that one look-up read, at its place on the Account records
 * page, or returns null when the look-up read none. `lookUp` is one item of a recording's
 * `tool_evidence`. The link reads `label`. Without a label it reads the record's name, such
 * as "The subscription of" and the customer's id.
 * why: the home page and the deep dives make the same link, so both lead to the same place.
 * The Account records page gives a record that address, and a browser check follows it.
 */
export function recordLink(lookUp, label) {
  if (lookUp.outcome !== "ok") return null;
  const {invoice_id: invoice, customer_id: customer} = lookUp.args;
  const [place, name, id] = invoice !== undefined
    ? [`invoice-${invoice}`, WORDS.invoice, invoice] : [`subscription-${customer}`, WORDS.subscriptionOf, customer];
  const link = words("a", label ?? `${name} `);
  if (!label) link.append(data(id));
  link.href = `/account-records/#${encodeURI(place)}`;
  return link;
}
