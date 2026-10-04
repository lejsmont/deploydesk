#!/usr/bin/env node
/**
 * verify.mjs — checks Mermaid diagrams for problems a person would otherwise
 * have to spot by eye: colours that are hard to read, lines that cross, labels
 * that overlap, breaks from the C4 drawing conventions, and mistakes that stop
 * a diagram from being drawn at all.
 *
 *   node tools/verify.mjs docs/ARCHITECTURE.md diagrams/*.mmd
 *   node tools/verify.mjs --render out/ docs/ARCHITECTURE.md   (also saves light and dark pictures)
 *   node tools/verify.mjs --json docs/**\/*.md                  (machine-readable output)
 *
 * Takes .mmd files (one diagram each) and .md files (every ```mermaid block is
 * checked on its own and reported with the line it starts on).
 *
 * Exit code: 0 when every diagram passes, 1 when any fails, 2 when the command
 * itself is wrong (an unknown option, a missing file, or no diagrams found).
 */
import fs from "node:fs";
import path from "node:path";
import process from "node:process";
import {
  GATES, auditColours, worstCvdSeparation,
  LIGHT_PAGE, DARK_PAGE,
} from "./palette.mjs";

// --------------------------------------------------------- command-line options
// The default of 12 boxes is the size past which readers skim a diagram instead
// of reading it; --max-elements changes it.
const argv = process.argv.slice(2);
const opts = { json: false, render: null, strictC4: "auto", files: [], maxElements: 12 };
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === "--json") opts.json = true;
  else if (a === "--render") opts.render = argv[++i];
  else if (a === "--c4") opts.strictC4 = "on";
  else if (a === "--no-c4") opts.strictC4 = "off";
  else if (a === "--max-elements") {
    const limit = Number(argv[++i]);
    // why: a non-number becomes NaN, and every comparison with NaN is false, so a
    // bad value would silently switch the size check off.
    if (!Number.isInteger(limit) || limit < 1) {
      console.error("--max-elements requires a positive integer");
      process.exit(2);
    }
    opts.maxElements = limit;
  }
  else if (a === "--help" || a === "-h") { usage(); process.exit(0); }
  else if (a.startsWith("-")) { console.error(`unknown option ${a}`); process.exit(2); }
  else opts.files.push(a);
}
function usage() {
  console.log(`usage: node tools/verify.mjs [--json] [--render DIR] [--c4|--no-c4]
                            [--max-elements N] <file.md|file.mmd> ...`);
}
if (opts.files.length === 0) { usage(); process.exit(2); }

// ------------------------------------------------------ finding the diagrams
/**
 * Returns every diagram in a file. A .mmd file is one diagram. A Markdown file
 * gives one entry per ```mermaid block, with the line its source starts on.
 */
