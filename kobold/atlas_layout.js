"use strict";

const WORDS = 4;
const HEX_PER_WORD = 8;
const REACH = 4;
const SPAN = 20;
const SHARPNESS = 4;
const ROOM = 0.9;
const GRAVITY = 0.01;
const KIN = 0.05;
const SMALLEST_CLUMP = 3;
const ONE_WRITER = 0.6;
const ONE_GENRE = 0.4;
const AGREED = 0.7;
const FARTHEST = 1.15;
const GOLDEN_TURN = 2.399963;
const GROUND = -1.25;
const CLOSEST_TO_THE_EYE = 0.5;
const FLATTEST = 0.2;

function wordsOf(hex) {
  const words = new Uint32Array(WORDS);
  for (let w = 0; w < WORDS; w++) words[w] = parseInt(hex.slice(w * HEX_PER_WORD, (w + 1) * HEX_PER_WORD), 16) >>> 0;
  return words;
}

function signed(hexes) {
  const all = new Uint32Array(hexes.length * WORDS);
  hexes.forEach((hex, i) => all.set(wordsOf(hex), i * WORDS));
  return all;
}

function ones(x) {
  x -= (x >>> 1) & 0x55555555;
  x = (x & 0x33333333) + ((x >>> 2) & 0x33333333);
  return Math.imul((x + (x >>> 4)) & 0x0f0f0f0f, 0x01010101) >>> 24;
}

function apart(sigs, i, j) {
  let bits = 0;
  for (let w = 0; w < WORDS; w++) bits += ones(sigs[i * WORDS + w] ^ sigs[j * WORDS + w]);
  return bits;
}

// for each book the k others whose signatures differ from its own in the fewest bits, the nearer first
function nearest(sigs, count, k) {
  const found = new Int32Array(count * k).fill(-1);
  const far = new Uint16Array(k);
  for (let i = 0; i < count; i++) {
    far.fill(WORDS * 32 + 1);
    for (let j = 0; j < count; j++) {
      if (j === i) continue;
      const bits = apart(sigs, i, j);
      if (bits >= far[k - 1]) continue;
      let at = k - 1;
      for (; at > 0 && far[at - 1] > bits; at--) {
        far[at] = far[at - 1];
        found[i * k + at] = found[i * k + at - 1];
      }
      far[at] = bits;
      found[i * k + at] = j;
    }
  }
  return found;
}

// how alike two signatures say their books are: the cosine their differing bits stand for, raised so that kin outweighs chance
function alike(bits) {
  return Math.max(0, Math.cos((Math.PI * bits) / (WORDS * 32))) ** SHARPNESS;
}

// how alike the two books of each link are
function closeness(sigs, links, count, k) {
  return Float64Array.from(links, (j, link) => (j < 0 ? 0 : alike(apart(sigs, (link / k) | 0, j))));
}

