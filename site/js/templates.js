/**
 * Copies a template that a page's HTML holds, and fills the copy's fields. A deep dive keeps
 * its words in templates, so its script writes values and no words of its own.
 *
 * A template is a template element marked data-template="<name>". A field is an element
 * inside it marked data-field="<name>". Every value reaches the page through text.js, so it
 * shows as text and is never read as markup.
 */
import {setText} from "./text.js";

/**
 * Returns a copy of what the template named `name` holds, not yet in the page. Throws an
 * Error that names the template when the page has none by that name.
 */
export function copy(name) {
  const template = document.querySelector(`template[data-template="${name}"]`);
  if (!template) throw new Error(`The page has no template named ${name}.`);
  return template.content.cloneNode(true);
}

/**
 * Writes `values[name]` into every element under `node` whose data-field is `name`, and
 * returns `node`. A field that `values` doesn't name keeps what it holds.
 */
export function fill(node, values) {
  for (const element of node.querySelectorAll("[data-field]")) {
    if (Object.hasOwn(values, element.dataset.field)) setText(element, values[element.dataset.field]);
  }
  return node;
}
