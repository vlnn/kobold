"use strict";

const NEAREST = 8;
const SEED = 7;
const PLAY_SECONDS = 14;
const HUB_NAMES_UNTIL = 3;
const HUB_NAME_ABOVE = 18;
const HUB_FONT = "600 13px -apple-system, sans-serif";
const TITLES_UNDER = 70;
const KIN_TITLES_FROM = 1.5;
const GRASP = 14;
const A_DRAG = 4;
const CLOSEST = 0.5, DEEPEST = 40;
const GLOW = 64;
const STATE_HUES = { read: "hsl(130 70% 58%)", reading: "hsl(35 95% 60%)" };
const UNKNOWN = "hsl(220 12% 55%)";
const LIFT = 0.7;
const EYE = 4;
const TURN_PER_PIXEL = 0.006;
const STEEPEST = 1.45;
const LEVEL = { turn: 0, tilt: 0 };
const RAISED = { turn: -0.5, tilt: 1.05 };
const RISE_MS = 700;
const ROOM_FOR_HEIGHT = 0.38;
const HIGHER_ON_SCREEN = 0.08;
const POST = [-1.08, 1.08];
const POST_MARKS = 5;
const RANGES = { y: "year written", m: "date added", b: "file size", p: "how far read", k: "stars", o: "last opened", n: "place in series" };
const PLACE_HUES = { nook: "hsl(35 95% 60%)", vault: "hsl(130 60% 55%)", library: "hsl(215 60% 64%)" };
const TWIN_BITS = 12;
const LOVED = 5;
const SENT = 10;
const MOST_SENT = 600;
const RINGS = [0.25, 0.5, 0.75, 1];
const ROUND = 72;
const TITLE_FONT = "11px -apple-system, sans-serif";
const READ = "130, 220, 150";
const AROUND_ZOOM = 0.85;
const TWIN_LINE = "rgba(255, 255, 255, 0.7)";
const PALE = "rgba(233, 230, 220, 0.35)";
const MEGABYTE = 1048576;

const stars = JSON.parse(document.getElementById("stars").textContent);
const count = stars.length;
const linked = Math.max(0, Math.min(NEAREST, count - 1));
const sigs = signed(stars.map(star => star.h));
const links = nearest(sigs, count, linked);
const pulls = closeness(sigs, links, count, linked);
const at = laidOut(count, links, pulls, linked, { seed: SEED });
const groups = clumps(links, pulls, count, linked);
const hubs = groups.map(hubOf).filter(hub => hub.name).sort((a, b) => b.books - a.books);
const odd = oddOnes(links, pulls, count, linked, stars.map(star => star.g));
const pairs = twins(sigs, links, count, linked, TWIN_BITS, stars.map(calledAs));
const readInOrder = stars.map((_, i) => i).filter(i => stars[i].s === "read" && stars[i].r).sort((a, b) => stars[a].r - stars[b].r || a - b);
const sought = stars.map(star => `${star.t} ${star.a} ${star.y || ""} ${star.g}`.toLowerCase());
const drawnTo = countedIn(links);
const years = stars.map(star => star.y).filter(Boolean);
const oldest = Math.min(...years), newest = Math.max(...years);
const FEWER = Math.max(0.8, Math.min(2, 24 / Math.sqrt(count || 1)));

const sky = document.getElementById("sky"), pen = sky.getContext("2d"), card = document.getElementById("card");
const view = { x: 0, y: 0, zoom: 1, ...LEVEL };
const lying = new Float64Array(count);
const lift = { by: "", from: lying, to: lying, along: 1, off: 0, marks: [], run: null };
const spot = { from: at, to: at, along: 1, centre: -1, run: null };
const look = { colour: "genre", found: null, only: null, by: "", picked: null, kept: -1, under: -1, rank: null, shown: count, named: [], box: null };
const ONLY = {
  odd: () => odd.flatMap((genre, i) => (genre ? [i] : [])),
  twins: () => pairs.flat(),
  path: () => readInOrder,
  unopened: () => untouched(groups, stars.map(star => Boolean(star.s))).flat(),
  loved: () => stars.flatMap((star, i) => (star.k >= LOVED ? [i] : [])),
};
const glows = new Map();
let waiting = false;

