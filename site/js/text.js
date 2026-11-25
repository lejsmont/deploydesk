/**
 * Puts a value from the site's data files into a page as text.
 *
 * why: the data holds words that DeployDesk read, and one account record holds an instruction
 * planted to mislead it. A browser must show such a value letter for letter, and never read
 * it as markup. So every value a page takes from a data file goes through this module, which
 * only ever makes text nodes.
 */

// why: a browser runs the text inside these two elements, as a script or as style rules,
// instead of showing it. So no value from a data file may go into one.
const RUNS_ITS_TEXT = new Set(["script", "style"]);

/** Stops when `element` is one that runs its text instead of showing it. */
function refuseElementThatRunsText(element) {
  if (RUNS_ITS_TEXT.has(element.localName)) {
    throw new TypeError(`A <${element.localName}> element runs its text, so it can't show a value.`);
  }
}

/**
 * Takes any value from a data file, and returns the text that a page shows for it.
 *
 * A string comes back unchanged. A number, `true`, `false`, `null`, a list or a record comes
 * back as its JSON text, with a list or a record indented by two spaces.
 *
 * Throws a TypeError for `undefined`, which no data file can hold. A record that lacks the
 * field a page asked for gives `undefined`, so a misspelt field name stops here.
 */
export function textOf(value) {
  if (typeof value === "string") return value;
  const text = JSON.stringify(value, null, 2);
  if (text === undefined) {
    throw new TypeError("This value is missing, or isn't one a data file can hold.");
  }
  return text;
}

/**
 * Takes an element and any value from a data file. Replaces everything inside the element
 * with the value's text, as `textOf` gives it, and returns the element.
 *
 * Throws a TypeError for a script or style element.
 */
export function setText(element, value) {
  refuseElementThatRunsText(element);
  element.textContent = textOf(value);
  return element;
}

/**
 * Takes an element and any value from a data file. Adds the value's text after whatever the
 * element already holds, and returns the element.
 *
 * Throws a TypeError for a script or style element.
 */
export function appendText(element, value) {
  refuseElementThatRunsText(element);
  element.append(document.createTextNode(textOf(value)));
  return element;
}

/**
 * Takes a tag name, such as "p" or "dd", and any value from a data file. Returns a new
 * element of that kind, not yet in the page, that holds the value's text.
 *
 * Throws a TypeError for the tag names "script" and "style".
 */
export function textElement(tagName, value) {
  return setText(document.createElement(tagName), value);
}
