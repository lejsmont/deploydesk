/**
 * palette.mjs — the semantic palette and the colour maths that justifies it.
 *
 * Every fill is dark and opaque, every text colour is white, every stroke is a
 * light tint. That combination is what survives both a white page and a dark
 * page: the opaque fill carries the text contrast, the dark fill separates the
 * shape from a light page, and the light stroke separates it from a dark page.
 *
 * Fills were selected by searching darkened Okabe-Ito hues against four gates:
 * WCAG AA for white text, visibility on #ffffff and on #0d1117, and no pair of
 * fills collapsing under simulated deuteranopia, protanopia or tritanopia.
 */

export const LIGHT_PAGE = "#ffffff"; // GitHub light
export const DARK_PAGE = "#0d1117"; // GitHub dark default

/** Semantic roles. Add a role only if it earns a colour — see GATES.cvdDistance. */
export const PALETTE = {
  person: { fill: "#256B3E", stroke: "#6EE7B7", color: "#ffffff",
            means: "a human role — an actor, not software" },
  focus: { fill: "#124E8C", stroke: "#7DD3FC", color: "#ffffff",
           means: "the software system this diagram is about" },
  container: { fill: "#2073B0", stroke: "#BAE6FD", color: "#ffffff",
               means: "a separately deployable or runnable unit, or a component inside one" },
  datastore: { fill: "#A16207", stroke: "#FCD34D", color: "#ffffff",
               means: "state that outlives a request" },
  external: { fill: "#7C3AED", stroke: "#DDD6FE", color: "#ffffff",
              means: "something outside your control or your deployment" },
};

/** Boundaries carry no fill so the page shows through and adapts to any theme. */
export const BOUNDARY = { fill: "none", stroke: "#6E7781" };

export const GATES = {
  textOnFill: 4.5,   // WCAG AA, normal text
  fillOnLight: 2.0,  // shape must separate from a white page
  fillOnDark: 2.0,   // shape must separate from a dark page
  strokeOnDark: 3.0, // the stroke is what rescues a dark fill on a dark page
  cvdDistance: 60,   // no two fills may collapse for a dichromat
};

// ---------------------------------------------------------------- colour maths

export function hexToRgb(hex) {
  let h = String(hex).trim().replace(/^#/, "");
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(h)) return null;
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}

function channel(c) {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}

export function luminance(hex) {
  const rgb = hexToRgb(hex);
  if (!rgb) return null;
  const [r, g, b] = rgb.map(channel);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG 2.x contrast ratio, 1.0 (identical) to 21.0 (black on white). */
export function contrast(a, b) {
  const la = luminance(a), lb = luminance(b);
  if (la === null || lb === null) return null;
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** Viénot–Brettel–Mollon dichromat simulation matrices. */
const CVD_MATRICES = {
  deuteranopia: [[0.625, 0.375, 0.0], [0.7, 0.3, 0.0], [0.0, 0.3, 0.7]],
  protanopia: [[0.567, 0.433, 0.0], [0.558, 0.442, 0.0], [0.0, 0.242, 0.758]],
  tritanopia: [[0.95, 0.05, 0.0], [0.0, 0.433, 0.567], [0.0, 0.475, 0.525]],
};
export const CVD_TYPES = Object.keys(CVD_MATRICES);

export function simulateCvd(hex, kind) {
  const rgb = hexToRgb(hex);
  if (!rgb) return null;
  const m = CVD_MATRICES[kind];
  const out = m.map((row) =>
    Math.max(0, Math.min(255, Math.round(row[0] * rgb[0] + row[1] * rgb[1] + row[2] * rgb[2])))
  );
  return "#" + out.map((v) => v.toString(16).padStart(2, "0")).join("");
}

/** Weighted RGB distance. Cheap, and adequate for catching hue collapse. */
export function colourDistance(a, b) {
  const x = hexToRgb(a), y = hexToRgb(b);
  if (!x || !y) return Infinity;
  const rm = (x[0] + y[0]) / 2;
  return Math.sqrt(
    (2 + rm / 256) * (x[0] - y[0]) ** 2 +
    4 * (x[1] - y[1]) ** 2 +
    (2 + (255 - rm) / 256) * (x[2] - y[2]) ** 2
  );
}

/** Worst-case separation between two fills across normal and dichromat vision. */
export function worstCvdSeparation(a, b) {
  const values = [colourDistance(a, b)];
  for (const kind of CVD_TYPES) {
    values.push(colourDistance(simulateCvd(a, kind), simulateCvd(b, kind)));
  }
  return Math.min(...values);
}

/**
 * Judge one classDef triple against the gates. Returns a list of failure strings,
 * empty when the triple is safe. Works for palette colours and for custom ones,
 * so a project can diverge from the palette and still be held to the same bar.
 */
export function auditColours({ fill, stroke, color }) {
  const problems = [];
  if (!fill || !hexToRgb(fill)) return ["fill is missing or not a hex colour"];
  if (!color || !hexToRgb(color)) problems.push("no explicit text colour — it will follow the page theme and can end up unreadable on the fill");

  if (color && hexToRgb(color)) {
    const c = contrast(color, fill);
    if (c < GATES.textOnFill) {
      problems.push(`text ${color} on fill ${fill} is ${c.toFixed(2)}:1, below the ${GATES.textOnFill}:1 readability floor`);
    }
  }
  const onLight = contrast(fill, LIGHT_PAGE);
  const onDark = contrast(fill, DARK_PAGE);
  if (onLight < GATES.fillOnLight) {
    problems.push(`fill ${fill} is ${onLight.toFixed(2)}:1 against a white page — the shape will wash out in light mode`);
  }
  if (onDark < GATES.fillOnDark) {
    problems.push(`fill ${fill} is ${onDark.toFixed(2)}:1 against ${DARK_PAGE} — the shape will disappear in dark mode`);
  }
  if (stroke && hexToRgb(stroke)) {
    const s = contrast(stroke, DARK_PAGE);
    if (s < GATES.strokeOnDark && onDark < 3.5) {
      problems.push(`stroke ${stroke} is ${s.toFixed(2)}:1 against ${DARK_PAGE} and the fill is dark too — nothing outlines this shape in dark mode`);
    }
  } else {
    problems.push("no stroke colour — a dark fill needs a light stroke to stay visible on a dark page");
  }
  return problems;
}

/** Render the palette as the classDef lines a diagram should carry. */
export function classDefLines(roles = Object.keys(PALETTE)) {
  return roles.map((r) => {
    const p = PALETTE[r];
    return `  classDef ${r} fill:${p.fill},stroke:${p.stroke},stroke-width:2px,color:${p.color}`;
  });
}
