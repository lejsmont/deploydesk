/**
 * Check the arrow tags in Node, without a browser.
 *
 * For each arrow in the sample run, every field it carries must show in its tag. The arrow into
 * the draft must show its chunks and its look-up record, and a search query's account facts must
 * show. Stops at the first failure, with an assertion error naming it.
 */
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {carriedText} from "../prototypes/tags.mjs";

const run = JSON.parse(await readFile(new URL("../prototypes/sample-run.json", import.meta.url)));
const arrows = run.events.filter(event => event.event === "arrow_taken");
for (const {carries} of arrows) {
  const tag = carriedText(carries);
  assert.ok(tag, "Every saved arrow needs a carried-data tag.");
  // why: Each top-level field must contribute even when another field already supplied text.
  for (const [field, value] of Object.entries(carries)) {
    assert.ok(tag.includes(carriedText({[field]: value})), `Tag omitted carried field ${field}.`);
  }
}
const draft = arrows.find(event => event.carries.trace?.retrieved_chunk_ids && event.carries.tool_evidence);
assert.ok(draft, "The sample must carry both policy chunks and a look-up record into drafting.");
const draftTag = carriedText(draft.carries);
assert.ok(draftTag.includes(`Chunks: ${draft.carries.trace.retrieved_chunk_ids.length}`), "Draft tag omitted chunks.");
for (const record of draft.carries.tool_evidence) assert.ok(draftTag.includes(`plan=${record.data.plan}`), "Draft tag omitted the look-up record.");
assert.equal(carriedText({trace: {retrieval_steps: [{query: "A different question\n\nObserved account facts: plan=Scale, seats=17"}]}}), "plan=Scale, seats=17");
assert.equal(carriedText({trace: {retrieval_steps: [{query: "Another question"}]}}), "Question");
console.log(`Arrow tags checked: ${arrows.length}.`);