// a writer and a title as two copies of one book would share them, whatever the case and the marks
function calledAs(star) {
  const title = star.t.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  return title && star.w ? `${star.w.toLowerCase()} ${title}` : "";
}

// a clump's name stands over its topmost book, clear of the lights
function hubOf(members) {
  const across = members.reduce((sum, i) => sum + at[2 * i], 0) / members.length;
  return { name: called(members, stars), x: across, y: Math.min(...members.map(i => at[2 * i + 1])), members, books: members.length };
}

// how high a book stands now: on its way from where it stood to where the chosen range puts it
function heightOf(i) {
  return lift.from[i] + (lift.to[i] - lift.from[i]) * lift.along;
}

function middleHeight(members) {
  return members.reduce((sum, i) => sum + heightOf(i), 0) / members.length;
}

// how many books count each one among their nearest: the ones many lean on shine larger
function countedIn(all) {
  const times = new Uint16Array(count);
  for (const other of all) if (other >= 0) times[other]++;
  return times;
}

function hueOf(words) {
  let hash = 0;
  for (const letter of words) hash = (Math.imul(hash, 31) + letter.codePointAt(0)) >>> 0;
  return hash % 360;
}

function byGenre(star) {
  return star.g ? `hsl(${hueOf(star.g)} 80% 62%)` : UNKNOWN;
}

function byAge(star) {
  if (!star.y) return UNKNOWN;
  const along = newest > oldest ? (star.y - oldest) / (newest - oldest) : 1;
  return `hsl(${Math.round(30 + 180 * along)} 85% 62%)`;
}

function byState(star) {
  return STATE_HUES[star.s] || "hsl(215 25% 60%)";
}

function byPlace(star) {
  return PLACE_HUES[star.l] || UNKNOWN;
}

// the more stars the warmer and brighter; a book without any stays grey
function byStars(star) {
  return star.k ? `hsl(${20 + 7 * star.k} ${50 + 10 * star.k}% ${38 + 6 * star.k}%)` : UNKNOWN;
}

const COLOURED = { genre: byGenre, age: byAge, state: byState, place: byPlace, stars: byStars };

function glowOf(colour) {
  if (glows.has(colour)) return glows.get(colour);
  const made = document.createElement("canvas");
  made.width = made.height = GLOW;
  const brush = made.getContext("2d"), fade = brush.createRadialGradient(GLOW / 2, GLOW / 2, 0, GLOW / 2, GLOW / 2, GLOW / 2);
  fade.addColorStop(0, "#fff");
  fade.addColorStop(0.1, colour);
  fade.addColorStop(0.35, colour.replace(")", " / 0.35)"));
  fade.addColorStop(1, "transparent");
  brush.fillStyle = fade;
  brush.fillRect(0, 0, GLOW, GLOW);
  glows.set(colour, made);
  return made;
}

// a map lifted off the ground is drawn smaller, so that its height has room on the screen
function reach() {
  return Math.min(sky.clientWidth, sky.clientHeight) * 0.42 * view.zoom * (1 - ROOM_FOR_HEIGHT * lift.off);
}

// a lifted map stands a little higher on the screen: its near edge is the largest part of it
function middle() {
  return [sky.clientWidth / 2, sky.clientHeight * (0.5 - HIGHER_ON_SCREEN * lift.off)];
}

// across and down the screen, and how much larger the eye sees what stands nearer to it
function onScreen(x, y, z = 0) {
  const [across, down, towards] = turned(x - view.x, y - view.y, z * LIFT, view.turn, view.tilt), near = nearness(towards, EYE);
  const [cx, cy] = middle();
  return [cx + across * reach() * near, cy + down * reach() * near, near];
}

// where a book lies now: on the map, round a chosen book, or on its way between the two
function whereOf(i) {
  return [between(spot.from[2 * i], spot.to[2 * i], spot.along), between(spot.from[2 * i + 1], spot.to[2 * i + 1], spot.along)];
}

function placeOf(i) {
  return onScreen(...whereOf(i), heightOf(i));
}

function inSight([x, y]) {
  return x > -GLOW && y > -GLOW && x < sky.clientWidth + GLOW && y < sky.clientHeight + GLOW;
}

function isOut(i) {
  return !look.rank || look.rank[i] < look.shown;
}

// what was found, what the page was asked to light and what was picked narrow the lit books together
function isFaint(i) {
  return [look.found, look.only, look.picked].some(among => among && !among.has(i));
}