function mulberry(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function within(x) {
  return Math.max(-REACH, Math.min(REACH, x));
}

// kin stops short of each other, so that a clump is a cluster of lights and not one point
function drawnTogether(at, i, j, step) {
  const dx = at[2 * i] - at[2 * j], dy = at[2 * i + 1] - at[2 * j + 1];
  const d2 = dx * dx + dy * dy;
  if (d2 < ROOM * ROOM) return pushedAway(at, i, j, step);
  const pull = -2 / (1 + d2);
  const mx = within(pull * dx) * step, my = within(pull * dy) * step;
  at[2 * i] += mx; at[2 * i + 1] += my;
  at[2 * j] -= mx; at[2 * j + 1] -= my;
}

function pushedAway(at, i, j, step) {
  const dx = at[2 * i] - at[2 * j], dy = at[2 * i + 1] - at[2 * j + 1];
  const d2 = dx * dx + dy * dy;
  const push = 2 / ((0.001 + d2) * (1 + d2));
  at[2 * i] += within(push * dx) * step;
  at[2 * i + 1] += within(push * dy) * step;
}

function fitted(at) {
  const count = at.length / 2;
  if (!count) return at;
  let cx = 0, cy = 0, most = 0;
  for (let i = 0; i < count; i++) { cx += at[2 * i] / count; cy += at[2 * i + 1] / count; }
  for (let i = 0; i < count; i++) most = Math.max(most, Math.abs(at[2 * i] - cx), Math.abs(at[2 * i + 1] - cy));
  for (let i = 0; i < count; i++) {
    at[2 * i] = most ? (at[2 * i] - cx) / most : 0;
    at[2 * i + 1] = most ? (at[2 * i + 1] - cy) / most : 0;
  }
  return at;
}

function scattered(count, random) {
  const at = new Float64Array(count * 2);
  for (let i = 0; i < count; i++) {
    const far = (Math.sqrt(random()) * SPAN) / 2, turn = random() * 2 * Math.PI;
    at[2 * i] = far * Math.cos(turn);
    at[2 * i + 1] = far * Math.sin(turn);
  }
  return at;
}

function fromStrangers(at, i, count, strangers, random, step) {
  for (let s = 0; s < strangers; s++) {
    const other = (random() * count) | 0;
    if (other !== i) pushedAway(at, i, other, step);
  }
}

function towardsTheMiddle(at, i, step) {
  at[2 * i] -= at[2 * i] * GRAVITY * step;
  at[2 * i + 1] -= at[2 * i + 1] * GRAVITY * step;
}

// each book is drawn to its nearest, the more often the more alike they are, and pushed from a few taken at random,
// in steps that shrink to nothing: kin gathers, and one seed gives one map. A slight pull to the middle keeps a clump
// that is tied to nothing from drifting off, and a push for every book keeps the ones without kin from falling in
function laidOut(count, links, pulls, k, options = {}) {
  const epochs = options.epochs || 500, strangers = options.strangers || 4, random = mulberry(options.seed || 1);
  const strongest = pulls.reduce((most, pull) => Math.max(most, pull), 0) || 1;
  const at = scattered(count, random);
  for (let epoch = 0; epoch < epochs; epoch++) {
    const step = 1 - epoch / epochs;
    for (let i = 0; i < count; i++) {
      for (let n = 0; n < k; n++) {
        const j = links[i * k + n];
        if (j < 0 || random() * strongest >= pulls[i * k + n]) continue;
        drawnTogether(at, i, j, step);
        fromStrangers(at, i, count, strangers, random, step);
      }
      towardsTheMiddle(at, i, step);
      fromStrangers(at, i, count, 1, random, step);
    }
  }
  return fitted(at);
}

function linksBack(links, k, i, j) {
  for (let n = 0; n < k; n++) if (links[j * k + n] === i) return true;
  return false;
}

function rootOf(above, i) {
  while (above[i] !== i) i = above[i] = above[above[i]];
  return i;
}

// books are kin when each counts the other among its nearest and they are alike enough; kin of kin make one clump
function clumps(links, pulls, count, k) {
  const above = Int32Array.from({ length: count }, (_, i) => i), found = new Map();
  for (let i = 0; i < count; i++) {
    for (let n = 0; n < k; n++) {
      const j = links[i * k + n];
      if (j >= 0 && pulls[i * k + n] >= KIN && linksBack(links, k, i, j)) above[rootOf(above, i)] = rootOf(above, j);
    }
  }
  for (let i = 0; i < count; i++) found.set(rootOf(above, i), [...(found.get(rootOf(above, i)) || []), i]);
  return [...found.values()].filter(members => members.length >= SMALLEST_CLUMP);
}

function commonest(values) {
  const counted = new Map();
  for (const value of values) if (value) counted.set(value, (counted.get(value) || 0) + 1);
  return [...counted.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))[0] || ["", 0];
}

// a clump of one writer is called after the writer, a mixed one after the genre most of it shares
function called(members, stars) {
  const [writer, books] = commonest(members.map(i => stars[i].w));
  if (books >= ONE_WRITER * members.length) return writer;
  const [genre, shelved] = commonest(members.map(i => stars[i].g));
  return shelved >= ONE_GENRE * members.length ? genre : "";
}

function known(values) {
  return Array.from(values).filter(value => value > 0).sort((a, b) => a - b);
}

