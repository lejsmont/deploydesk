/**
 * Draw the pictures that show the recorded run's data, and play the search's steps on a board
 * of tiles.
 *
 * The data is rankings.json, which ../../tools/rankings.py writes: the 32 chunks one recorded
 * search found, with each chunk's place at every stage, and one chunk's paragraphs.
 *
 * The page explains the search in lettered steps, and all of them show: this script hides
 * none of them. After them comes one board of 32 tiles with 7 views. Each view's words are in
 * index.html and name the view's step, so this script holds no step's letter. Back and
 * Continue step through the views.
 *
 * Every word on the page is written in index.html, or comes from a `shown` field of that
 * file. This script writes numbers and two-character codes, and no words of its own. It
 * compares the code names under `ids` and never prints one. So tests/test_demo_design.py can
 * check the page's words by reading index.html and the strings outside `ids`.
 */
const root = document.documentElement;
root.classList.add("js");

// A tile's height and the distance between two rows, in pixels.
// why: 26 pixels between rows keeps a 24-pixel circle around each tile's centre clear of its
// neighbours, which WCAG 2.2 asks of a small touch target.
const TILE = 22, PITCH = 26;
// The room above the columns for a column's name, which can wrap onto three lines.
const HEAD = 64;
// The width of a small place number beside a merged tile, and the space between it and the tile.
const BADGE = 18, JOIN = 4;
// The room kept free at the board's two sides, for the brackets that mark shared places.
const SIDE_ROOM = 8;
// The narrowest and widest space between two columns; the lines between columns run in it.
const GAP_MIN = 30, GAP_MAX = 150;
// The least space between two columns whose tiles show full names.
// why: this run joins 5 chunks across each space. At 64 pixels their lines run about 10
// pixels apart, clear of each other's outlines. Narrower than that, the tiles show codes,
// which leaves the lines more room.
const NAMED_GAP = 64;
// A tile in the first view shows only its code. Each turn of the spiral is one tile further out.
// why: a tile set at 45 degrees from its neighbour on the next turn needs
// (28 + 22) * 0.707 = 36 pixels of room, and these two steps leave it that much.
const CLOUD_TILE = 28, CLOUD_TURN_X = 40, CLOUD_TURN_Y = 34, CLOUD_SPACING = 36;
// How far a line travels sideways while it turns at 45 degrees, and how thick a line is.
const BEND = 5, WIRE = 3;
// The widest the chosen chunk's panel grows, and the space between it and its tile.
const PANEL_WIDTH = 416, PANEL_GAP = 8;
// The board counts as in sight when this much of it shows above its bar: as much as its
// columns' names and two rows of tiles take.
// why: the tiles then move where the reader can see them, not off the screen or under the bar.
const IN_SIGHT = HEAD + 2 * PITCH;
const SVG = "http://www.w3.org/2000/svg";

/** Return a copy of the template `id`'s content. */
function copy(id) {
  return document.getElementById(id).content.cloneNode(true);
}

// The four places a chunk has, as rankings.json names them.
const PLACES = ["place_by_meaning", "place_by_words", "merged_place", "place_after_move"];

/** Write `values[name]` into every element under `node` whose data-field is `name`. */
function fill(node, values) {
  for (const element of node.querySelectorAll("[data-field]")) {
    if (element.dataset.field in values) element.textContent = values[element.dataset.field];
  }
}

/**
 * Write a chunk's title, number, summary line and four places into `node`.
 * why: only these are passed on, so a code name can never reach the page.
 */
function fillChunk(node, chunk) {
  const {title, chunk: number, summary} = chunk.shown;
  fill(node, {title, chunk: number, summary, ...Object.fromEntries(PLACES.map(name => [name, chunk[name]]))});
}

/** Return a chunk's name as the page writes it: its document's title and its chunk number. */
function nameOf(chunk) {
  const name = copy("name-template");
  fillChunk(name, chunk);
  return name;
}

/** Return an SVG element `tag` with `attributes`. */
function svg(tag, attributes = {}) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}

/**
 * Give every chunk a kind: "old" for a replaced policy's chunk, "new" for a chunk of a policy
 * that replaced one, and "other". The page colours tiles by kind.
 */