function isNarrowed() {
  return Boolean(look.found || look.only || look.picked);
}

// a small library gets larger lights, and they grow a little as the view closes in
function sizeOf(i, near = 1) {
  return (4 + 1.2 * Math.sqrt(drawnTo[i])) * FEWER * Math.min(2.6, 0.8 + 0.2 * view.zoom) * near;
}

function inFocus() {
  return look.kept >= 0 ? look.kept : look.under;
}

function drawStars() {
  const paint = COLOURED[look.colour];
  pen.globalCompositeOperation = "lighter";
  for (let i = 0; i < count; i++) {
    const place = placeOf(i);
    if (!isOut(i) || !inSight(place)) continue;
    const size = sizeOf(i, place[2]);
    pen.globalAlpha = (isFaint(i) ? 0.08 : 0.9) * Math.min(1, place[2]);
    pen.drawImage(glowOf(paint(stars[i])), place[0] - size, place[1] - size, 2 * size, 2 * size);
  }
  pen.globalCompositeOperation = "source-over";
  pen.globalAlpha = 1;
}

// the nearest that are kin: a line to a chance neighbour would say more than the books do
function neighboursOf(i) {
  const near = [];
  for (let n = 0; n < linked; n++) {
    const other = links[i * linked + n];
    if (other >= 0 && pulls[i * linked + n] >= KIN && isOut(other)) near.push(other);
  }
  return near;
}

function drawLinks(i) {
  const [x, y] = placeOf(i);
  pen.strokeStyle = "rgba(255, 255, 255, 0.3)";
  pen.lineWidth = 1;
  pen.beginPath();
  for (const other of neighboursOf(i)) {
    const [ox, oy] = placeOf(other);
    pen.moveTo(x, y);
    pen.lineTo(ox, oy);
  }
  pen.stroke();
}

function write(words, [x, y], font, colour, align = "left") {
  pen.font = font;
  pen.textAlign = align;
  pen.fillStyle = colour;
  pen.fillText(words, x, y);
}

function overlap(one, other) {
  return Math.abs(one.x - other.x) < (one.wide + other.wide) / 2 + 6 && Math.abs(one.y - other.y) < 16;
}

// the larger clumps are named first, and a name that would lie over another is left out until the view closes in
function drawHubNames() {
  const written = [];
  look.named = written;
  if (view.zoom >= HUB_NAMES_UNTIL || spot.centre >= 0) return;
  pen.font = HUB_FONT;
  for (const hub of hubs) {
    const [x, y] = onScreen(hub.x, hub.y, middleHeight(hub.members)), box = { x, y: y - HUB_NAME_ABOVE, wide: pen.measureText(hub.name).width, hub };
    if (written.some(other => overlap(box, other))) continue;
    written.push(box);
    write(hub.name, [box.x, box.y], HUB_FONT, "rgba(233, 230, 220, 0.8)", "center");
  }
}

function titlePlace(i) {
  const [x, y, near] = placeOf(i);
  return [x + sizeOf(i, near) * 0.6 + 3, y + 4];
}

function titleBeside(i, colour) {
  write(stars[i].t, titlePlace(i), TITLE_FONT, colour);
}

// a title that would lie over one already written is left out: books close together are read by closing in
function titlesApart(seen) {
  const written = [];
  pen.font = TITLE_FONT;
  return seen.filter(i => {
    const [x, y] = titlePlace(i), wide = pen.measureText(stars[i].t).width, box = { x: x + wide / 2, y, wide };
    return !written.some(other => overlap(box, other)) && written.push(box);
  });
}

function inView() {
  const seen = [];
  for (let i = 0; i < count; i++) if (isOut(i) && !isFaint(i) && inSight(placeOf(i))) seen.push(i);
  return seen;
}

// titles appear once few enough books are in sight to read them
function drawTitles() {
  const seen = inView();
  if (seen.length <= TITLES_UNDER && (view.zoom > 1.5 || isNarrowed())) titlesApart(seen).forEach(i => titleBeside(i, "rgba(233, 230, 220, 0.7)"));
}

function stroke(points, colour, dash = []) {
  pen.strokeStyle = colour;
  pen.lineWidth = 1;
  pen.setLineDash(dash);
  pen.beginPath();
  points.forEach(([x, y], n) => (n ? pen.lineTo(x, y) : pen.moveTo(x, y)));
  pen.stroke();
  pen.setLineDash([]);
}

