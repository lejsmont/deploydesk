/**
 * palette.mjs — the colours the skill uses, and the maths that tests any colour.
 *
 * Every fill is dark and solid, every text colour is white, and every border is
 * a light tint. That combination stays readable on a white page and on a dark
 * one: white text stands out on the dark fill, the dark fill stands out on a
 * white page, and the light border outlines the box on a dark page.
 *
 * The fills are darkened Okabe–Ito colours, a set designed to stay distinct for
 * colour-blind readers. Each one passes five tests: white text on it meets WCAG
 * AA (the usual accessibility contrast standard); it stands out on a white page
 * (#ffffff) and on GitHub's dark page (#0d1117); its light border stands out on
 * the dark page; and every pair of fills stays at least GATES.cvdDistance apart
 * under the three kinds of colour blindness the check simulates (deuteranopia,
 * protanopia and tritanopia).
 */

export const LIGHT_PAGE = "#ffffff"; // GitHub's page colour in light mode
export const DARK_PAGE = "#0d1117"; // GitHub's default page colour in dark mode

/**
 * One colour per kind of thing in a diagram. Add a kind only if its colour stays
 * at least GATES.cvdDistance from all the others under simulated colour blindness.
 */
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

/** Boundaries have no fill, so the page colour shows through in both modes. */
export const BOUNDARY = { fill: "none", stroke: "#6E7781" };

/**
 * The pass marks every colour is tested against. The first four are WCAG
 * contrast ratios (1 means no difference, 21 is black on white); cvdDistance is
 * a colour-difference score from colourDistance below.
 */
export const GATES = {
  textOnFill: 4.5,   // WCAG AA minimum for normal-size text
  fillOnLight: 2.0,  // a box must stand out from a white page
  fillOnDark: 2.0,   // a box must stand out from a dark page
  strokeOnDark: 3.0, // when the fill is dark too, the border keeps the box visible on a dark page
  cvdDistance: 60,   // smallest allowed difference between two fills, for any kind of colour blindness
};

// ---------------------------------------------------------------- colour maths

/** Turns "#rgb" or "#rrggbb" into [red, green, blue] from 0 to 255, or null. */
export function hexToRgb(hex) {
  let h = String(hex).trim().replace(/^#/, "");
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(h)) return null;
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}

/** Converts one 0–255 colour value to the linear light level WCAG's formula uses. */
function channel(c) {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}

/** How bright a colour is, from 0 (black) to 1 (white), by WCAG's formula; null if unreadable. */
export function luminance(hex) {
  const rgb = hexToRgb(hex);
  if (!rgb) return null;
  const [r, g, b] = rgb.map(channel);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG 2 contrast between two colours: 1 when identical, 21 for black on white. */
export function contrast(a, b) {
  const la = luminance(a), lb = luminance(b);
  if (la === null || lb === null) return null;
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/**
 * Matrices that approximate how a colour looks with each kind of colour
 * blindness the check simulates (the Viénot–Brettel–Mollon method).
 */
const CVD_MATRICES = {
  deuteranopia: [[0.625, 0.375, 0.0], [0.7, 0.3, 0.0], [0.0, 0.3, 0.7]],
  protanopia: [[0.567, 0.433, 0.0], [0.558, 0.442, 0.0], [0.0, 0.242, 0.758]],
  tritanopia: [[0.95, 0.05, 0.0], [0.0, 0.433, 0.567], [0.0, 0.475, 0.525]],
};
export const CVD_TYPES = Object.keys(CVD_MATRICES);

/** Returns the colour as a reader with the given kind of colour blindness sees it. */
export function simulateCvd(hex, kind) {
  const rgb = hexToRgb(hex);
  if (!rgb) return null;
  const m = CVD_MATRICES[kind];
  const out = m.map((row) =>
    Math.max(0, Math.min(255, Math.round(row[0] * rgb[0] + row[1] * rgb[1] + row[2] * rgb[2])))
  );
  return "#" + out.map((v) => v.toString(16).padStart(2, "0")).join("");
}

/**
 * A rough score for how different two colours look: a weighted distance between
 * their red, green and blue values. Simple, and good enough to catch two colours
 * that look the same.
 */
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

/** The smallest difference between two fills, over normal vision and each kind of colour blindness. */
export function worstCvdSeparation(a, b) {
  const values = [colourDistance(a, b)];
  for (const kind of CVD_TYPES) {
    values.push(colourDistance(simulateCvd(a, kind), simulateCvd(b, kind)));
  }
  return Math.min(...values);
}

/**
 * Tests one class's fill, border and text colours against GATES. Returns a list
 * of problems, empty when all pass. Works for any colours, not only this
 * palette, so a project can choose its own and still meet the same bar.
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
