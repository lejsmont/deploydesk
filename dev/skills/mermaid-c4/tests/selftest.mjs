#!/usr/bin/env node
/**
 * selftest.mjs — proves the check discriminates.
 *
 * A checker that passes everything is worse than no checker, because it grants
 * confidence it has not earned. Each fixture below must produce a specific rule,
 * and the good fixture must produce nothing. Run this after changing verify.mjs.
 *
 *   node tests/selftest.mjs
 */
import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const verify = path.join(here, "..", "tools", "verify.mjs");

const EXPECTATIONS = [
  { fixture: "bad-colours.mmd", mustFire: ["COLOUR", "BOUNDARY-FILL"],
    because: "pale fills and a filled boundary are the dark-mode failure" },
  { fixture: "bad-syntax.mmd", mustFire: ["RESERVED-ID", "BRACE-IN-LABEL", "DOTTED-EDGE-SYNTAX"],
    because: "each of these stops the diagram rendering at all" },
  { fixture: "bad-cvd.mmd", mustFire: ["COLOUR-CVD"],
    because: "slate and plum are one colour for a protanope" },
  { fixture: "bad-native-c4.mmd", mustFire: ["C4-NATIVE"],
    because: "native C4 has no layout engine" },
  { fixture: "good.md", mustFire: [], mustPass: true,
    because: "a correct diagram must not be flagged" },
];

function run(file) {
  try {
    const out = execFileSync("node", [verify, "--json", path.join(here, "fixtures", file)],
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
    return { ok: true, data: JSON.parse(out) };
  } catch (err) {
    if (err.stdout) return { ok: false, data: JSON.parse(err.stdout) };
    throw err;
  }
}

let failures = 0;
for (const e of EXPECTATIONS) {
  const { ok, data } = run(e.fixture);
  const d = data.diagrams[0];
  const fired = new Set(d.lint.map((l) => l.rule));
  const geo = d.geometry || {};
  if (geo.crossings?.length) fired.add("CROSSING");
  if (geo.labelOnNode?.length) fired.add("LABEL-ON-NODE");
  if (geo.edgeThroughNode?.length) fired.add("EDGE-THROUGH-NODE");
  if (d.renderError) fired.add("RENDER-ERROR");

  const missing = e.mustFire.filter((r) => !fired.has(r));
  const problems = [];
  if (missing.length) problems.push(`did not fire: ${missing.join(", ")}`);
  if (e.mustPass && !ok) {
    problems.push(`should pass but reported: ${[...fired].join(", ") || "unknown"}`);
  }
  if (!e.mustPass && ok) problems.push("should have failed but passed");

  if (problems.length) {
    failures++;
    console.log(`FAIL  ${e.fixture}`);
    for (const p of problems) console.log(`        ${p}`);
    console.log(`        fired: ${[...fired].join(", ") || "nothing"}`);
  } else {
    console.log(`ok    ${e.fixture.padEnd(22)} ${e.because}`);
  }
}

console.log(`\n${EXPECTATIONS.length - failures}/${EXPECTATIONS.length} expectations met.`);
process.exit(failures ? 1 : 0);