// the ground the map was lifted off: the books that do not say lie on it
function drawGround() {
  const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]];
  stroke(corners.map(([x, y]) => onScreen(x, y, GROUND)), "rgba(233, 230, 220, 0.14)");
}

// a post at the corner of the ground, marked with the values found at its heights
function drawPost() {
  const foot = onScreen(...POST, GROUND), head = onScreen(...POST, 1), font = "11px -apple-system, sans-serif";
  stroke([foot, head], PALE);
  for (const mark of lift.marks) {
    const [x, y] = onScreen(...POST, mark.at);
    stroke([[x - 4, y], [x + 4, y]], PALE);
    write(SAID[lift.by](mark.value), [x - 8, y + 4], font, "rgba(233, 230, 220, 0.7)", "right");
  }
  write(RANGES[lift.by], [head[0], head[1] - 10], font, "rgba(233, 230, 220, 0.7)", "center");
}

function drawDepth() {
  if (!lift.by) return;
  drawGround();
  drawPost();
}

// a line down to the ground shows over which place of the map a lifted book stands
function drawStem(i) {
  if (lift.by) stroke([placeOf(i), onScreen(...whereOf(i), GROUND)], PALE, [2, 4]);
}

function floor() {
  return lift.by ? GROUND : 0;
}

function ring(far) {
  return Array.from({ length: ROUND + 1 }, (_, n) => onScreen(far * Math.cos((2 * Math.PI * n) / ROUND), far * Math.sin((2 * Math.PI * n) / ROUND), floor()));
}

function alikeAt(far) {
  const share = Math.round(100 * Math.cos((Math.PI * far) / 2));
  return share > 0 ? `${share}% alike` : "nothing in common";
}

// round a chosen book: rings at even steps of unlikeness, the last where books have nothing in common with it
function drawRings() {
  if (spot.centre < 0) return;
  for (const far of RINGS) {
    stroke(ring(far), "rgba(233, 230, 220, 0.12)");
    write(alikeAt(far), onScreen(0, -far, floor()), "10px -apple-system, sans-serif", "rgba(233, 230, 220, 0.45)", "center");
  }
}

function shownIn(order) {
  return order.filter(i => isOut(i) && !isFaint(i));
}

// the reading as a path across the map, from the first book finished to the last
function drawPath() {
  const walked = shownIn(readInOrder), steps = Math.max(1, walked.length - 1);
  if (look.by !== "path" || !walked.length) return;
  // the older a step of the path, the fainter: the last books read stand out
  for (let n = 1; n < walked.length; n++) stroke([placeOf(walked[n - 1]), placeOf(walked[n])], `rgba(${READ}, ${(0.1 + (0.65 * n) / steps).toFixed(2)})`);
  for (const i of new Set([walked[0], walked[walked.length - 1]])) {
    const [x, y] = placeOf(i);
    write(whenOf(stars[i], "r"), [x, y - 10], TITLE_FONT, `rgba(${READ}, 0.9)`, "center");
  }
}

function drawTwins() {
  if (look.by !== "twins") return;
  for (const [one, other] of pairs) if (isOut(one) && isOut(other) && !isFaint(one) && !isFaint(other)) stroke([placeOf(one), placeOf(other)], TWIN_LINE);
}

function drawBox() {
  if (!look.box) return;
  const { x0, y0, x1, y1 } = look.box;
  stroke([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], "rgba(233, 230, 220, 0.7)", [4, 4]);
}

function drawFocus() {
  const i = inFocus();
  if (i < 0 || !isOut(i)) return;
  drawStem(i);
  drawLinks(i);
  if (view.zoom > KIN_TITLES_FROM) neighboursOf(i).forEach(other => titleBeside(other, "rgba(233, 230, 220, 0.85)"));
  titleBeside(i, "#fff");
}

function draw() {
  waiting = false;
  const ratio = window.devicePixelRatio || 1;
  pen.setTransform(ratio, 0, 0, ratio, 0, 0);
  pen.clearRect(0, 0, sky.clientWidth, sky.clientHeight);
  drawDepth();
  drawRings();
  drawPath();
  drawStars();
  drawTwins();
  drawHubNames();
  drawTitles();
  drawFocus();
  drawBox();
}

