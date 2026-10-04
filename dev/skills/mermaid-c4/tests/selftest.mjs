#!/usr/bin/env node
/**
 * selftest.mjs — checks that the checker tells good diagrams from bad ones.
 *
 * A checker that passes everything is worse than none: it gives confidence it
 * has not earned. Each broken sample below must be caught by the rules named
 * for it, and the correct sample must pass. Run this after changing verify.mjs.
 *
 *   npm test    (or: node tests/selftest.mjs)
 */
import { execFileSync, spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const verify = path.join(here, "..", "tools", "verify.mjs");

// Each sample, the rules it must trigger, and why that failure matters.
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

/**
 * Runs the checker on one sample with --json and returns its parsed report. The
 * checker exits 1 when a diagram fails, so a failing run's report is read from
 * the error.
 */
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
  // Every rule that fired, including layout and drawing problems, which the
  // report lists outside the source-rule findings.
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

// A bad --max-elements value must stop with a usage error, not quietly switch
// the size check off.
const invalidLimits = ["NaN", "0"];
for (const value of invalidLimits) {
  const result = spawnSync("node", [verify, "--max-elements", value,
    path.join(here, "fixtures", "good.md")], { encoding: "utf8" });
  if (result.status !== 2 || !result.stderr.includes("positive integer")) {
    failures++;
    console.log(`FAIL  --max-elements ${value}: expected a usage error`);
  } else {
    console.log(`ok    --max-elements ${value.padEnd(16)} rejects an invalid limit`);
  }
}

// With no files given, the checker must print its usage and exit 2.
const noFiles = spawnSync("node", [verify], { encoding: "utf8" });
if (noFiles.status !== 2 || !noFiles.stdout.includes("usage:")) {
  failures++;
  console.log("FAIL  no files: expected usage and exit code 2");
} else {
  console.log("ok    no files                shows usage and exits 2");
}

const total = EXPECTATIONS.length + invalidLimits.length + 1;
console.log(`\n${total - failures}/${total} expectations met.`);
process.exit(failures ? 1 : 0);