function extractDiagrams(file) {
  const text = fs.readFileSync(file, "utf8");
  if (!/\.mdx?$/i.test(file)) return [{ file, name: path.basename(file), line: 1, source: text }];

  const out = [];
  const lines = text.split("\n");
  let start = -1;
  let fence = "";
  for (let i = 0; i < lines.length; i++) {
    const open = lines[i].match(/^(\s*)(`{3,}|~{3,})\s*mermaid\s*$/i);
    if (start === -1 && open) { start = i; fence = open[2]; continue; }
    if (start !== -1 && new RegExp(`^\\s*${fence[0]}{${fence.length},}\\s*$`).test(lines[i])) {
      out.push({
        file,
        name: `${path.basename(file)}:${start + 2}`,
        line: start + 2,
        source: lines.slice(start + 1, i).join("\n"),
      });
      start = -1;
    }
  }
  return out;
}

// ------------------------------------------------- reading the source text
// The characters that open a box's shape (`[` box, `(` rounded, `[(` cylinder,
// and so on) and the arrow forms Mermaid accepts between boxes.
const SHAPE_OPENERS = String.raw`\[\(|\[\[|\(\[|\(\(|\{\{|\[|\(|\{|>`;
const ARROWS = /(-{2,}>|-{3,}|-\.-*>|\.-+>|={2,}>|~{3,}|-{2,}o|-{2,}x)/;

/** Removes HTML tags such as <b> and <i> from a label. */
function stripTags(s) {
  return s.replace(/<[^>]+>/g, "").trim();
}
/** Splits a label at its <br> line breaks and drops empty lines. */
function labelLines(raw) {
  return raw.split(/<br\s*\/?>/i).map(stripTags).filter((s) => s.length > 0);
}

// Words Mermaid reads as instructions. A box named with one stops the diagram
// from being drawn.
const RESERVED_IDS = new Set([
  "graph", "end", "subgraph", "class", "classDef", "style", "linkStyle", "click",
  "direction", "flowchart", "o", "x", "default",
]);

/**
 * Reads a diagram's source text line by line and collects what the rules need:
 * its type, title, description, boxes, classes, boundaries, styles and arrows.
 * Nothing is drawn here; the browser step measures the drawn result later.
 */
function parseSource(src) {
  const all = src.split("\n");
  // Skip the settings block between the opening `---` lines, where the title
  // lives. Its `---` lines would otherwise look like arrows.
  let offset = 0;
  let lines = all;
  if (/^\s*---\s*$/.test(all[0] || "")) {
    const close = all.findIndex((l, i) => i > 0 && /^\s*---\s*$/.test(l));
    if (close > 0) { lines = all.slice(close + 1); offset = close + 1; }
  }
  const nodes = new Map();     // box id -> { raw label, shape, line }
  const classed = new Set();   // box ids given a colour class
  const classDefs = new Map(); // class name -> { fill, stroke, color, line }
  const subgraphs = new Map(); // boundary id -> { line }
  const styles = [];           // one-off styles: { target, body, line }
  const edges = [];            // arrows: { from, to, label, line, dotted }
  let header = "";
  let title = null;
  let accDescr = null;
  let pinnedTheme = null;

  const fmTitle = src.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (fmTitle) {
    const t = fmTitle[1].match(/^\s*title\s*:\s*(.+)$/m);
    if (t) title = t[1].trim();
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const raw = line.trim();
    if (!raw || raw.startsWith("%%") && !raw.startsWith("%%{")) continue;

    const init = raw.match(/^%%\{\s*init\s*:\s*(\{[\s\S]*\})\s*\}%%$/i);
    if (init) {
      const th = init[1].match(/["']?theme["']?\s*:\s*["']([^"']+)["']/i);
      if (th) pinnedTheme = th[1];
      continue;
    }
    if (!header && /^(flowchart|graph|C4Context|C4Container|C4Component|C4Dynamic|C4Deployment|sequenceDiagram|classDiagram|stateDiagram)/i.test(raw)) {
      header = raw;
      continue;
    }
    const at = raw.match(/^accTitle\s*:\s*(.+)$/i);
    if (at) { title = title || at[1].trim(); continue; }
    const ad = raw.match(/^accDescr\s*[:{]\s*(.*)$/i);
    if (ad) { accDescr = ad[1].trim() || "block"; continue; }

    const sg = raw.match(/^subgraph\s+([A-Za-z0-9_-]+)/);
    if (sg) { subgraphs.set(sg[1], { line: i + 1 + offset }); continue; }

    const cd = raw.match(/^classDef\s+([A-Za-z0-9_,-]+)\s+(.+)$/);
    if (cd) {
      const body = Object.fromEntries(
        cd[2].split(",").map((p) => {
          const [k, ...v] = p.split(":");
          return [k.trim(), v.join(":").trim()];
        })
      );
      for (const name of cd[1].split(",")) classDefs.set(name.trim(), { ...body, line: i + 1 + offset });
      continue;
    }
    const cls = raw.match(/^class\s+([A-Za-z0-9_,\s-]+?)\s+([A-Za-z0-9_-]+)\s*;?$/);
    if (cls) { cls[1].split(",").forEach((id) => classed.add(id.trim())); continue; }

    const st = raw.match(/^style\s+([A-Za-z0-9_-]+)\s+(.+)$/);
    if (st) { styles.push({ target: st[1], body: st[2], line: i + 1 + offset }); continue; }
    if (/^(linkStyle|click|direction|end)\b/.test(raw)) continue;

    // A box can also get its class inline: id:::className
    for (const m of raw.matchAll(/([A-Za-z0-9_-]+)\s*:::\s*([A-Za-z0-9_-]+)/g)) classed.add(m[1]);

    // Box definitions such as id["Label"], wherever they appear on the line
    const nodeRe = new RegExp(String.raw`(^|[\s>|])([A-Za-z0-9_-]+)\s*(${SHAPE_OPENERS})`, "g");
    for (const m of raw.matchAll(nodeRe)) {
      const id = m[2];
      const open = m[3];
      const close = { "[(": ")]", "[[": "]]", "([": "])", "((": "))", "{{": "}}", "[": "]", "(": ")", "{": "}", ">": "]" }[open];
      const startIdx = m.index + m[0].length;
      let label;
      const quote = raw[startIdx];
      if (quote === '"' || quote === "'" || quote === "`") {
        const q = raw.indexOf(quote, startIdx + 1);
        if (q === -1) continue;
        label = raw.slice(startIdx + 1, q);
      } else {
        const endIdx = raw.indexOf(close, startIdx);
        if (endIdx === -1) continue;
        label = raw.slice(startIdx, endIdx).trim();
      }
      if (!nodes.has(id)) nodes.set(id, { label, shape: open, line: i + 1 + offset });
    }

    // Arrows, with their label when they have one
    if (ARROWS.test(raw)) {
      const dotted = /-\.|\.-/.test(raw);
      let label = null;
      const q = raw.match(/(?:--|-\.|==)\s*"([^"]*)"\s*(?:--|\.-|==)?>/);
      const p = raw.match(/(?:--|==)\s*\|([^|]*)\|/);
      const inline = raw.match(/(?:^|\s)-{2,}\s+([^->|"][^-]*?)\s+-{2,}>/);
      if (q) label = q[1];
      else if (p) label = p[1];
      else if (inline) label = inline[1];
      const parts = raw.split(ARROWS);
      const from = (parts[0] || "").trim().match(/([A-Za-z0-9_-]+)\s*(?:[\[({>].*)?$/);
      const tail = parts.slice(2).join("");
      const to = tail.trim().match(/^\s*(?:\|[^|]*\|\s*)?([A-Za-z0-9_-]+)/);
      edges.push({
        from: from ? from[1] : null,
        to: to ? to[1] : null,
        label, dotted, line: i + 1 + offset, raw,
      });
    }
  }
  return { header, title, accDescr, pinnedTheme, nodes, classed, classDefs, subgraphs, styles, edges };
}

// ------------------------------------------------ rules read from the source
/**
 * Reads lines like `%% mermaid-c4: allow CROSSING, NO-CLASS`. They are meant for
 * diagrams a program draws, which a person cannot rearrange. The named rules are
 * skipped for that diagram, and the output still counts what was skipped.
 */
function readAllowList(src) {
  const allowed = new Set();
  for (const m of src.matchAll(/^\s*%%\s*mermaid-c4\s*:\s*allow\s+([A-Z0-9_,\s-]+)$/gim)) {
    for (const r of m[1].split(",")) if (r.trim()) allowed.add(r.trim().toUpperCase());
  }
  return allowed;
}

/**
 * Applies the source-text rules to one diagram and returns its findings. Each
 * finding has a rule name, a file line, a message, a hint on how to fix it, and
 * a severity: "error" fails the check, "warn" is only reported.
 */
function lintSource(d, parsed, mode) {
  const f = [];
  const add = (rule, line, message, hint, severity = "error") => f.push({ rule, line, message, hint, severity });
  const L = (n) => d.line + n - 1;

  if (/^C4(Context|Container|Component|Dynamic|Deployment)/i.test(parsed.header)) {
    add("C4-NATIVE", L(1),
      "uses Mermaid's native C4 syntax",
      "Mermaid's own docs say C4 has no automated layout — shape position depends on statement order, and it is still marked experimental. Rewrite as `flowchart` and carry the C4 meaning in classDef roles and [Stereotype] label lines. See references/c4-conventions.md.");
    return f; // every later rule is written for flowcharts
  }
  if (/^sequenceDiagram/i.test(parsed.header)) {
    const SEQ_KEYWORDS = new Set(["loop", "alt", "else", "opt", "par", "and", "critical",
      "option", "break", "rect", "end", "note", "over", "activate", "deactivate",
      "participant", "actor", "autonumber", "link", "links", "box", "create", "destroy"]);
    const lines = d.source.split("\n");
    for (let i = 0; i < lines.length; i++) {
      const msg = lines[i].match(/^\s*[A-Za-z0-9_-]+\s*(?:-|--)?(?:>>|>|\)|x)+\s*[A-Za-z0-9_-]+\s*:(.*)$/);
      if (msg && msg[1].includes(";")) {
        add("SEMICOLON-IN-MESSAGE", L(i + 1),
          "a sequence message contains a bare semicolon",
          "Mermaid reads `;` as end-of-statement, so the block fails to render with no error shown on the page. Encode a literal semicolon as `#59;`.");
      }
      const m = lines[i].trim().match(/^(participant|actor)\s+([A-Za-z0-9_-]+)/i);
      if (m && SEQ_KEYWORDS.has(m[2].toLowerCase())) {
        add("RESERVED-PARTICIPANT", L(i + 1),
          `participant "${m[2]}" collides with the sequence keyword "${m[2].toLowerCase()}"`,
          `The lexer reads it as the start of a block, so the whole diagram fails to render. Rename the id and keep the label: \`${m[1]} ${m[2]}Actor as ...\`.`);
      }
    }
    return f;
  }
  if (!/^(flowchart|graph)/i.test(parsed.header)) return f; // other diagram types get no more rules

  if (parsed.pinnedTheme) {
    add("PINNED-THEME", L(1),
      `pins the Mermaid theme to "${parsed.pinnedTheme}"`,
      "A pinned theme overrides the host's light/dark detection, so edge lines and edge-label backgrounds stop adapting. Remove `theme` from the init block; style the nodes instead.");
  }
  if (!parsed.title) {
    add("NO-TITLE", L(1), "has no title",
      "Add a `---\\ntitle: ...\\n---` block above the diagram, or an `accTitle:` line.", "warn");
  }
  if (!parsed.accDescr) {
    add("NO-DESCRIPTION", L(1), "has no accessible description",
      "Add `accDescr: ...`, or describe the diagram in the prose immediately around it. A screen reader reads a diagram as unordered text otherwise.", "warn");
  }

  // --- colours: each class on its own, then every pair of fills under
  // simulated colour blindness
  const fills = [];
  for (const [name, body] of parsed.classDefs) {
    for (const problem of auditColours(body)) {
      add("COLOUR", L(body.line), `classDef ${name}: ${problem}`,
        "Use a palette role from references/palette.md, or pick colours that clear the same gates.");
    }
    if (body.fill && body.fill !== "none") fills.push([name, body.fill]);
  }
  for (let i = 0; i < fills.length; i++) {
    for (let j = i + 1; j < fills.length; j++) {
      // Two classes with the same fill are one kind of thing drawn two ways (for
      // example with solid and dashed borders), so they are meant to look alike.
      if (fills[i][1].toLowerCase() === fills[j][1].toLowerCase()) continue;
      const sep = worstCvdSeparation(fills[i][1], fills[j][1]);
      if (sep < GATES.cvdDistance) {
        add("COLOUR-CVD", L(parsed.classDefs.get(fills[j][0]).line),
          `${fills[i][0]} (${fills[i][1]}) and ${fills[j][0]} (${fills[j][1]}) collapse to distance ${sep.toFixed(0)} for a colourblind reader`,
          "These two roles are indistinguishable for roughly one man in twelve. Either merge the roles, or move one of them onto a non-colour channel — a dashed boundary or a different shape.");
      }
    }
  }

  // --- styles set on a single box or boundary instead of through a class
  for (const s of parsed.styles) {
    const isSubgraph = parsed.subgraphs.has(s.target);
    if (!isSubgraph) {
      add("INLINE-STYLE", L(s.line), `node "${s.target}" is styled inline with \`style\``,
        "Inline node styles drift apart from each other. Move it to a classDef so every node of that role changes together.");
    } else if (!/fill\s*:\s*none/i.test(s.body)) {
      add("BOUNDARY-FILL", L(s.line), `boundary "${s.target}" has a fill`,
        "A filled boundary keeps its light colour when the page turns dark, and the host's dark edge labels then land on top of it. That is the usual cause of black label boxes on a pale panel. Use `fill:none` and let the page show through.");
    }
  }

  // --- once a diagram colours any box, every box needs a class. A diagram with
  // no colours at all is coloured by the host (GitHub, say) in both modes, which
  // is fine.
  if (parsed.classDefs.size > 0) {
    for (const [id, n] of parsed.nodes) {
      if (!parsed.classed.has(id)) {
        add("NO-CLASS", L(n.line), `node "${id}" has no class, but this diagram styles others`,
          "A half-styled diagram is the worst case: the unclassed node falls back to the host theme's fill and will not match its neighbours in one of the two colour modes. Either class it, or drop the classDefs and let the host theme everything.");
      }
    }
  }

  // --- labels: line length, reserved words, and characters that stop drawing
  for (const [id, n] of parsed.nodes) {
    for (const line of labelLines(n.label)) {
      if (line.length > 40) {
        add("LONG-LABEL-LINE", L(n.line),
          `node "${id}" has a ${line.length}-character label line`,
          `Mermaid re-wraps anything past its wrapping width and ignores your <br> breaks. Keep node label lines to 40 characters: "${line.slice(0, 44)}…"`);
      }
    }
    if (RESERVED_IDS.has(id)) {
      add("RESERVED-ID", L(n.line), `"${id}" is a Mermaid keyword and cannot be a node id`,
        `The diagram will not render at all — the parser reads it as the start of a statement. Rename it, e.g. "${id}Node".`);
    }
    if (/[{}]/.test(n.label)) {
      add("BRACE-IN-LABEL", L(n.line), `node "${id}" has a brace in its label`,
        "A `{` or `}` inside a label is a lexical error. Write the path without it, e.g. /proposals/../approve.");
    }
  }
  for (const e of parsed.edges) {
    if (e.label) {
      for (const line of labelLines(e.label)) {
        if (line.length > 30) {
          add("LONG-EDGE-LABEL", L(e.line),
            `edge label line is ${line.length} characters`,
            `Edge labels wrap at a narrower width than node labels. Keep each line to 30 characters: "${line.slice(0, 34)}…"`);
        }
      }
      if (/[{}]/.test(e.label)) {
        add("BRACE-IN-LABEL", L(e.line), "edge label contains a brace",
          "A `{` or `}` inside a label is a lexical error.");
      }
    }
    if (/(--|==)\s*"[^"]*"\s*-\.->/.test(e.raw) || /(--|==)\s*"[^"]*"\s*\.->/.test(e.raw)) {
      add("DOTTED-EDGE-SYNTAX", L(e.line), "labelled dotted edge uses the solid-edge form",
        'A dotted edge with a label must be written `A -. "text" .-> B`. Writing `A -- "text" -.-> B` is a lexical error.');
    }
  }

  // --- size, then the C4 rules: every box says what kind of thing it is, and
  // every arrow says what flows along it
  const elements = parsed.nodes.size;
  if (elements > opts.maxElements) {
    add("TOO-MANY-ELEMENTS", L(1),
      `${elements} elements, above the ${opts.maxElements} this check allows`,
      "A diagram past a dozen boxes stops being read and starts being skimmed. Split it into two levels, or push detail down a level.");
  }
  if (mode === "c4") {
    for (const [id, n] of parsed.nodes) {
      if (!/\[[^\]]+\]/.test(stripTags(n.label).replace(/^[^[]*/, "")) && !/\[(Person|Software system|Container|Component|External system|Database)[^\]]*\]/i.test(n.label)) {
        add("NO-STEREOTYPE", L(n.line), `node "${id}" has no [stereotype] line`,
          "C4 asks every element for a name, a type and a short description. Add a line like `<i>[Container]</i>` or `<i>[Postgres]</i>`.");
      }
    }
    for (const e of parsed.edges) {
      if (!e.label && e.from && e.to) {
        add("UNLABELLED-EDGE", L(e.line), `edge ${e.from} → ${e.to} has no label`,
          "In C4 an unlabelled arrow is an unanswered question. Say what flows and, in brackets, how.");
      }
    }
  }
  return f;
}

// ---------------------------------------- measuring the drawn diagram in a browser
/**
 * Draws each diagram in a headless Chrome (a browser with no window), measures
 * where its boxes, lines and labels landed, and runs the layout checks. With
 * renderDir set, it also saves a light and a dark PNG of each diagram. Returns
 * one result per diagram: its layout findings, or the error that stopped it
 * being drawn.
 */
async function measure(diagrams, renderDir) {
  const puppeteer = (await import("puppeteer")).default;
  const require = (await import("node:module")).createRequire(import.meta.url);
  const mermaidPath = require.resolve("mermaid/dist/mermaid.min.js");
  const mermaidJs = fs.readFileSync(mermaidPath, "utf8");

  const launch = { args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-gpu"] };
  if (process.env.CHROME_PATH) launch.executablePath = process.env.CHROME_PATH;
  const browser = await puppeteer.launch(launch);
  const results = [];

  for (const d of diagrams) {
    const page = await browser.newPage();
    await page.setViewport({ width: 1800, height: 1400, deviceScaleFactor: 2 });
    try {
      await page.setContent("<!DOCTYPE html><html><body style='margin:0'><div id='out'></div></body></html>");
      await page.addScriptTag({ content: mermaidJs });
      const geo = await page.evaluate(measureInPage, d.source);
      if (geo.error) { results.push({ name: d.name, error: geo.error }); await page.close(); continue; }
      const findings = analyse(geo);
      results.push({ name: d.name, geo, findings });

      if (renderDir) {
        fs.mkdirSync(renderDir, { recursive: true });
        const safe = d.name.replace(/[^A-Za-z0-9._-]/g, "_");
        for (const [theme, bg] of [["default", LIGHT_PAGE], ["dark", DARK_PAGE]]) {
          await page.evaluate(renderInPage, d.source, theme, bg);
          const el = await page.$("#out");
          await el.screenshot({ path: path.join(renderDir, `${safe}.${theme === "default" ? "light" : "dark"}.png`) });
        }
      }
    } catch (err) {
      results.push({ name: d.name, error: String(err.message || err) });
    }
    await page.close();
  }
  await browser.close();
  return results;
}

/* eslint-disable no-undef */
/**
 * Runs inside the browser page. Draws one diagram with Mermaid and returns the
 * position and size of every box, boundary and label, plus points along every
 * line. Returns { error } when Mermaid cannot draw it.
 */
async function measureInPage(src) {
  try {
    mermaid.initialize({ startOnLoad: false, securityLevel: "loose" });
    const { svg } = await mermaid.render("probe", src);
    const host = document.getElementById("out");
    host.innerHTML = svg;
    const root = host.querySelector("svg");
    root.removeAttribute("style");
    const box = (el) => { const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; };

    const nodes = [...root.querySelectorAll("g.node")].map((n) => ({
      id: n.id || "", label: (n.textContent || "").trim().slice(0, 50), ...box(n),
    }));
    const clusters = [...root.querySelectorAll("g.cluster")].map((n) => ({ id: n.id || "", ...box(n) }));
    const edges = [...root.querySelectorAll("path.flowchart-link, .edgePath path")].map((p, i) => {
      const len = p.getTotalLength();
      // A point about every 5 pixels, 12 to 140 per line: enough to find
      // crossings without slowing large diagrams down.
      const steps = Math.max(12, Math.min(140, Math.round(len / 5)));
      const m = p.getScreenCTM();
      const pts = [];
      for (let s = 0; s <= steps; s++) {
        const pt = p.getPointAtLength((len * s) / steps);
        pts.push(m ? { x: pt.x * m.a + pt.y * m.c + m.e, y: pt.x * m.b + pt.y * m.d + m.f } : { x: pt.x, y: pt.y });
      }
      return { id: p.id || `edge${i}`, pts };
    });
    // Mermaid can list one label twice; keep each text-and-position once.
    const seen = new Set();
    const labels = [];
    for (const l of root.querySelectorAll("g.edgeLabel, .edgeLabels .label")) {
      const b = box(l); const text = (l.textContent || "").trim();
      if (!text || b.w <= 0 || b.h <= 0) continue;
      const key = `${text}|${Math.round(b.x)}|${Math.round(b.y)}`;
      if (seen.has(key)) continue;
      seen.add(key); labels.push({ text, ...b });
    }
    const r = root.getBoundingClientRect();
    return { nodes, clusters, edges, labels, canvas: { w: r.width, h: r.height } };
  } catch (e) {
    return { error: String((e && e.message) || e) };
  }
}

/**
 * Runs inside the browser page. Draws one diagram with a Mermaid theme
 * ("default" for light, "dark") on the given page colour, ready for a screenshot.
 */
async function renderInPage(src, theme, bg) {
  const host = document.getElementById("out");
  host.style.background = bg;
  host.style.padding = "16px";
  host.style.display = "inline-block";
  mermaid.initialize({ startOnLoad: false, securityLevel: "loose", theme });
  const { svg } = await mermaid.render("shot" + Math.random().toString(36).slice(2), src);
  host.innerHTML = svg;
  const root = host.querySelector("svg");
  root.removeAttribute("style");
  // Mermaid limits the picture's width to its container. Set it to the
  // diagram's own size so the screenshot is full size, not squeezed.
  const vb = (root.getAttribute("viewBox") || "").split(/\s+/).map(Number);
  if (vb.length === 4 && vb[2] > 0) {
    root.setAttribute("width", String(vb[2]));
    root.setAttribute("height", String(vb[3]));
    root.style.maxWidth = "none";
  }
}
/* eslint-enable no-undef */

// ------------------------------------------------------------- layout checks
/**
 * Finds layout problems in a measured diagram: lines that cross, labels that
 * overlap each other or sit on a box, and lines that pass through a box they do
 * not connect to.
 */
function analyse(g) {
  const crossings = [], labelCollisions = [], labelOnNode = [], edgeThroughNode = [];
  // True when segment p–q crosses segment r–s: each segment's ends lie on
  // opposite sides of the other.
  const crosses = (p, q, r, s) => {
    const d = (a, b, c) => (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
    const d1 = d(r, s, p), d2 = d(r, s, q), d3 = d(p, q, r), d4 = d(p, q, s);
    return ((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0));
  };
  // Two points closer than tol pixels count as the same place.
  const near = (a, b, tol = 14) => Math.hypot(a.x - b.x, a.y - b.y) < tol;
  // True when two rectangles overlap after growing each by pad pixels; a
  // negative pad shrinks them, so a slight touch does not count.
  const hit = (a, b, pad = 0) =>
    a.x < b.x + b.w + pad && a.x + a.w + pad > b.x && a.y < b.y + b.h + pad && a.y + a.h + pad > b.y;

  for (let i = 0; i < g.edges.length; i++) {
    for (let j = i + 1; j < g.edges.length; j++) {
      const A = g.edges[i].pts, B = g.edges[j].pts;
      // Two lines that start or end at the same box meet there by design, so a
      // crossing right next to that shared end is not counted.
      const shares = near(A[0], B[0]) || near(A[0], B.at(-1)) || near(A.at(-1), B[0]) || near(A.at(-1), B.at(-1));
      let at = null;
      outer:
      for (let a = 0; a < A.length - 1; a++) {
        for (let b = 0; b < B.length - 1; b++) {
          if (!crosses(A[a], A[a + 1], B[b], B[b + 1])) continue;
          const mid = { x: (A[a].x + A[a + 1].x) / 2, y: (A[a].y + A[a + 1].y) / 2 };
          if (shares && (near(mid, A[0], 28) || near(mid, A.at(-1), 28))) continue;
          at = mid; break outer;
        }
      }
      if (at) crossings.push({ at: { x: Math.round(at.x), y: Math.round(at.y) } });
    }
  }
  for (let i = 0; i < g.labels.length; i++)
    for (let j = i + 1; j < g.labels.length; j++)
      if (hit(g.labels[i], g.labels[j], 2)) labelCollisions.push([g.labels[i].text, g.labels[j].text]);
  for (const l of g.labels)
    for (const n of g.nodes)
      if (hit(l, n, -4)) labelOnNode.push([l.text, n.label]);
  // Skip the boxes a line starts or ends at, then look for points of the line
  // well inside any other box. The two points at each end are left out because
  // they sit on the arrow's own boxes.
  for (const e of g.edges) {
    const ends = [e.pts[0], e.pts.at(-1)];
    for (const n of g.nodes) {
      if (ends.some((p) => hit({ x: p.x - 6, y: p.y - 6, w: 12, h: 12 }, n, 8))) continue;
      const inside = e.pts.slice(2, -2).some((p) =>
        p.x > n.x + 3 && p.x < n.x + n.w - 3 && p.y > n.y + 3 && p.y < n.y + n.h - 3);
      if (inside) edgeThroughNode.push(n.label);
    }
  }
  return { crossings, labelCollisions, labelOnNode, edgeThroughNode };
}

/**
 * Treats a diagram as C4 when at least two boxes carry a C4 type line such as
 * [Container] or [Person]. C4 diagrams get the extra C4 rules.
 */
function isC4(src) {
  const re = /(?:<br\s*\/?>|<i>)\s*(?:<i>)?\[(Person|Software system|Container|Component|External system|System|Database)\]/gi;
  return (src.match(re) || []).length >= 2;
}

// --------------------------------------------------------- run and report
const diagrams = [];
for (const f of opts.files) {
  if (!fs.existsSync(f)) { console.error(`no such file: ${f}`); process.exit(2); }
  diagrams.push(...extractDiagrams(f));
}
if (diagrams.length === 0) { console.error("no mermaid diagrams found"); process.exit(2); }

const parsedAll = diagrams.map((d) => parseSource(d.source));
const report = diagrams.map((d, i) => {
  const p = parsedAll[i];
  const mode = opts.strictC4 === "on" ? "c4"
    : opts.strictC4 === "off" ? "plain"
    : isC4(d.source) ? "c4" : "plain";
  // Findings for rules named on the diagram's allow line are dropped here and
  // counted as suppressed, so the output still shows them.
  const allowed = readAllowList(d.source);
  const all = lintSource(d, p, mode);
  const lint = all.filter((l) => !allowed.has(l.rule));
  return { ...d, mode, allowed, lint, suppressed: all.length - lint.length,
           elements: p.nodes.size, edgeCount: p.edges.length };
});

const measured = await measure(diagrams, opts.render);

let failures = 0;
const out = report.map((r, i) => {
  const m = measured[i] || {};
  const raw = m.findings || { crossings: [], labelCollisions: [], labelOnNode: [], edgeThroughNode: [] };
  const keep = (rule, list) => (r.allowed.has(rule) ? [] : list);
  const geo = {
    crossings: keep("CROSSING", raw.crossings),
    labelCollisions: keep("LABEL-COLLISION", raw.labelCollisions),
    labelOnNode: keep("LABEL-ON-NODE", raw.labelOnNode),
    edgeThroughNode: keep("EDGE-THROUGH-NODE", raw.edgeThroughNode),
  };
  const suppressedGeo = (raw.crossings.length - geo.crossings.length) +
    (raw.labelCollisions.length - geo.labelCollisions.length) +
    (raw.labelOnNode.length - geo.labelOnNode.length) +
    (raw.edgeThroughNode.length - geo.edgeThroughNode.length);
  const errors = r.lint.filter((l) => l.severity !== "warn").length;
  const warnings = r.lint.length - errors;
  const problems = errors + (m.error ? 1 : 0) + geo.crossings.length +
    geo.labelCollisions.length + geo.labelOnNode.length + geo.edgeThroughNode.length;
  if (problems) failures++;
  return { name: r.name, file: r.file, line: r.line, mode: r.mode, elements: r.elements,
           edges: r.edgeCount, renderError: m.error || null, lint: r.lint, geometry: geo,
           problems, warnings, suppressed: r.suppressed + suppressedGeo,
           allowed: [...r.allowed] };
});

if (opts.json) {
  console.log(JSON.stringify({ ok: failures === 0, diagrams: out }, null, 2));
} else {
  for (const r of out) {
    const head = r.problems === 0 ? "PASS" : "FAIL";
    const warnNote = (r.warnings ? `, ${r.warnings} warning${r.warnings > 1 ? "s" : ""}` : "") +
      (r.suppressed ? `, ${r.suppressed} suppressed by allow-list` : "");
    console.log(`\n${head}  ${r.name}   (${r.mode}, ${r.elements} elements, ${r.edges} edges${warnNote})`);
    if (r.renderError) console.log(`      does not render: ${r.renderError}`);
    for (const l of r.lint) {
      console.log(`      ${r.file}:${l.line}  ${l.severity === "warn" ? "warn " : ""}[${l.rule}] ${l.message}`);
      if (l.hint) console.log(`          → ${l.hint}`);
    }
    for (const c of r.geometry.crossings)
      console.log(`      [CROSSING] two edges cross near (${c.at.x}, ${c.at.y})`);
    for (const c of r.geometry.labelCollisions)
      console.log(`      [LABEL-COLLISION] "${c[0]}" overlaps "${c[1]}"`);
    for (const c of r.geometry.labelOnNode)
      console.log(`      [LABEL-ON-NODE] "${c[0]}" sits on top of "${c[1]}"`);
    for (const c of r.geometry.edgeThroughNode)
      console.log(`      [EDGE-THROUGH-NODE] an edge passes through "${c}"`);
  }
  const total = out.length;
  console.log(`\n${total - failures}/${total} diagrams pass.`);
  if (opts.render) console.log(`renders written to ${opts.render}/ — open the light and dark pair for each.`);
}
process.exit(failures === 0 ? 0 : 1);