function redraw() {
  if (!waiting) requestAnimationFrame(draw);
  waiting = true;
}

function sized() {
  const ratio = window.devicePixelRatio || 1;
  sky.width = sky.clientWidth * ratio;
  sky.height = sky.clientHeight * ratio;
  redraw();
}

function starNear(x, y) {
  let best = -1, least = GRASP * GRASP;
  for (let i = 0; i < count; i++) {
    if (!isOut(i) || isFaint(i)) continue;
    const [sx, sy] = placeOf(i), apartSquared = (sx - x) ** 2 + (sy - y) ** 2;
    if (apartSquared < least) [best, least] = [i, apartSquared];
  }
  return best;
}

function line(tag, words) {
  const made = document.createElement(tag);
  made.textContent = words;
  return made;
}

function joined(...parts) {
  return parts.filter(Boolean).join(" · ");
}

function told(i) {
  const star = stars[i], about = document.createElement("div");
  const more = lift.by && lift.by !== "y" ? whenOf(star, lift.by) : "";
  const given = lift.by === "k" ? "" : SAID.k(star.k);
  const lines = [joined(star.a, star.y || ""), star.g, joined(star.l, star.s, given, more), odd[i] ? `its kin are ${odd[i]}` : ""];
  about.append(line("strong", star.t), ...lines.filter(Boolean).map(words => line("span", words)));
  return about;
}

function coverOf(star) {
  const cover = document.createElement("img");
  cover.src = star.c;
  cover.alt = "";
  return cover;
}

function showCard(i, x, y) {
  card.hidden = i < 0;
  if (i < 0) return;
  card.replaceChildren(...(stars[i].c ? [coverOf(stars[i])] : []), told(i));
  card.style.left = `${Math.min(x + 16, sky.clientWidth - 340)}px`;
  card.style.top = `${Math.min(y + 16, sky.clientHeight - 150)}px`;
}

function pointed(event) {
  look.under = starNear(event.clientX, event.clientY);
  const i = inFocus();
  if (look.kept >= 0) showCard(i, ...placeOf(i));
  else showCard(i, event.clientX, event.clientY);
  redraw();
}

function movedBy(from, dx, dy) {
  const [x, y] = unturned(dx / reach(), dy / reach(), view.turn, view.tilt);
  view.x = from.vx - x;
  view.y = from.vy - y;
}

// a lifted map turns under the pointer as a thing held would: to the side round its middle, up and down between flat and edge-on
function turnedBy(from, dx, dy) {
  view.turn = from.turn - dx * TURN_PER_PIXEL;
  view.tilt = Math.max(0, Math.min(STEEPEST, from.tilt - dy * TURN_PER_PIXEL));
}

function counted(books) {
  return books === 1 ? "1 book" : `${books} books`;
}

// the lit books, or with every book lit the one that is kept
function lit() {
  if (!isNarrowed()) return look.kept >= 0 ? [look.kept] : [];
  return stars.flatMap((_, i) => (isFaint(i) ? [] : [i]));
}

function saidOf(those) {
  if (!isNarrowed()) return those.length ? stars[those[0]].t : "";
  return those.length > MOST_SENT ? `${counted(those.length)} · the first ${MOST_SENT} go to kobold` : counted(those.length);
}

// the link carries the start of each id: the workflow keeps them and opens with the search that finds them
function linkTo(those) {
  return document.getElementById("lit").dataset.kobold + encodeURIComponent(those.slice(0, MOST_SENT).map(i => stars[i].i.slice(0, SENT)).join(" "));
}

function barShown() {
  const those = lit(), bar = document.getElementById("lit"), around = document.getElementById("around"), send = document.getElementById("send");
  bar.hidden = !those.length && spot.centre < 0;
  document.getElementById("told").textContent = saidOf(those);
  around.hidden = look.kept < 0 && spot.centre < 0;
  around.textContent = spot.centre >= 0 ? "Back to the map" : "Around it";
  send.hidden = !those.length;
  send.href = linkTo(those);
  document.getElementById("unpick").hidden = !look.picked;
}

function picked(those) {
  look.picked = those.length ? new Set(those) : null;
  barShown();
  redraw();
}

function hubUnder(x, y) {
  const found = look.named.find(box => Math.abs(x - box.x) < box.wide / 2 + 4 && Math.abs(y - box.y + 4) < 10);
  return found ? found.hub : null;
}

