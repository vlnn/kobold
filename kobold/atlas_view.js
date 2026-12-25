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
const RANGES = { y: "year written", m: "date added", b: "file size" };
const PALE = "rgba(233, 230, 220, 0.35)";
const MEGABYTE = 1048576;

const stars = JSON.parse(document.getElementById("stars").textContent);
const count = stars.length;
const linked = Math.max(0, Math.min(NEAREST, count - 1));
const sigs = signed(stars.map(star => star.h));
const links = nearest(sigs, count, linked);
const pulls = closeness(sigs, links, count, linked);
const at = laidOut(count, links, pulls, linked, { seed: SEED });
const hubs = clumps(links, pulls, count, linked).map(hubOf).filter(hub => hub.name).sort((a, b) => b.books - a.books);
const sought = stars.map(star => `${star.t} ${star.a} ${star.y || ""} ${star.g}`.toLowerCase());
const drawnTo = countedIn(links);
const years = stars.map(star => star.y).filter(Boolean);
const oldest = Math.min(...years), newest = Math.max(...years);
const FEWER = Math.max(0.8, Math.min(2, 24 / Math.sqrt(count || 1)));

const sky = document.getElementById("sky"), pen = sky.getContext("2d"), card = document.getElementById("card");
const view = { x: 0, y: 0, zoom: 1, ...LEVEL };
const lying = new Float64Array(count);
const lift = { by: "", from: lying, to: lying, along: 1, off: 0, marks: [], run: null };
const look = { colour: "genre", found: null, kept: -1, under: -1, rank: null, shown: count };
const glows = new Map();
let waiting = false;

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

const COLOURED = { genre: byGenre, age: byAge, state: byState };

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

function placeOf(i) {
  return onScreen(at[2 * i], at[2 * i + 1], heightOf(i));
}

function inSight([x, y]) {
  return x > -GLOW && y > -GLOW && x < sky.clientWidth + GLOW && y < sky.clientHeight + GLOW;
}

function isOut(i) {
  return !look.rank || look.rank[i] < look.shown;
}

function isFaint(i) {
  return look.found !== null && !look.found.has(i);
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
  if (view.zoom >= HUB_NAMES_UNTIL) return;
  const written = [];
  pen.font = HUB_FONT;
  for (const hub of hubs) {
    const [x, y] = onScreen(hub.x, hub.y, middleHeight(hub.members)), box = { x, y: y - HUB_NAME_ABOVE, wide: pen.measureText(hub.name).width };
    if (written.some(other => overlap(box, other))) continue;
    written.push(box);
    write(hub.name, [box.x, box.y], HUB_FONT, "rgba(233, 230, 220, 0.8)", "center");
  }
}

function titleBeside(i, colour) {
  const [x, y, near] = placeOf(i);
  write(stars[i].t, [x + sizeOf(i, near) * 0.6 + 3, y + 4], "11px -apple-system, sans-serif", colour);
}

function inView() {
  const seen = [];
  for (let i = 0; i < count; i++) if (isOut(i) && !isFaint(i) && inSight(placeOf(i))) seen.push(i);
  return seen;
}

// titles appear once few enough books are in sight to read them
function drawTitles() {
  const seen = inView();
  if (seen.length <= TITLES_UNDER && (view.zoom > 1.5 || look.found !== null)) seen.forEach(i => titleBeside(i, "rgba(233, 230, 220, 0.7)"));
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
  if (lift.by) stroke([placeOf(i), onScreen(at[2 * i], at[2 * i + 1], GROUND)], PALE, [2, 4]);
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
  drawStars();
  drawHubNames();
  drawTitles();
  drawFocus();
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

function told(star) {
  const about = document.createElement("div");
  const more = lift.by && lift.by !== "y" ? whenOf(star, lift.by) : "";
  about.append(line("strong", star.t), line("span", [star.a, star.y || ""].filter(Boolean).join(" · ")), line("span", star.g), line("span", [star.s, more].filter(Boolean).join(" · ")));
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
  card.replaceChildren(...(stars[i].c ? [coverOf(stars[i])] : []), told(stars[i]));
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

function held(event) {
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
    if (!dragged) look.kept = starNear(now.clientX, now.clientY);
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

const SAID = { y: String, m: seconds => new Date(seconds * 1000).toISOString().slice(0, 7), b: sizeSaid };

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
  document.querySelectorAll("#depth button").forEach(button => button.classList.toggle("on", button.dataset.depth === by));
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

sky.addEventListener("pointermove", pointed);
sky.addEventListener("pointerdown", held);
sky.addEventListener("pointerleave", () => { look.under = -1; if (look.kept < 0) showCard(-1); redraw(); });
sky.addEventListener("wheel", zoomed, { passive: false });
window.addEventListener("resize", sized);
document.getElementById("find").addEventListener("input", event => searched(event.target.value));
document.querySelectorAll("#colour button").forEach(button => button.addEventListener("click", () => coloured(button.dataset.colour)));
document.querySelectorAll("#depth button").forEach(button => button.addEventListener("click", () => lifted(button.dataset.depth)));
document.getElementById("play").addEventListener("click", played);
coloured(look.colour);
lifted(lift.by);
sized();
