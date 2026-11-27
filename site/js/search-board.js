/**
 * Runs the board of the deep dive "Search the policies": the 32 chunks that one recorded
 * search ranked, as tiles, in 7 views that Back and Continue step through.
 *
 * The first view sets the tiles around the question, nearest first. The next views add a
 * column for each ranking, then the merged list between them, then the move of the archived
 * chunks to the bottom, the 8 chunks handed over, and the marks of what the answer used.
 * Each view's words are in the page's HTML, and name the view's step. So this script holds
 * no step's letter, and writes numbers, names and two-character codes only.
 *
 * What a test can read on the board, the element marked data-board:
 * - data-view: the view on show, counted from 1;
 * - data-marks: set while the last view shows the marks of what the answer used;
 * - on each tile: data-chunk, its chunk's id, and data-column: "meaning", "merged" or "words";
 * - on a tile on show, data-shows: which of the chunk's places its number is: "byMeaning",
 *   "byWords", "merged", or "moved" for the place after the move. The number is in the
 *   tile's element marked data-place. A tile with no number on show has no data-shows;
 * - in a tile, the elements marked data-mark="cited" and data-mark="expected".
 */
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";

// A tile's height and the distance between two rows, in pixels.
// why: 26 pixels between rows keeps a 24-pixel circle around each tile's centre clear of its
// neighbours, which WCAG 2.2 asks of a small touch target. Check that again before
// changing either.
const TILE = 22, PITCH = 26;
// The room above the columns for a column's name.
// why: at the narrowest screen the name "By rare matching words" wraps onto three lines of
// 17 pixels, and this holds them. Measure it again after changing a column's name.
const HEAD = 64;
// The width of a small place number beside a merged tile, and the space between it and the tile.
// why: measured on the page, two digits are 16.8 pixels wide at the tiles' font size.
// Measure again after changing that size.
const BADGE = 18, JOIN = 4;
// The room kept free at the board's two sides, for the brackets that mark shared places.
// why: a bracket is drawn 5 pixels out from its column and is 2 pixels thick.
const SIDE_ROOM = 8;
// The narrowest and widest space between two columns; the lines between columns run in it.
// why: the sample page's values, which the person accepted. Step through the board at a
// phone's width and at the widest again after changing either.
const GAP_MIN = 30, GAP_MAX = 150;
// The least space between two columns whose tiles show names.
// why: this recording joins 6 chunks across each space. At 64 pixels their lines run about 9
// pixels apart, clear of each other's outlines. Count the joined chunks again for another
// recording.
const NAMED_GAP = 64;
// What a tile that shows a name holds beside the name: its place number, its padding, its
// edges and its cut corner.
// why: measured on the page, these take 44.5 pixels at the tiles' font size. Measure again
// after changing the tile's padding or that size.
const NAME_EXTRA = 45;
// The narrowest and widest tile that shows a code in place of a name.
// why: measured on the page, a two-digit place and a code such as R1 need 50 pixels. A
// phone 320 pixels wide gives a tile 55. On a screen under 275 pixels wide a tile gets 40,
// which still holds the place number, and the code is cut. Wider than 88, a tile would be
// mostly empty.
const CODE_MIN = 40, CODE_MAX = 88;
// A tile in the first view shows only its code. Each turn of the spiral is one tile further out.
// why: a tile set at 45 degrees from its neighbour on the next turn needs
// (28 + 22) * 0.707 = 36 pixels of room, and these two steps leave it that much.
const CLOUD_TILE = 28, CLOUD_TURN_X = 40, CLOUD_TURN_Y = 34, CLOUD_SPACING = 36;
// How far the spiral may stretch or shrink to fit the board's width.
// why: below 0.8 the tiles of two turns touch, and above 1.6 the question sits far from
// its nearest tiles. Look at the first view at a phone's width after changing either.
const CLOUD_SPREAD_MIN = 0.8, CLOUD_SPREAD_MAX = 1.6;
// The room the first view keeps above and below its spiral, in all.
// why: 16 pixels on each side keep a tile's outline clear of the picture's legend and bar.
const CLOUD_ROOM = 32;
// How far a line travels sideways while it turns at 45 degrees, and how thick a line is.
// why: the sample page's values. A line 3 pixels thick inside its outline stays clear of
// the next line at the spacing NAMED_GAP gives.
const BEND = 5, WIRE = 3;
// The widest the chosen chunk's panel grows, and the space between it and its tile.
// why: the sample page's values, which the person accepted. Choose a tile at the widest
// screen and at a phone's width again after changing either.
const PANEL_WIDTH = 416, PANEL_GAP = 8;
// The board counts as in sight when this much of it shows between the menu and its bar: as
// much as its columns' names and two rows of tiles take.
// why: the tiles then move where the reader can see them, not off the screen or under the bar.
const IN_SIGHT = HEAD + 2 * PITCH;
// The first view that shows each thing. The page's HTML uses the same numbers, in data-from
// and data-until, for the parts of the legend and of the chosen chunk's panel.
const RANKED = 2, BY_WORDS = 3, MERGED = 4, MOVED = 5, HANDED = 6;
const COLUMNS = ["meaning", "merged", "words"];
const SVG = "http://www.w3.org/2000/svg";