function setKinds(chunks) {
  const newer = new Set(chunks.map(chunk => chunk.ids.replaced_by).filter(Boolean));
  for (const chunk of chunks) {
    chunk.kind = chunk.replaced ? "old" : newer.has(chunk.ids.document) ? "new" : "other";
    // A tile's code is its title's first letter and its chunk's number, such as R1. The
    // legend shows the same letter.
    chunk.letter = chunk.kind === "other" ? "" : chunk.shown.title.trim()[0].toUpperCase();
    chunk.code = chunk.letter && chunk.letter + chunk.shown.chunk;
  }
}

/** Return one block per paragraph of `chunk`, each as tall as the paragraph is long. */
function paragraphBlocks(chunk) {
  return chunk.paragraph_words.map(words => {
    const block = document.createElement("i");
    block.className = "para";
    block.style.setProperty("--words", words);
    return block;
  });
}

/**
 * Draw the first two stops of "How a policy is loaded" from one real chunk: the chunk that
 * rankings.json saves in full. The first stop shows that chunk's policy as one page, cut into
 * its chunks. The second shows the chunk's summary line, then the policy's own words.
 */
function drawLoading(chunks) {
  const example = chunks.find(chunk => chunk.shown.paragraphs);
  if (!example) return;
  const parts = chunks.filter(chunk => chunk.ids.document === example.ids.document).sort((a, b) => a.shown.chunk - b.shown.chunk);
  const cut = copy("cut-template");
  fill(cut, {title: example.shown.title});
  const page = cut.querySelector('[data-slot="page"]'), list = cut.querySelector('[data-slot="chunks"]');
  parts.forEach((part, index) => {
    if (index) page.append(copy("cut-line-template"));
    page.append(...paragraphBlocks(part));
    const piece = copy("cut-chunk-template");
    fill(piece, {chunk: part.shown.chunk});
    piece.querySelector('[data-slot="paragraphs"]').append(...paragraphBlocks(part));
    list.append(piece);
  });
  document.getElementById("cut-picture").replaceChildren(cut);

  const card = copy("chunk-template");
  card.querySelector('[data-slot="name"]').append(nameOf(example));
  fill(card, {summary: example.shown.summary});
  const words = card.querySelector('[data-slot="paragraphs"]');
  for (const paragraph of example.shown.paragraphs) {
    const line = document.createElement("p");
    if (paragraph.heading) line.className = "policy-heading";
    line.textContent = paragraph.text;
    words.append(line);
  }
  document.getElementById("chunk-picture").replaceChildren(card);
}

/**
 * Draw the last two stops of the picture "The question uses an old policy's words" from the
 * run's data. The first shows the three places of the replaced chunk that ranked highest
 * after merging. The second shows the merged list before and after the move: the `handed`
 * chunks that are handed over and the replaced chunks, each at its place, with a count of the
 * chunks left out between them.
 */
function drawMove(chunks, handed) {
  const moved = chunks.filter(chunk => chunk.replaced && chunk.place_after_move !== chunk.merged_place);
  if (!moved.length) return;
  const first = moved.reduce((best, chunk) => chunk.merged_place < best.merged_place ? chunk : best);
  const firsts = copy("firsts-template");
  firsts.querySelector('[data-slot="name"]').append(nameOf(first));
  fillChunk(firsts, first);
  document.getElementById("firsts-picture").replaceChildren(firsts);

  const drawn = chunks.filter(chunk => chunk.place_after_move <= handed || moved.includes(chunk));
  const picture = copy("move-template");
  for (const [slot, field] of [["before", "merged_place"], ["after", "place_after_move"]]) {
    const list = picture.querySelector(`[data-slot="${slot}"]`);
    const skip = count => {
      const gap = copy("move-skip-template");
      fill(gap, {count});
      list.append(gap);
    };
    let last = 0;
    for (const chunk of [...drawn].sort((a, b) => a[field] - b[field])) {
      if (chunk[field] - last > 1) skip(chunk[field] - last - 1);
      const row = copy("move-row-template"), up = chunk.merged_place - chunk.place_after_move;
      row.firstElementChild.dataset.kind = chunk.kind;
      row.querySelector('[data-slot="name"]').append(nameOf(chunk));
      fill(row, {place: chunk[field], by: Math.abs(up)});
      // Only the list after the move says how far each chunk moved.
      if (slot === "after" && up) row.querySelector(`[data-way="${up > 0 ? "up" : "down"}"]`).hidden = false;
      list.append(row);
      last = chunk[field];
    }
    if (last < chunks.length) skip(chunks.length - last);
  }
  document.getElementById("move-picture").replaceChildren(picture);
}