// a click on a clump's name picks the clump, on a book keeps the book, and on nothing lets both go
function clicked(event) {
  const hub = hubUnder(event.clientX, event.clientY);
  look.kept = hub ? -1 : starNear(event.clientX, event.clientY);
  if (hub || look.kept < 0) picked(hub ? hub.members : []);
  barShown();
}

function inBox({ x0, y0, x1, y1 }, [x, y]) {
  return x >= Math.min(x0, x1) && x <= Math.max(x0, x1) && y >= Math.min(y0, y1) && y <= Math.max(y0, y1);
}

// ⌥ and a drag draws a box, and the lit books in it are the ones picked
function boxed(event) {
  look.box = { x0: event.clientX, y0: event.clientY, x1: event.clientX, y1: event.clientY };
  const moved = now => {
    Object.assign(look.box, { x1: now.clientX, y1: now.clientY });
    redraw();
  };
  const let_go = () => {
    window.removeEventListener("pointermove", moved);
    window.removeEventListener("pointerup", let_go);
    const box = look.box;
    look.box = null;
    picked(stars.flatMap((_, i) => (isOut(i) && !isFaint(i) && inBox(box, placeOf(i)) ? [i] : [])));
  };
  window.addEventListener("pointermove", moved);
  window.addEventListener("pointerup", let_go);
}

function held(event) {
  if (event.altKey) return boxed(event);
  const from = { x: event.clientX, y: event.clientY, vx: view.x, vy: view.y, turn: view.turn, tilt: view.tilt };
  const act = lift.by && !event.shiftKey ? turnedBy : movedBy;
  let dragged = false;
  const moved = now => {
    const dx = now.clientX - from.x, dy = now.clientY - from.y;
    dragged = dragged || Math.hypot(dx, dy) > A_DRAG;
    if (!dragged) return;
    act(from, dx, dy);
    redraw();
  };
  const let_go = now => {
    sky.classList.remove("held");
    window.removeEventListener("pointermove", moved);
    window.removeEventListener("pointerup", let_go);
    if (!dragged) clicked(now);
    pointed(now);
  };
  sky.classList.add("held");
  window.addEventListener("pointermove", moved);
  window.addEventListener("pointerup", let_go);
}

// the point under the cursor stays under it
function zoomed(event) {
  event.preventDefault();
  const before = reach(), [cx, cy] = middle(), dx = event.clientX - cx, dy = event.clientY - cy;
  view.zoom = Math.max(CLOSEST, Math.min(DEEPEST, view.zoom * Math.exp(-event.deltaY * 0.0015)));
  const [x, y] = unturned(dx / before - dx / reach(), dy / before - dy / reach(), view.turn, view.tilt);
  view.x += x;
  view.y += y;
  pointed(event);
}

function searched(typed) {
  const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
  look.found = words.length ? new Set(sought.flatMap((text, i) => (words.every(word => text.includes(word)) ? [i] : []))) : null;
  barShown();
  redraw();
}

function only(by) {
  look.by = by;
  look.only = ONLY[by] ? new Set(ONLY[by]()) : null;
  barShown();
  redraw();
}

function coloured(by) {
  look.colour = by;
  document.querySelectorAll("#colour button").forEach(button => button.classList.toggle("on", button.dataset.colour === by));
  redraw();
}

function rankedBy(key) {
  const order = stars.map((_, i) => i).sort((a, b) => stars[a][key] - stars[b][key] || a - b), rank = new Uint32Array(count);
  order.forEach((i, place) => { rank[i] = place; });
  return { order, rank };
}

