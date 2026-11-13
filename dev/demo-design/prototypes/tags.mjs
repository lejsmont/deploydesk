/**
 * Return the tag for what one arrow carries, such as "Question · Chunks: 8 · plan=Growth".
 *
 * `carried` is an arrow_taken event's `carries`. Each field adds its parts, in order, and an
 * empty list adds none. The text comes from the data alone, never from the arrow's id, so a new
 * arrow needs no new code. It's a module of its own so that tools/test-prototype-tags.mjs can
 * test it in Node.
 */
export function carriedText(carried) {
  const parts = [];
  const simple = value => value === null ? "none" : typeof value === "boolean" ? (value ? "yes" : "no") : String(value);
  for (const [key, value] of Object.entries(carried)) {
    if (key === "question") {
      parts.push("Question");
    } else if (key === "tool_evidence") {
      for (const record of value) {
        const data = record.data;
        parts.push(data?.plan ? `plan=${data.plan}` : data ? Object.entries(data).map(([name, fact]) => `${name}=${simple(fact)}`).join(", ") : `${record.name}: ${record.outcome}`);
      }
    } else if (key === "trace") {
      for (const [field, fact] of Object.entries(value)) {
        if (field === "retrieved_chunk_ids") parts.push(`Chunks: ${fact.length}`);
        else if (field === "retrieval_steps") {
          for (const search of fact) {
            if (search.query !== undefined) {
              // why: After a look-up, DeployDesk adds the account's facts to the search query,
              // after this label (src/deploydesk/answer.py). The tag shows those facts.
              const observed = search.query.split(/Observed account facts:\s*/i)[1];
              parts.push(observed?.trim() || "Question");
            }
            if (search.hits) parts.push(`Chunks: ${search.hits.length}`);
          }
        } else if (field === "tool_calls") {
          for (const call of fact) {
            if (call.name) parts.push(call.name.replaceAll("_", " "));
            if (call.args) parts.push(...Object.entries(call.args).map(([name, argument]) => `${name}=${argument}`));
            if (call.outcome) parts.push(`Outcome: ${call.outcome}`);
          }
        } else parts.push(`${field.replaceAll("_", " ")}: ${Array.isArray(fact) ? fact.map(simple).join(", ") : simple(fact)}`);
      }
    } else if (key === "answer") {
      for (const [field, fact] of Object.entries(value)) {
        if (field === "text") parts.push("Draft");
        else if (field === "citations") parts.push(`Citations: ${fact.length}`);
        else if (field === "needs_escalation") parts.push(`Handoff: ${simple(fact)}`);
        else parts.push(`${field.replaceAll("_", " ")}: ${simple(fact)}`);
      }
    } else parts.push(`${key.replaceAll("_", " ")}: ${simple(value)}`);
  }
  return parts.join(" · ");
}