/** Return a map from each chunk to its row, counted from 1, when sorted by `key(chunk)`. */
function rowsBy(chunks, key) {
  const sorted = [...chunks].sort((a, b) => {
    const [first, second] = [key(a), key(b)];
    return first[0] - second[0] || first[1] - second[1];
  });
  return new Map(sorted.map((chunk, index) => [chunk, index + 1]));
}

/**
 * Return `count` points on a spiral around [0, 0], the first one nearest. Each turn lies one
 * tile further out than the turn before, so no two tiles overlap.
 */
function spiral(count) {
  const points = [];
  let turn = 1;
  for (let index = 0; index < count; index++) {
    const angle = turn * 2 * Math.PI;
    points.push([CLOUD_TURN_X * turn * Math.cos(angle), CLOUD_TURN_Y * turn * Math.sin(angle)]);
    turn += CLOUD_SPACING / (Math.PI * (CLOUD_TURN_X + CLOUD_TURN_Y) * turn);
  }
  return points;
}

/**
 * Return a path between two columns: level from (x1, y1), a 45-degree turn, upright along
 * x = lane, another turn, and level to (x2, y2).
 */
function joinPath(x1, y1, x2, y2, lane) {
  const rise = y2 - y1;
  if (!rise) return `M${x1},${y1} H${x2}`;
  const turn = Math.min(BEND, Math.abs(rise) / 2), across = Math.sign(x2 - x1), down = Math.sign(rise);
  return `M${x1},${y1} H${lane - across * turn} L${lane},${y1 + down * turn} V${y2 - down * turn} L${lane + across * turn},${y2} H${x2}`;
}