// where a value stands among the known ones, from -1 for the least to 1 for the most; equal values share the middle of their run
function heightIn(sorted, value) {
  if (sorted.length < 2) return 0;
  const first = sorted.indexOf(value), last = sorted.lastIndexOf(value);
  return -1 + (first + last) / (sorted.length - 1);
}

// by rank and not by value: one book far off would press all the others into one layer
function heights(values) {
  const sorted = known(values);
  return Float64Array.from(values, value => (value > 0 ? heightIn(sorted, value) : GROUND));
}

// the values found at even steps up the range, each at the height its books stand at
function marks(values, howMany) {
  const sorted = known(values), found = new Map();
  for (let step = 0; step < howMany && sorted.length; step++) {
    const value = sorted[Math.round((step / Math.max(1, howMany - 1)) * (sorted.length - 1))];
    found.set(value, heightIn(sorted, value));
  }
  return [...found].map(([value, at]) => ({ at, value }));
}

// the map turned round its middle, then tilted back from lying flat under the eye: across and down the screen, and towards the eye
function turned(x, y, z, turn, tilt) {
  const across = x * Math.cos(turn) - y * Math.sin(turn), along = x * Math.sin(turn) + y * Math.cos(turn);
  return [across, along * Math.cos(tilt) - z * Math.sin(tilt), along * Math.sin(tilt) + z * Math.cos(tilt)];
}

// the move on the map that a move across the screen stands for; a map seen nearly edge-on is not flung away by a small drag
function unturned(across, down, turn, tilt) {
  const along = down / Math.max(FLATTEST, Math.cos(tilt));
  return [across * Math.cos(turn) + along * Math.sin(turn), along * Math.cos(turn) - across * Math.sin(turn)];
}

function nearness(towards, eye) {
  return eye / Math.max(CLOSEST_TO_THE_EYE, eye - towards);
}

function kinOf(links, pulls, k, i) {
  const kin = [];
  for (let n = 0; n < k; n++) if (links[i * k + n] >= 0 && pulls[i * k + n] >= KIN) kin.push(links[i * k + n]);
  return kin;
}

// the genre a book's kin agree on, where it is not the book's own: a misfiled book, or one that has no genre yet
function oddOnes(links, pulls, count, k, genres) {
  return Array.from({ length: count }, (_, i) => {
    const kin = kinOf(links, pulls, k, i), [genre, sharing] = commonest(kin.map(j => genres[j]));
    return kin.length >= SMALLEST_CLUMP && sharing >= AGREED * kin.length && genre !== genres[i] ? genre : "";
  });
}

// pairs of books that are likely one work twice: signatures that differ in a few bits, or one name among each other's nearest
function twins(sigs, links, count, k, within, names) {
  const pairs = [];
  for (let i = 0; i < count; i++) {
    for (let n = 0; n < k; n++) {
      const j = links[i * k + n];
      if (j < 0 || (i > j && linksBack(links, k, i, j))) continue;
      if (apart(sigs, i, j) <= within || (names[i] && names[i] === names[j])) pairs.push([Math.min(i, j), Math.max(i, j)]);
    }
  }
  return pairs;
}

function untouched(groups, touched) {
  return groups.filter(members => !members.some(i => touched[i]));
}

// round a chosen book: every other as far out as it is unlike it, in the direction it lies on the map;
// half the bits differ between books with nothing in common, and that is the rim
function around(sigs, at, count, centre) {
  const placed = new Float64Array(count * 2);
  for (let i = 0; i < count; i++) {
    if (i === centre) continue;
    const dx = at[2 * i] - at[2 * centre], dy = at[2 * i + 1] - at[2 * centre + 1];
    const turn = dx || dy ? Math.atan2(dy, dx) : i * GOLDEN_TURN;
    const out = Math.min(FARTHEST, apart(sigs, centre, i) / (WORDS * 16));
    placed[2 * i] = out * Math.cos(turn);
    placed[2 * i + 1] = out * Math.sin(turn);
  }
  return placed;
}

if (typeof module !== "undefined") module.exports = { signed, apart, nearest, closeness, laidOut, clumps, called, heights, marks, turned, unturned, nearness, kinOf, oddOnes, twins, untouched, around };