/** Returns an SVG element `tag` with `attributes`. */
function svg(tag, attributes = {}) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}

/** Returns a Map from each chunk to its row, counted from 1, when sorted by the pair `key(chunk)`. */
function rowsBy(chunks, key) {
  const sorted = [...chunks].sort((a, b) => {
    const [first, second] = [key(a), key(b)];
    return first[0] - second[0] || first[1] - second[1];
  });
  return new Map(sorted.map((chunk, index) => [chunk, index + 1]));
}

/**
 * Returns `count` points on a spiral around [0, 0], the first one nearest. Each turn lies one
 * tile further out than the turn before, so no two tiles overlap.
 */
function spiral(count) {
  const points = [];
  let turn = 1;
  for (let index = 0; index < count; index += 1) {
    const angle = turn * 2 * Math.PI;
    points.push([CLOUD_TURN_X * turn * Math.cos(angle), CLOUD_TURN_Y * turn * Math.sin(angle)]);
    turn += CLOUD_SPACING / (Math.PI * (CLOUD_TURN_X + CLOUD_TURN_Y) * turn);
  }
  return points;
}

/**
 * Returns a path between two columns: level from (x1, y1), a 45-degree turn, upright along
 * x = lane, another turn, and level to (x2, y2).
 */
function joinPath(x1, y1, x2, y2, lane) {
  const rise = y2 - y1;
  if (!rise) return `M${x1},${y1} H${x2}`;
  const turn = Math.min(BEND, Math.abs(rise) / 2), across = Math.sign(x2 - x1), down = Math.sign(rise);
  return `M${x1},${y1} H${lane - across * turn} L${lane},${y1 + down * turn} V${y2 - down * turn} L${lane + across * turn},${y2} H${x2}`;
}

/**
 * Builds the board's tiles, and shows one of its views at a time.
 *
 * `picture` is the element that holds the board, its legend and its bar. `chunks` holds the
 * ranked chunks as search.js reads them, and `handed` is how many of them the search handed
 * to the answer model.
 */
