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
const view = { x: 0, y: 0, zoom: 1 };
const look = { colour: "genre", found: null, kept: -1, under: -1, rank: null, shown: count };
const glows = new Map();
let waiting = false;

// a clump's name stands over its topmost book, clear of the lights
function hubOf(members) {
  const across = members.reduce((sum, i) => sum + at[2 * i], 0) / members.length;
  return { name: called(members, stars), x: across, y: Math.min(...members.map(i => at[2 * i + 1])), books: members.length };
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

function reach() {
  return Math.min(sky.clientWidth, sky.clientHeight) * 0.42 * view.zoom;
}

function onScreen(x, y) {
  return [sky.clientWidth / 2 + (x - view.x) * reach(), sky.clientHeight / 2 + (y - view.y) * reach()];
}

function placeOf(i) {
  return onScreen(at[2 * i], at[2 * i + 1]);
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
function sizeOf(i) {
  return (4 + 1.2 * Math.sqrt(drawnTo[i])) * FEWER * Math.min(2.6, 0.8 + 0.2 * view.zoom);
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
    const size = sizeOf(i);
    pen.globalAlpha = isFaint(i) ? 0.08 : 0.9;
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
    pen.moveTo(x, y);
    pen.lineTo(...placeOf(other));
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
    const [x, y] = onScreen(hub.x, hub.y), box = { x, y: y - HUB_NAME_ABOVE, wide: pen.measureText(hub.name).width };
    if (written.some(other => overlap(box, other))) continue;
    written.push(box);
    write(hub.name, [box.x, box.y], HUB_FONT, "rgba(233, 230, 220, 0.8)", "center");
  }
}

function titleBeside(i, colour) {
  const [x, y] = placeOf(i);
  write(stars[i].t, [x + sizeOf(i) * 0.6 + 3, y + 4], "11px -apple-system, sans-serif", colour);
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

function drawFocus() {
  const i = inFocus();
  if (i < 0 || !isOut(i)) return;
  drawLinks(i);
  if (view.zoom > KIN_TITLES_FROM) neighboursOf(i).forEach(other => titleBeside(other, "rgba(233, 230, 220, 0.85)"));
  titleBeside(i, "#fff");
}

function draw() {
  waiting = false;
  const ratio = window.devicePixelRatio || 1;
  pen.setTransform(ratio, 0, 0, ratio, 0, 0);
  pen.clearRect(0, 0, sky.clientWidth, sky.clientHeight);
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
  about.append(line("strong", star.t), line("span", [star.a, star.y || ""].filter(Boolean).join(" · ")), line("span", star.g), line("span", star.s));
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

function held(event) {
  const from = { x: event.clientX, y: event.clientY, vx: view.x, vy: view.y };
  let dragged = false;
  const moved = now => {
    const dx = now.clientX - from.x, dy = now.clientY - from.y;
    dragged = dragged || Math.hypot(dx, dy) > A_DRAG;
    if (!dragged) return;
    view.x = from.vx - dx / reach();
    view.y = from.vy - dy / reach();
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
  const before = reach(), dx = event.clientX - sky.clientWidth / 2, dy = event.clientY - sky.clientHeight / 2;
  view.zoom = Math.max(CLOSEST, Math.min(DEEPEST, view.zoom * Math.exp(-event.deltaY * 0.0015)));
  view.x += dx / before - dx / reach();
  view.y += dy / before - dy / reach();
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

function whenOf(star, key) {
  if (!star[key]) return "";
  return key === "y" ? String(star.y) : new Date(star.m * 1000).toISOString().slice(0, 7);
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
document.getElementById("play").addEventListener("click", played);
coloured(look.colour);
sized();