/** Run the board: build its tiles, and show one of its views at a time. */
function runBoard(data) {
  const picture = document.getElementById("played"), board = document.getElementById("board");
  const stage = document.getElementById("stage"), dock = stage.querySelector(".dock");
  // The words for each view, in order. Each names its step first.
  const views = [...document.querySelectorAll("#views > li")];
  const chunks = data.candidates, handed = data.handed_over;
  const back = document.getElementById("back"), forward = document.getElementById("continue");
  const panel = document.getElementById("chosen"), live = document.getElementById("view-live");
  const count = document.getElementById("count"), progress = dock.querySelector('[role="progressbar"]');
  const rows = {
    meaning: rowsBy(chunks, chunk => [chunk.place_by_meaning, chunk.merged_place]),
    words: rowsBy(chunks, chunk => [chunk.place_by_words, chunk.merged_place]),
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
    swatch.textContent = chunks.find(chunk => chunk.kind === swatch.dataset.kind)?.letter ?? "";
  }
  // The legend shows a tile between two small numbers: the two places of the chunk the test expects.
  fillChunk(picture.querySelector(".key-places"), chunks.find(chunk => chunk.expected) ?? chunks[0]);

  // One tile for each chunk in each of the three columns.
  const tokens = [];
  for (const column of ["meaning", "merged", "words"]) {
    chunks.forEach((chunk, index) => {
      const element = copy("token-template").firstElementChild;
      element.dataset.column = column;
      element.dataset.kind = chunk.kind;
      element.querySelector(".code").textContent = chunk.code;
      for (const slot of element.querySelectorAll('[data-slot="name"]')) slot.append(nameOf(chunk));
      fillChunk(element, chunk);
      if (column !== "merged") for (const badge of element.querySelectorAll(".from")) badge.remove();
      element.classList.toggle("is-cited", chunk.cited);
      element.classList.toggle("is-expected", chunk.expected);
      board.append(element);
      tokens.push({
        element, column, chunk, index, box: null,
        place: element.querySelector(".place"), says: [...element.querySelectorAll("[data-says]")],
      });
    });
  }
  const tableRows = document.getElementById("ranking-rows");
  for (const chunk of chunks) {
    const row = document.createElement("tr"), head = document.createElement("th");
    head.scope = "row";
    head.append(nameOf(chunk));
    row.append(head);
    for (const field of PLACES) {
      const cell = document.createElement("td");
      cell.textContent = chunk[field];
      row.append(cell);
    }
    tableRows.append(row);
  }

  // `view` is the view on show, counted from 1.
  let view = 1, chosen = null, hovered = null, nameWidth = 0, width = 0;
  // The tile the Tab key lands on: at first, the chunk closest in meaning.
  let current = {column: "meaning", index: chunks.findIndex(chunk => rows.meaning.get(chunk) === 1)};

  /** Return the widest chunk name, in pixels, in the tiles' font. */
  function measureNames() {
    const style = getComputedStyle(tokens[0].element), pen = document.createElement("canvas").getContext("2d");
    pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    return Math.max(...tokens.slice(0, chunks.length).map(token => pen.measureText(token.element.querySelector(".name").textContent).width));
  }

  /** Return whether the view on show has `column`. */
  function shows(column) {
    return column === "meaning" || (column === "words" && view >= 3) || (column === "merged" && view >= 4);
  }

  /** Return a chunk's row in `column` in the view on show, counted from 1. */
  function rowOf(chunk, column) {
    if (column === "merged") return view >= 5 ? chunk.place_after_move : chunk.merged_place;
    return rows[column].get(chunk);
  }

  /** Return the number a tile shows: the chunk's place in that column's ranking. */
  function placeOf(chunk, column) {
    if (column === "merged") return view >= 5 ? chunk.place_after_move : chunk.merged_place;
    return column === "meaning" ? chunk.place_by_meaning : chunk.place_by_words;
  }

  /**
   * Return which of a tile's spoken parts fit its column and the view on show. The parts'
   * words are in index.html, under these names.
   */
  function saysOf(chunk, column) {
    const merged = column === "merged";
    return {
      meaning: column === "meaning" && view >= 2,
      words: column === "words",
      merged: merged && view === 4,
      moved: merged && view >= 5,
      both: merged && view < 7,
      handed: merged && view >= 6 && chunk.place_after_move <= handed,
      cited: merged && view === 7 && chunk.cited,
      expected: merged && view === 7 && chunk.expected,
    };
  }

  /**
   * Return where everything sits for the board's present width: the three columns, their
   * tile widths, and whether the tiles have room for full names.
   */
  function measure() {
    const usable = width - 2 * SIDE_ROOM, badges = 2 * (BADGE + JOIN);
    // why: a full tile holds its place number, its name, its padding and its cut corner.
    const named = Math.ceil(nameWidth) + 44;
    const full = 3 * named + badges + 2 * NAMED_GAP <= usable;
    const side = full ? named : Math.max(40, Math.min(88, Math.floor((usable - 2 * GAP_MIN - badges) / 3)));
    const gap = Math.min(GAP_MAX, (usable - 3 * side - badges) / 2);
    const left = SIDE_ROOM + (usable - (3 * side + badges + 2 * gap)) / 2;
    const merged = left + side + gap;
    return {
      full, side, gap,
      x: {meaning: left, merged, words: merged + side + badges + gap},
      w: {meaning: side, merged: side + badges, words: side},
    };
  }

  /** Draw the lines for the view on show: joins, shared places, and the move to the bottom. */
  function drawWires(layout, lit) {
    const middle = TILE / 2, y = row => HEAD + (row - 1) * PITCH + middle, lines = [];
    const add = (group, kind, path, late) => {
      const holder = svg("g", {"data-kind": kind, class: late ? "late" : ""});
      holder.append(svg("path", {class: "casing", d: path}), svg("path", {class: "core", d: path}));
      group.push(holder);
      return holder;
    };
    // A bracket beside each run of tiles that share a place.
    for (const column of ["meaning", "words"]) {
      if (!shows(column) || view < 2) continue;
      const edge = column === "meaning" ? layout.x.meaning - 5 : layout.x.words + layout.w.words + 5;
      const tick = column === "meaning" ? 3 : -3, byPlace = new Map();
      for (const chunk of chunks) {
        const place = placeOf(chunk, column), row = rows[column].get(chunk);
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
    if (view >= 4) {
      const joined = chunks.filter(chunk => chunk === lit || (view === 4 && chunk.kind !== "other"));
      for (const side of ["meaning", "words"]) {
        const from = side === "meaning" ? layout.x.meaning + layout.w.meaning : layout.x.words;
        const to = side === "meaning" ? layout.x.merged : layout.x.merged + layout.w.merged;
        const sorted = [...joined].sort((a, b) => rowOf(b, side) - rowOf(a, side));
        sorted.forEach((chunk, lane) => {
          const laneX = from + (to - from) * (lane + 1) / (sorted.length + 1);
          const path = joinPath(from, y(rowOf(chunk, side)), to, y(rowOf(chunk, "merged")), laneX);
          add(lines, chunk === lit && chunk.kind === "other" ? "lit" : chunk.kind, path, chunk !== lit);
        });
      }
    }
    // The route each replaced chunk took to the bottom of the merged list.
    if (view === 5) {
      const start = layout.x.merged + layout.w.merged, moved = chunks.filter(chunk => chunk.replaced && chunk.place_after_move !== chunk.merged_place);
      moved.forEach((chunk, lane) => {
        const laneX = start + layout.gap * (lane + 1) / (moved.length + 1), from = y(chunk.merged_place) - PITCH / 2, to = y(chunk.place_after_move);
        const holder = add(lines, "old", `M${start + 2},${from} H${laneX - BEND} L${laneX},${from + BEND} V${to - BEND} L${laneX - BEND},${to} H${start + 9}`, true);
        holder.append(svg("path", {class: "head", d: `M${start + 10},${to - 6} L${start + 1},${to} L${start + 10},${to + 6} Z`}));
      });
    }
    wires.replaceChildren(...lines);
  }

  /** Draw the board's view. With `moving` false, everything takes its place at once. */
  function render(moving = true) {
    width = board.clientWidth;
    const layout = measure(), lit = hovered ?? chosen;
    board.classList.toggle("no-motion", !moving);
    board.dataset.frame = view;
    board.dataset.density = layout.full ? "full" : "compact";
    // The first view: a spiral around the question, as wide as the board allows.
    const spread = Math.max(.8, Math.min(1.6, (width / 2 - CLOUD_TILE / 2 - SIDE_ROOM) / cloudReach[0]));
    const cloudHeight = 2 * cloudReach[1] * spread + TILE + 32;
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
        const [x, y] = cloud[chunk.place_by_meaning - 1];
        token.box = {x: width / 2 + x * spread - CLOUD_TILE / 2, y: cloudHeight / 2 + y * spread - TILE / 2, w: CLOUD_TILE};
      } else {
        token.box = {x: layout.x[at], y: HEAD + (row - 1) * PITCH, w: layout.w[at]};
      }
      place(element, token.box.x, token.box.y, token.box.w);
      element.style.setProperty("--order", row);
      token.place.textContent = placeOf(chunk, column);
      const says = saysOf(chunk, column);
      for (const part of token.says) part.hidden = !says[part.dataset.says];
      element.classList.toggle("is-off", !shown);
      element.classList.toggle("is-dim", (view >= 5 && column !== "merged") || (view >= 6 && column === "merged" && chunk.place_after_move > handed));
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
    band.classList.toggle("is-off", view < 6);
    for (const element of picture.querySelectorAll("[data-from], [data-until]")) {
      const on = view >= Number(element.dataset.from ?? 1) && view <= Number(element.dataset.until ?? views.length);
      if (element.classList.contains("col-head")) element.classList.toggle("is-off", !on);
      else element.hidden = !on;
    }
    // The chosen chunk's panel: under its tile, or over it when it would pass the board's foot.
    const anchor = chosen && tokens.find(token => token.chunk === chosen && token.column === current.column);
    panel.hidden = !anchor;
    if (anchor) {
      panel.querySelector('[data-slot="name"]').replaceChildren(nameOf(chosen));
      panel.querySelector('[data-if="replaced"]').hidden = !chosen.replaced;
      fillChunk(panel, chosen);
      const wide = Math.min(PANEL_WIDTH, width - 2 * SIDE_ROOM);
      const left = Math.max(SIDE_ROOM, Math.min(width - SIDE_ROOM - wide, anchor.box.x + anchor.box.w / 2 - wide / 2));
      panel.style.setProperty("--w", `${wide}px`);
      const tall = panel.offsetHeight, under = anchor.box.y + TILE + PANEL_GAP, over = anchor.box.y - PANEL_GAP - tall;
      place(panel, left, under + tall > height && over >= 0 ? over : under);
    }
    drawWires(layout, view >= 2 ? lit : null);
  }

  /** Return whether enough of the board shows, above its bar, for the reader to see tiles move. */
  function inSight() {
    const box = board.getBoundingClientRect(), foot = Math.min(box.bottom, dock.getBoundingClientRect().top);
    return foot - Math.max(box.top, 0) >= Math.min(IN_SIGHT, box.height);
  }

  /** Show the words of the view on show, and set the bar's buttons, count and strip for it. */
  function showView() {
    views.forEach((item, index) => { item.hidden = index !== view - 1; });
    back.disabled = view === 1;
    forward.disabled = view === views.length;
    // why: a button that is switched off while it holds the keyboard's place would drop it.
    if (document.activeElement === forward && forward.disabled) back.focus();
    if (document.activeElement === back && back.disabled) forward.focus();
    progress.setAttribute("aria-valuenow", view);
    progress.setAttribute("aria-valuemax", views.length);
    progress.style.setProperty("--progress", `${view / views.length * 100}%`);
    count.querySelector('[data-count="now"]').textContent = view;
    count.querySelector('[data-count="all"]').textContent = views.length;
  }

  /** Go to view `target`: draw it, and tell screen readers what it shows. */
  function go(target) {
    const next = Math.max(1, Math.min(views.length, target)), last = view;
    if (next === last) return;
    view = next;
    if (!shows(current.column)) current.column = "meaning";
    showView();
    // why: a view's name ends without a full stop, and a screen reader would run it into the
    // words after it.
    live.textContent = [...views[view - 1].children].map(part => part.textContent.replace(/\s+/g, " ").trim()).join(". ");
    // why: the first view is far shorter than the others. A reader deep in the tall board
    // would be left looking at what comes after the short one.
    const resized = (last === 1) !== (view === 1) && board.getBoundingClientRect().top < 0;
    if (resized || !inSight()) stage.scrollIntoView({block: "start", behavior: "instant"});
    render();
  }

  /** Move the keyboard's place to the tile of chunk `index` in `column`, and choose its chunk. */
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
    const columns = ["meaning", "merged", "words"].filter(shows), across = {ArrowLeft: -1, ArrowRight: 1}[event.key];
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

  nameWidth = measureNames();
  showView();
  render(false);
  new ResizeObserver(() => {
    if (board.clientWidth !== width) render(false);
  }).observe(board);
  document.fonts.ready.then(() => {
    nameWidth = measureNames();
    render(false);
  });
}

// The theme switch. It keeps the prototypes' storage key, so one choice serves every page.
const theme = document.getElementById("theme");
try {
  const saved = localStorage.getItem("direction-theme");
  if (saved === "light" || saved === "dark") root.dataset.theme = saved;
} catch { /* A browser may deny storage; the system's setting still applies. */ }
function isDark() {
  return root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
}
function showTheme() {
  for (const label of theme.querySelectorAll("[data-theme-is]")) label.hidden = label.dataset.themeIs !== (isDark() ? "dark" : "light");
}
theme.addEventListener("click", () => {
  root.dataset.theme = isDark() ? "light" : "dark";
  try { localStorage.setItem("direction-theme", root.dataset.theme); } catch { /* The choice still applies to this page. */ }
  showTheme();
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", showTheme);
showTheme();

try {
  const response = await fetch("rankings.json");
  if (!response.ok) throw new Error(`rankings.json: HTTP ${response.status}`);
  const data = await response.json();
  setKinds(data.candidates);
  drawLoading(data.candidates);
  drawMove(data.candidates, data.handed_over);
  runBoard(data);
} catch (error) {
  // Without the data, each picture keeps the words that describe it.
  root.classList.remove("js");
  document.getElementById("load-error").hidden = false;
  throw error;
}