export function runBoard(picture, chunks, handed) {
  const board = picture.querySelector("[data-board]"), stage = picture.querySelector("[data-stage]");
  const dock = stage.querySelector(".dock"), menu = document.querySelector(".site-header");
  // The words for each view, in order. Each names its step first.
  const views = [...picture.querySelectorAll("[data-views] > li")];
  const back = picture.querySelector("[data-board-back]"), forward = picture.querySelector("[data-board-continue]");
  const panel = picture.querySelector("[data-chosen]"), live = picture.querySelector("[data-board-live]");
  const count = picture.querySelector("[data-board-count]"), progress = dock.querySelector('[role="progressbar"]');
  const rows = {
    meaning: rowsBy(chunks, chunk => [chunk.byMeaning, chunk.merged]),
    words: rowsBy(chunks, chunk => [chunk.byWords, chunk.merged]),
  };
  const cloud = spiral(chunks.length);
  // How far the spiral reaches from its centre, sideways and upright.
  const cloudReach = [0, 1].map(axis => Math.max(...cloud.map(point => Math.abs(point[axis]))));
  const wires = svg("svg", {class: "wires", "aria-hidden": "true"});
  const band = document.createElement("div");
  band.className = "band is-off";
  board.append(band, wires);
  for (const [name, value] of [["--tile", TILE], ["--badge", BADGE], ["--join", JOIN], ["--wire", WIRE]]) {
    board.style.setProperty(name, `${value}px`);
  }
  for (const swatch of picture.querySelectorAll("[data-letter]")) {
    setText(swatch, chunks.find(chunk => chunk.kind === swatch.dataset.kind)?.letter ?? "");
  }
  // The legend shows a tile between two small numbers: the two places of the chunk the test expects.
  fill(picture.querySelector(".key-places"), chunks.find(chunk => chunk.expected) ?? chunks[0]);

  // One tile for each chunk in each of the three columns.
  const tokens = [];
  for (const column of COLUMNS) {
    chunks.forEach((chunk, index) => {
      const element = fill(copy("token"), chunk).firstElementChild;
      element.dataset.column = column;
      element.dataset.chunk = chunk.id;
      element.dataset.kind = chunk.kind;
      for (const [slot, value] of [["name", chunk.name], ["code", chunk.code], ["title", chunk.title], ["number", chunk.numberWords]]) {
        setText(element.querySelector(`[data-slot="${slot}"]`), value);
      }
      // Only a merged tile carries the chunk's two places beside it.
      if (column !== "merged") for (const badge of element.querySelectorAll(".from")) badge.remove();
      element.classList.toggle("is-cited", chunk.cited);
      element.classList.toggle("is-expected", chunk.expected);
      board.append(element);
      tokens.push({
        element, column, chunk, index, box: null,
        place: element.querySelector("[data-place]"), says: [...element.querySelectorAll("[data-says]")],
      });
    });
  }

  // `view` is the view on show, counted from 1.
  let view = 1, chosen = null, hovered = null, nameWidths = [], width = 0;
  // The tile the Tab key lands on: at first, the chunk closest in meaning.
  let current = {column: "meaning", index: chunks.findIndex(chunk => rows.meaning.get(chunk) === 1)};

  /** Returns each chunk's name's width, in pixels, in the tiles' font. */
  function measureNames() {
    const style = getComputedStyle(tokens[0].element), pen = document.createElement("canvas").getContext("2d");
    pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    return chunks.map(chunk => pen.measureText(chunk.name).width);
  }

  /** Returns whether the view on show has `column`. */
  function shows(column) {
    return column === "meaning" || (column === "words" && view >= BY_WORDS) || (column === "merged" && view >= MERGED);
  }

  /** Returns which of a chunk's places a tile in `column` shows in the view on show. */
  function placeIn(column) {
    if (column === "merged") return view >= MOVED ? "moved" : "merged";
    return column === "meaning" ? "byMeaning" : "byWords";
  }

  /** Returns a chunk's row in `column` in the view on show, counted from 1. */
  function rowOf(chunk, column) {
    return column === "merged" ? chunk[placeIn(column)] : rows[column].get(chunk);
  }

  /**
   * Returns which of a tile's spoken parts fit its column and the view on show. The parts'
   * words are in the page's HTML, under these names.
   */
  function saysOf(chunk, column) {
    const merged = column === "merged", last = view === views.length;
    return {
      meaning: column === "meaning" && view >= RANKED,
      words: column === "words",
      merged: merged && view === MERGED,
      moved: merged && view >= MOVED,
      both: merged && !last,
      handed: merged && view >= HANDED && chunk.moved <= handed,
      cited: merged && last && chunk.cited,
      expected: merged && last && chunk.expected,
    };
  }

  /**
   * Returns where everything sits for the board's present width: the three columns, their
   * tile widths, and whether the tiles show names or codes.
   *
   * The tiles show names when at least half of the names fit whole in the room a column
   * has. A title that doesn't fit is cut short, and its chunk's number still shows.
   * why: with fewer than half whole, most tiles would end in an ellipsis, and a code reads
   * better than that.
   */
  function measure() {
    const usable = width - 2 * SIDE_ROOM, badges = 2 * (BADGE + JOIN);
    const room = Math.floor((usable - badges - 2 * NAMED_GAP) / 3);
    const whole = nameWidths.filter(name => Math.ceil(name) + NAME_EXTRA <= room).length;
    const full = whole * 2 >= nameWidths.length;
    const side = full ? Math.min(room, Math.ceil(Math.max(...nameWidths)) + NAME_EXTRA)
      : Math.max(CODE_MIN, Math.min(CODE_MAX, Math.floor((usable - 2 * GAP_MIN - badges) / 3)));
    const gap = Math.min(GAP_MAX, (usable - 3 * side - badges) / 2);
    const left = SIDE_ROOM + (usable - (3 * side + badges + 2 * gap)) / 2;
    const merged = left + side + gap;
    return {
      full, side, gap,
      x: {meaning: left, merged, words: merged + side + badges + gap},
      w: {meaning: side, merged: side + badges, words: side},
    };
  }

  /** Draws the lines for the view on show: joins, shared places, and the move to the bottom. */
  function drawWires(layout, lit) {
    const middle = TILE / 2, y = row => HEAD + (row - 1) * PITCH + middle, lines = [];
    const add = (kind, path, late) => {
      const holder = svg("g", {"data-kind": kind, class: late ? "late" : ""});
      holder.append(svg("path", {class: "casing", d: path}), svg("path", {class: "core", d: path}));
      lines.push(holder);
      return holder;
    };
    // A bracket beside each run of tiles that share a place.
    for (const column of ["meaning", "words"]) {
      if (!shows(column) || view < RANKED) continue;
      const edge = column === "meaning" ? layout.x.meaning - 5 : layout.x.words + layout.w.words + 5;
      const tick = column === "meaning" ? 3 : -3, byPlace = new Map();
      for (const chunk of chunks) {
        const place = chunk[placeIn(column)], row = rows[column].get(chunk);
        const run = byPlace.get(place) ?? [row, row];
        byPlace.set(place, [Math.min(run[0], row), Math.max(run[1], row)]);
      }
      for (const [first, last] of byPlace.values()) {
        if (first === last) continue;
        const top = HEAD + (first - 1) * PITCH, bottom = HEAD + (last - 1) * PITCH + TILE;
        lines.push(svg("path", {class: "tie", d: `M${edge + tick},${top} H${edge} V${bottom} H${edge + tick}`}));
      }
    }
    // The lines that join a chunk's two places to its merged place.
    if (view >= MERGED) {
      const joined = chunks.filter(chunk => chunk === lit || (view === MERGED && chunk.kind !== "other"));
      for (const side of ["meaning", "words"]) {
        const from = side === "meaning" ? layout.x.meaning + layout.w.meaning : layout.x.words;
        const to = side === "meaning" ? layout.x.merged : layout.x.merged + layout.w.merged;
        const sorted = [...joined].sort((a, b) => rowOf(b, side) - rowOf(a, side));
        sorted.forEach((chunk, lane) => {
          const laneX = from + (to - from) * (lane + 1) / (sorted.length + 1);
          const path = joinPath(from, y(rowOf(chunk, side)), to, y(rowOf(chunk, "merged")), laneX);
          add(chunk === lit && chunk.kind === "other" ? "lit" : chunk.kind, path, chunk !== lit);
        });
      }
    }
    // The route each archived chunk took to the bottom of the merged list.
    if (view === MOVED) {
      const start = layout.x.merged + layout.w.merged;
      const moved = chunks.filter(chunk => chunk.replaced && chunk.moved !== chunk.merged);
      moved.forEach((chunk, lane) => {
        const laneX = start + layout.gap * (lane + 1) / (moved.length + 1), from = y(chunk.merged) - PITCH / 2, to = y(chunk.moved);
        const holder = add("old", `M${start + 2},${from} H${laneX - BEND} L${laneX},${from + BEND} V${to - BEND} L${laneX - BEND},${to} H${start + 9}`, true);
        holder.append(svg("path", {class: "head", d: `M${start + 10},${to - 6} L${start + 1},${to} L${start + 10},${to + 6} Z`}));
      });
    }
    wires.replaceChildren(...lines);
  }

  /** Draws the board's view. With `moving` false, everything takes its place at once. */
  function render(moving = true) {
    width = board.clientWidth;
    const layout = measure(), lit = hovered ?? chosen, last = view === views.length;
    board.classList.toggle("no-motion", !moving);
    board.dataset.view = view;
    board.dataset.density = layout.full ? "full" : "compact";
    board.toggleAttribute("data-marks", last);
    // The first view: a spiral around the question, as wide as the board allows.
    const spread = Math.max(CLOUD_SPREAD_MIN, Math.min(CLOUD_SPREAD_MAX, (width / 2 - CLOUD_TILE / 2 - SIDE_ROOM) / cloudReach[0]));
    const cloudHeight = 2 * cloudReach[1] * spread + TILE + CLOUD_ROOM;
    const height = view === 1 ? cloudHeight : HEAD + chunks.length * PITCH + SIDE_ROOM;
    board.style.setProperty("--board-height", `${height}px`);
    const place = (element, x, y, w) => {
      element.style.setProperty("--x", `${x}px`);
      element.style.setProperty("--y", `${y}px`);
      if (w !== undefined) element.style.setProperty("--w", `${w}px`);
    };
    for (const token of tokens) {
      const {element, column, chunk} = token, shown = shows(column);
      // A tile not yet on show waits where the chunk's first tile is, and flies out from there.
      const at = shown ? column : "meaning", row = rowOf(chunk, at);
      if (view === 1) {
        const [x, y] = cloud[chunk.byMeaning - 1];
        token.box = {x: width / 2 + x * spread - CLOUD_TILE / 2, y: cloudHeight / 2 + y * spread - TILE / 2, w: CLOUD_TILE};
      } else {
        token.box = {x: layout.x[at], y: HEAD + (row - 1) * PITCH, w: layout.w[at]};
      }
      place(element, token.box.x, token.box.y, token.box.w);
      element.style.setProperty("--order", row);
      setText(token.place, chunk[placeIn(column)]);
      // The first view shows no number, and a tile not on show shows nothing.
      if (shown && view >= RANKED) element.dataset.shows = placeIn(column);
      else delete element.dataset.shows;
      const says = saysOf(chunk, column);
      for (const part of token.says) part.hidden = !says[part.dataset.says];
      element.classList.toggle("is-off", !shown);
      element.classList.toggle("is-dim", (view >= MOVED && column !== "merged") || (view >= HANDED && column === "merged" && chunk.moved > handed));
      element.classList.toggle("is-handed", says.handed);
      element.classList.toggle("is-lit", chunk === lit);
      element.setAttribute("aria-pressed", String(chunk === chosen));
      element.tabIndex = shown && column === current.column && token.index === current.index ? 0 : -1;
      element.inert = !shown;
    }
    for (const head of board.querySelectorAll(".col-head")) {
      const column = head.dataset.column, inset = column === "merged" ? BADGE + JOIN : 0;
      const w = column === "merged" ? layout.side : layout.side + layout.gap - 8;
      place(head, column === "words" ? layout.x.words + layout.side - w : layout.x[column] + inset, HEAD - 6, w);
      head.dataset.align = column === "words" ? "end" : "start";
    }
    place(board.querySelector(".asked"), width / 2, cloudHeight / 2);
    board.querySelector(".asked").classList.toggle("is-off", view !== 1);
    place(band, layout.x.merged - 4, HEAD - 5, layout.w.merged + 8);
    band.style.setProperty("--h", `${handed * PITCH - (PITCH - TILE) + 10}px`);
    band.classList.toggle("is-off", view < HANDED);
    for (const element of picture.querySelectorAll("[data-from], [data-until]")) {
      const on = view >= Number(element.dataset.from ?? 1) && view <= Number(element.dataset.until ?? views.length);
      if (element.classList.contains("col-head")) element.classList.toggle("is-off", !on);
      else element.hidden = !on;
    }
    // The chosen chunk's panel: under its tile, or over it when it would pass the board's foot.
    const anchor = chosen && tokens.find(token => token.chunk === chosen && token.column === current.column);
    panel.hidden = !anchor;
    if (anchor) {
      setText(panel.querySelector('[data-slot="name"]'), chosen.name);
      panel.querySelector('[data-if="replaced"]').hidden = !chosen.replaced;
      fill(panel, chosen);
      const wide = Math.min(PANEL_WIDTH, width - 2 * SIDE_ROOM);
      const left = Math.max(SIDE_ROOM, Math.min(width - SIDE_ROOM - wide, anchor.box.x + anchor.box.w / 2 - wide / 2));
      panel.style.setProperty("--w", `${wide}px`);
      const tall = panel.offsetHeight, under = anchor.box.y + TILE + PANEL_GAP, over = anchor.box.y - PANEL_GAP - tall;
      place(panel, left, under + tall > height && over >= 0 ? over : under);
    }
    drawWires(layout, view >= RANKED ? lit : null);
  }

  /** Returns whether enough of the board shows, between the menu and its bar, for the reader to see tiles move. */
  function inSight() {
    const box = board.getBoundingClientRect();
    const top = Math.max(box.top, menu.getBoundingClientRect().bottom), foot = Math.min(box.bottom, dock.getBoundingClientRect().top);
    return foot - top >= Math.min(IN_SIGHT, box.height);
  }

  /** Shows the words of the view on show, and sets the bar's buttons, count and strip for it. */
  function showView() {
    views.forEach((item, index) => { item.hidden = index !== view - 1; });
    // why: a button that can do nothing keeps the keyboard's focus, as on the home page. So
    // it is marked aria-disabled, not switched off.
    back.setAttribute("aria-disabled", String(view === 1));
    forward.setAttribute("aria-disabled", String(view === views.length));
    progress.setAttribute("aria-valuenow", view);
    progress.setAttribute("aria-valuemax", views.length);
    progress.style.setProperty("--progress", `${view / views.length * 100}%`);
    setText(count.querySelector('[data-count="now"]'), view);
    setText(count.querySelector('[data-count="all"]'), views.length);
  }

  /** Goes to view `target`: draws it, and tells screen readers what it shows. A view that doesn't exist changes nothing. */
  function go(target) {
    const next = Math.max(1, Math.min(views.length, target)), last = view;
    if (next === last) return;
    view = next;
    if (!shows(current.column)) current.column = "meaning";
    showView();
    // why: a view's name ends without a full stop, and a screen reader would run it into the
    // words after it.
    setText(live, [...views[view - 1].children].map(part => part.textContent.replace(/\s+/g, " ").trim()).join(". "));
    // why: the first view is far shorter than the others. A reader deep in the tall board
    // would be left looking at what comes after the short one.
    const resized = (last === 1) !== (view === 1) && board.getBoundingClientRect().top < menu.getBoundingClientRect().bottom;
    if (resized || !inSight()) stage.scrollIntoView({block: "start", behavior: "instant"});
    render();
  }

  /** Moves the keyboard's place to the tile of chunk `index` in `column`, and chooses its chunk. */
  function focusOn(column, index) {
    current = {column, index};
    chosen = chunks[index];
    render();
    tokens.find(token => token.column === column && token.index === index).element.focus();
  }

  back.addEventListener("click", () => go(view - 1));
  forward.addEventListener("click", () => go(view + 1));
  for (const token of tokens) {
    token.element.addEventListener("focus", () => {
      if (current.column === token.column && current.index === token.index && chosen === token.chunk) return;
      current = {column: token.column, index: token.index};
      chosen = token.chunk;
      render();
    });
    token.element.addEventListener("pointerenter", event => {
      if (event.pointerType !== "mouse") return;
      hovered = token.chunk;
      render();
    });
    token.element.addEventListener("pointerleave", () => {
      if (!hovered) return;
      hovered = null;
      render();
    });
  }
  // A press anywhere on the board but a tile lets the chosen chunk go: the gaps, the panel
  // itself, or its Close button.
  board.addEventListener("click", event => {
    if (event.target.closest(".token") || !chosen) return;
    chosen = null;
    render();
  });
  board.addEventListener("keydown", event => {
    const token = tokens.find(item => item.element === event.target);
    if (!token) return;
    if (event.key === "Escape") {
      chosen = null;
      render();
      return;
    }
    const columns = COLUMNS.filter(shows), across = {ArrowLeft: -1, ArrowRight: 1}[event.key];
    const along = {ArrowUp: -1, ArrowDown: 1, Home: -chunks.length, End: chunks.length}[event.key];
    if (across) {
      const next = columns[columns.indexOf(token.column) + across];
      if (next) focusOn(next, token.index);
    } else if (along) {
      const row = Math.max(1, Math.min(chunks.length, rowOf(token.chunk, token.column) + along));
      focusOn(token.column, chunks.findIndex(chunk => rowOf(chunk, token.column) === row));
    } else {
      return;
    }
    event.preventDefault();
  });

  nameWidths = measureNames();
  showView();
  render(false);
  new ResizeObserver(() => {
    if (board.clientWidth !== width) render(false);
  }).observe(board);
  // why: a name takes other room once its font arrives.
  document.fonts.ready.then(() => {
    nameWidths = measureNames();
    render(false);
  });
}