function sizeSaid(bytes) {
  return bytes >= MEGABYTE ? `${(bytes / MEGABYTE).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function monthSaid(seconds) {
  return new Date(seconds * 1000).toISOString().slice(0, 7);
}

const SAID = { y: String, m: monthSaid, b: sizeSaid, p: percent => `${percent}%`, k: given => "★".repeat(given), o: monthSaid, n: number => `#${number}`, r: monthSaid };

function whenOf(star, key) {
  return star[key] ? SAID[key](star[key]) : "";
}

function eased(along) {
  return along * along * (3 - 2 * along);
}

function between(one, other, along) {
  return one + (other - one) * along;
}

// the books rise from where they stand to their heights in the chosen range, and a map lifted off the ground is tilted to show them;
// flat again, it lies back under the eye as it was drawn
function lifted(by) {
  const pose = { turn: view.turn, tilt: view.tilt, off: lift.off }, aim = by ? (lift.by ? pose : RAISED) : LEVEL;
  const values = stars.map(star => star[by] || 0), run = {}, began = performance.now();
  Object.assign(lift, { from: Float64Array.from(lying, (_, i) => heightOf(i)), to: by ? heights(values) : lying, along: 0 });
  Object.assign(lift, { by, marks: by ? marks(values, POST_MARKS) : [], run });
  document.getElementById("depth").value = by;
  const step = now => {
    if (lift.run !== run) return;
    const along = Math.min(1, (now - began) / RISE_MS);
    lift.along = eased(along);
    view.turn = between(pose.turn, aim.turn, lift.along);
    view.tilt = between(pose.tilt, aim.tilt, lift.along);
    lift.off = between(pose.off, by ? 1 : 0, lift.along);
    redraw();
    if (along < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function stopped(button, when) {
  look.rank = null;
  look.shown = count;
  button.textContent = "▶";
  when.textContent = "";
  redraw();
}

// the books come out in the order they were written, or the order they came to the library
function played() {
  const button = document.getElementById("play"), when = document.getElementById("when"), key = document.getElementById("order").value;
  if (look.rank) return stopped(button, when);
  const { order, rank } = rankedBy(key), began = performance.now();
  look.rank = rank;
  button.textContent = "■";
  const step = now => {
    if (look.rank !== rank) return;
    look.shown = Math.min(count, Math.ceil(((now - began) / (PLAY_SECONDS * 1000)) * count));
    when.textContent = look.shown ? whenOf(stars[order[look.shown - 1]], key) : "";
    redraw();
    if (look.shown < count) requestAnimationFrame(step);
    else stopped(button, when);
  };
  requestAnimationFrame(step);
}

// a chosen book goes to the middle and the others round it by how unlike it they are; without one the map comes back,
// with the book that was in the middle under the eye
function centred(i) {
  const was = spot.centre, run = {}, began = performance.now(), pose = { x: view.x, y: view.y, zoom: view.zoom };
  const aim = i >= 0 ? { x: 0, y: 0, zoom: AROUND_ZOOM } : { x: was >= 0 ? at[2 * was] : pose.x, y: was >= 0 ? at[2 * was + 1] : pose.y, zoom: pose.zoom };
  const from = Float64Array.from(at, (_, n) => between(spot.from[n], spot.to[n], spot.along));
  Object.assign(spot, { from, to: i >= 0 ? around(sigs, at, count, i) : at, along: 0, centre: i, run });
  barShown();
  const step = now => {
    if (spot.run !== run) return;
    const along = Math.min(1, (now - began) / RISE_MS);
    spot.along = eased(along);
    Object.assign(view, { x: between(pose.x, aim.x, spot.along), y: between(pose.y, aim.y, spot.along), zoom: between(pose.zoom, aim.zoom, spot.along) });
    redraw();
    if (along < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function turnedAround() {
  centred(spot.centre >= 0 ? -1 : look.kept);
}

function doubled(event) {
  const i = starNear(event.clientX, event.clientY);
  if (i < 0) return;
  look.kept = i;
  centred(i);
}

sky.addEventListener("pointermove", pointed);
sky.addEventListener("dblclick", doubled);
sky.addEventListener("pointerdown", held);
sky.addEventListener("pointerleave", () => { look.under = -1; if (look.kept < 0) showCard(-1); redraw(); });
sky.addEventListener("wheel", zoomed, { passive: false });
window.addEventListener("resize", sized);
document.getElementById("find").addEventListener("input", event => searched(event.target.value));
document.querySelectorAll("#colour button").forEach(button => button.addEventListener("click", () => coloured(button.dataset.colour)));
document.getElementById("depth").addEventListener("change", event => lifted(event.target.value));
document.getElementById("only").addEventListener("change", event => only(event.target.value));
document.getElementById("around").addEventListener("click", turnedAround);
document.getElementById("unpick").addEventListener("click", () => picked([]));
document.getElementById("play").addEventListener("click", played);
coloured(look.colour);
lifted(lift.by);
barShown();
sized();
