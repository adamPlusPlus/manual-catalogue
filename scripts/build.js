#!/usr/bin/env node
/**
 * Checks games/<system>/<id>.json (one file per game edition, edited by hand) and sets/*.json (lists of
 * scans that have no controls yet), and writes the files apps read:
 *
 *   v1/index.json      { format, version, updatedAt, files: { gba: { path, version, sha256, bytes, count } } }
 *   v1/extras.json     { format, kind: "extras", ... , records }: maps, cards, posters..., from extras/all.json
 *   v1/<system>.json   { format, kind: "manuals", system, version, updatedAt, records }
 *
 * "checked" and "sectionsChecked" are never written by hand. "checked" is true only when a record's controls were read from a picture of the manual's
 * page AND confirmed a second way (see README). A record that disappears stays in v1 with retired: true.
 *
 *   node scripts/build.js [--date YYYY-MM-DD]   check and write
 *   node scripts/build.js --check               check only; exit 1 on an error or when v1 is behind
 */
"use strict";
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const FORMAT = 1;
const REGIONS = ["US", "EU", "JP", "AU", "KR", "World"];
const METHODS = ["page-picture", "page-picture-other-language", "ocr-text", "second-source", "played"];
// guide sites found printing controls that contradict the real manual: never a confirmation (see README)
const UNRELIABLE = ["almarsguides.com"];
const KINDS = ["story", "start", "screen", "modes", "moves", "characters", "items", "enemies", "places", "saving", "tips", "other"];
const ICONS = ["heart", "magic", "weapon", "ammo", "shield", "key", "map", "save", "potion", "herb", "door", "box", "trap", "star", "skull", "person", "gem", "book", "coin", "fire", "water", "air", "earth", "light", "dark"];
// what an extra is, so that an app can show each kind its own way
const EXTRAS = ["map", "poster", "reference-card", "code-wheel", "overlay", "quick-start", "addendum", "hint-book", "story", "insert", "registration-card", "advert", "other"];
const DIRECTIONS = ["up", "down", "left", "right", "up/down", "left/right", "diagonally down"];
const FIELDS = {
  record: ["id", "title", "alt", "region", "serial", "about", "manual", "controls", "sections", "palette", "related", "sources", "checks", "note"],
  extra: ["id", "kind", "system", "title", "game", "name", "region", "archive", "pack", "file", "pages", "lang"],
  manual: ["archive", "pack", "file", "pages", "cover", "unseen", "others", "coverSide", "spreads", "lang", "region"],
  control: ["press", "how", "does", "short", "mode"],
  section: ["chapter", "heading", "kind", "icon", "text", "list", "tip", "page"],
  entry: ["name", "text", "icon", "at"],
  palette: ["paper", "panel", "ink", "accent", "accent2"],
  related: ["title", "year", "text", "id", "source"],
  source: ["archive", "page", "printed"],
  check: ["method", "archive", "page", "url", "date", "note"],
};

const isText = (v, max) => typeof v === "string" && v.trim() === v && v.length > 0 && v.length <= max;
const isIndex = (v) => Number.isInteger(v) && v >= 0;
const isItem = (v) => typeof v === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]{1,99}$/.test(v);

/** contrast between two "#rrggbb" colours, from 1 to 21 (WCAG) */
function contrast(a, b) {
  const lum = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)))
    .reduce((n, v, i) => n + v * [0.2126, 0.7152, 0.0722][i], 0);
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** a pressed control: a button the console has, the pad optionally with a direction ("+ Control Pad down") */
function knownButton(token, buttons) {
  if (buttons.includes(token)) return true;
  return DIRECTIONS.some((d) => token.endsWith(" " + d) && /pad|stick|directional/i.test(token) && buttons.includes(token.slice(0, -d.length - 1)));
}

/** every fault in one record, as plain sentences */
function faults(rec, fileId, buttons) {
  const out = [];
  const bad = (m) => out.push(m);
  if (!rec || typeof rec !== "object" || Array.isArray(rec)) return ["is not an object"];
  const extra = (o, kind, at) => Object.keys(o || {}).forEach((k) => { if (!FIELDS[kind].includes(k)) bad(`${at}: unknown field "${k}"`); });
  extra(rec, "record", "record");
  if (rec.about !== undefined && rec.about !== "console") bad("about can only be \"console\"");
  if (rec.id !== fileId || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(rec.id || "")) bad(`id must be lower-case words with hyphens and match the file name (${fileId})`);
  if (!isText(rec.title, 120)) bad("title is missing");
  if (rec.alt && !(Array.isArray(rec.alt) && rec.alt.every((a) => isText(a, 120)))) bad("alt must be a list of titles");
  if (rec.region !== undefined ? !REGIONS.includes(rec.region) : (rec.controls || []).length) bad("region must be one of " + REGIONS.join(", "));
  if (!rec.manual && !(rec.controls || []).length) bad("needs a manual, controls, or both");

  if (rec.manual) {
    const m = rec.manual;
    extra(m, "manual", "manual");
    if (!isItem(m.archive)) bad("manual.archive must be an archive.org item name");
    if (!isIndex(m.cover)) bad("manual.cover must be a scan picture's number, from 0");
    if (m.coverSide !== undefined && !["left", "right"].includes(m.coverSide)) bad("manual.coverSide must be left or right");
    if (m.unseen !== undefined && m.unseen !== true) bad("manual.unseen can only be true");
    if (m.pages === undefined ? !m.unseen : !isIndex(m.pages) || m.pages <= m.cover) bad("manual.pages must be the number of scan pictures");
    if (m.unseen && (rec.controls || rec.sections)) bad("manual.unseen: controls and sections mean that someone opened it");
    if (m.others !== undefined && !(Array.isArray(m.others) && m.others.length && m.others.every(isItem))) bad("manual.others must list archive.org items");
    if (m.file !== undefined && !(isText(m.file, 250) && /\.pdf$/i.test(m.file) && !(m.pack ? /\\/ : /[/\\]/).test(m.file))) bad("manual.file must be the PDF's name in the item");
    if (m.pack !== undefined && !(isText(m.pack, 200) && /^[^/\\]+(\/[^/\\]+)*\.(zip|7z)$/.test(m.pack) && m.file && m.pages === undefined)) bad("manual.pack must be a zip or 7z file in the item, with manual.file in it and no page count");
    if (m.spreads !== undefined && typeof m.spreads !== "boolean") bad("manual.spreads must be true (two pages in a picture) or false");
    if (!Array.isArray(m.lang) || !m.lang.length || !m.lang.every((l) => /^[a-z]{2}$/.test(l))) bad("manual.lang must list language codes");
    if (m.region && !REGIONS.includes(m.region)) bad("manual.region is not a known region");
  }

  const controls = rec.controls || [];
  const seen = new Set();
  controls.forEach((c, i) => {
    const at = `controls[${i}]`;
    extra(c, "control", at);
    if (!Array.isArray(c.press) || !c.press.length) bad(`${at}: press must list the buttons`);
    else c.press.forEach((t) => { if (!knownButton(t, buttons)) bad(`${at}: this console has no "${t}"`); });
    if (!isText(c.does, 90)) bad(`${at}: does must be short text (90 characters at most)`);
    ["how", "mode"].forEach((k) => { if (c[k] !== undefined && !isText(c[k], 50)) bad(`${at}: ${k} must be short text`); });
    if (c.short !== undefined && !isText(c.short, 24)) bad(`${at}: short must be 24 characters at most`);
    const key = JSON.stringify([c.press, c.how, c.does, c.mode]);
    if (seen.has(key)) bad(`${at}: is listed twice`);
    seen.add(key);
  });
  (rec.sections || []).forEach((s, i) => {
    const at = `sections[${i}]`;
    extra(s, "section", at);
    if (!isText(s.heading, 28)) bad(`${at}: needs a heading of 28 characters at most`);
    if (!KINDS.includes(s.kind)) bad(`${at}: kind must be one of ${KINDS.join(", ")}`);
    if (!isIndex(s.page)) bad(`${at}: needs the scan picture's number it was read from`);
    if (s.text !== undefined && !isText(s.text, 600)) bad(`${at}: text must be 600 characters at most`);
    if (s.chapter !== undefined && !isText(s.chapter, 28)) bad(`${at}: chapter must be 28 characters at most`);
    if (s.tip !== undefined && !isText(s.tip, 140)) bad(`${at}: tip must be 140 characters at most`);
    if (s.icon !== undefined && !ICONS.includes(s.icon)) bad(`${at}: no icon "${s.icon}"`);
    if (s.list !== undefined && !(Array.isArray(s.list) && s.list.length)) bad(`${at}: list must have entries`);
    if (s.text === undefined && s.list === undefined) bad(`${at}: needs text, a list, or both`);
    (Array.isArray(s.list) ? s.list : []).forEach((e, j) => {
      extra(e, "entry", `${at}.list[${j}]`);
      if (!isText(e.name, 32)) bad(`${at}.list[${j}]: needs a name of 32 characters at most`);
      if (e.text !== undefined && !isText(e.text, 160)) bad(`${at}.list[${j}]: text must be 160 characters at most`);
      if (e.icon !== undefined && !ICONS.includes(e.icon)) bad(`${at}.list[${j}]: no icon "${e.icon}"`);
      if (e.at !== undefined && !(s.kind === "screen" && Array.isArray(e.at) && e.at.length === 2 && e.at.every((n) => typeof n === "number" && n >= 0 && n <= 1))) bad(`${at}.list[${j}]: at must be [x, y] from 0 to 1, in a screen section`);
    });
  });
  if (rec.palette) {
    const c = rec.palette;
    extra(c, "palette", "palette");
    const wrong = FIELDS.palette.filter((k) => !/^#[0-9a-f]{6}$/.test(c[k] || ""));
    if (wrong.length) bad(`palette: ${wrong.join(", ")} must be written like #1a2b3c`);
    else ["paper", "panel"].forEach((k) => { if (contrast(c.ink, c[k]) < 4.5) bad(`palette: ink is too hard to read on ${k}`); });
  }
  (rec.related || []).forEach((g, i) => {
    const at = `related[${i}]`;
    extra(g, "related", at);
    if (!isText(g.title, 120) || !Number.isInteger(g.year) || g.year < 1970) bad(`${at}: needs a title and a year`);
    if (g.text !== undefined && !isText(g.text, 90)) bad(`${at}: text must be 90 characters at most`);
    if (!/^https:\/\/\S+$/.test(g.source || "")) bad(`${at}: needs a source link`);
  });
  const chapters = (rec.sections || []).map((s) => s.chapter).filter((c, i, l) => c !== l[i - 1]);
  chapters.forEach((c, i) => { if (c && chapters.indexOf(c) < i) bad(`sections: chapter "${c}" is split; keep its sections together`); });
  if ((rec.sections || []).length > 40) bad("40 sections at most");
  if ((controls.length || (rec.sections || []).length) && !(rec.sources || []).length) bad("controls and sections need sources");
  (rec.sources || []).forEach((s, i) => {
    extra(s, "source", `sources[${i}]`);
    if (!isItem(s.archive) || !isIndex(s.page)) bad(`sources[${i}]: needs an archive item and a scan picture's number`);
  });
  (rec.checks || []).forEach((c, i) => {
    const at = `checks[${i}]`;
    extra(c, "check", at);
    if (!METHODS.includes(c.method)) bad(`${at}: method must be one of ${METHODS.join(", ")}`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(c.date || "")) bad(`${at}: needs a date`);
    if (/^page-picture/.test(c.method || "") && (!isItem(c.archive) || !isIndex(c.page))) bad(`${at}: needs the archive item and the scan picture's number`);
    if (c.method === "ocr-text" && !isItem(c.archive)) bad(`${at}: needs the archive item`);
    if (c.method === "second-source") {
      let host = "";
      try { const u = new URL(c.url); if (u.protocol === "https:") host = u.hostname.replace(/^www\./, ""); } catch (e) { /* reported below */ }
      if (!host) bad(`${at}: needs an https address`);
      if (UNRELIABLE.some((h) => host === h || host.endsWith("." + h))) bad(`${at}: ${host} is not accepted, its controls contradict real manuals`);
    }
  });
  return out;
}

/** every fault in one extra: a map, a card, a poster... */
function extraFaults(x, games) {
  const out = [];
  Object.keys(x).forEach((k) => { if (!FIELDS.extra.includes(k)) out.push(`unknown field "${k}"`); });
  if (!EXTRAS.includes(x.kind)) out.push("kind must be one of " + EXTRAS.join(", "));
  if (!isText(x.title, 120) || !isText(x.name, 150)) out.push("needs a title, and the source's name for it");
  if (!x.system || (x.game !== undefined && !(games[x.system] && games[x.system].has(x.game)))) out.push(`no game "${x.game}" on "${x.system}"`);
  // the scan follows the same rules as a manual's
  const manual = { cover: 0, unseen: true };
  ["archive", "pack", "file", "pages", "lang"].forEach((k) => { if (x[k] !== undefined) manual[k] = x[k]; });
  const rec = { id: x.id, title: "x", manual };
  if (x.region !== undefined) rec.region = x.region;
  return out.concat(faults(rec, x.id, []));
}

/** a title as the last part of a record's id */
function slug(title) {
  return title.normalize("NFKD").replace(/[\u0300-\u036f']/g, "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

/** a set's lines as records with only a manual; region, lang and archive can stand once for the whole set */
function fromSet(set) {
  return (set.manuals || []).map((m) => {
    const region = m.region || set.region;
    const rec = { id: m.id || slug(m.title) + (region ? "-" + region.toLowerCase() : ""), title: m.title };
    if (m.alt) rec.alt = m.alt;
    if (region) rec.region = region;
    if (m.serial) rec.serial = m.serial;
    if (m.about) rec.about = m.about;
    rec.manual = { archive: m.archive || set.archive };
    if (m.pack) rec.manual.pack = m.pack;
    if (m.file) rec.manual.file = m.file;
    if (m.pages) rec.manual.pages = m.pages;
    Object.assign(rec.manual, { cover: m.cover || 0, lang: m.lang || set.lang });
    if (set.unseen) rec.manual.unseen = true;
    if (m.others) rec.manual.others = m.others;
    return rec;
  });
}

/** every section names a scan picture that someone looked at, so its text was compared with the page */
function sectionsChecked(rec) {
  const seen = new Set((rec.checks || []).filter((c) => c.method === "page-picture").map((c) => c.archive + "/" + c.page));
  const from = (rec.sources || []).map((s) => s.archive);
  return !!(rec.sections || []).length && rec.sections.every((s) => from.some((a) => seen.has(a + "/" + s.page)));
}

/** read from the page's picture, and confirmed by something else */
function isChecked(rec) {
  const checks = rec.checks || [];
  return !!(rec.controls || []).length && checks.some((c) => c.method === "page-picture") && checks.some((c) => c.method !== "page-picture");
}

/** what apps read: the pressed buttons also as one line, and checked worked out */
function published(rec) {
  const out = Object.assign({}, rec);
  if (rec.controls) {
    out.controls = rec.controls.map((c) => Object.assign({ button: c.press.join(" + ").replace("+ + Control Pad", "+ Control Pad") }, c));
  }
  out.checked = isChecked(rec);
  if (rec.sections) out.sectionsChecked = sectionsChecked(rec);
  return out;
}

function canon(rec) {
  const r = Object.assign({}, rec);
  delete r.rev;
  delete r.updatedAt;
  return JSON.stringify(r);
}

const keyOf = (r) => (r.system ? r.system + "/" : "") + r.id;

/** carry rev and dates over from the last build, and retire what is gone */
function revise(system, records, prev, today) {
  const old = new Map(((prev && prev.records) || []).map((r) => [keyOf(r), r]));
  let changed = !prev;
  const out = records.map((r) => {
    const o = old.get(keyOf(r));
    if (o && canon(o) === canon(r)) return Object.assign({}, r, { rev: o.rev, updatedAt: o.updatedAt });
    changed = true;
    return Object.assign({}, r, { rev: o ? o.rev + 1 : 1, updatedAt: today });
  });
  const ids = new Set(records.map(keyOf));
  for (const o of old.values()) {
    if (ids.has(keyOf(o))) continue;
    if (o.retired) { out.push(o); continue; }
    changed = true;
    out.push(Object.assign({}, o, { retired: true, rev: o.rev + 1, updatedAt: today }));
  }
  out.sort((a, b) => (keyOf(a) < keyOf(b) ? -1 : 1));
  return { format: FORMAT, kind: "manuals", system, version: prev ? prev.version + (changed ? 1 : 0) : 1, updatedAt: changed ? today : prev.updatedAt, records: out };
}

const text = (o) => JSON.stringify(o, null, 1) + "\n";
/** a console's file: one record on each line, so it stays small and a change shows as one line */
const textOfDoc = (d) => {
  const head = JSON.stringify(Object.assign({}, d, { records: [] })).slice(0, -2);
  return head + "\n" + d.records.map((r) => JSON.stringify(r)).join(",\n") + "\n]}\n";
};
const read = (f) => (fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null);

function build(root, today) {
  const dir = root;
  const v1 = path.join(dir, "v1");
  const buttons = read(path.join(dir, "buttons.json"));
  const errors = [];
  const files = {};
  const prevIndex = read(path.join(v1, "index.json"));
  const index = { format: FORMAT, version: 0, updatedAt: "", files: {} };
  const gamesDir = path.join(dir, "games");
  const now = fs.readdirSync(gamesDir).filter((d) => fs.statSync(path.join(gamesDir, d)).isDirectory());
  const setsDir = path.join(dir, "sets");
  const sets = (fs.existsSync(setsDir) ? fs.readdirSync(setsDir) : []).filter((n) => n.endsWith(".json"))
    // sets of scans that someone looked at come first, so they win over the big unseen lists
    .sort((a, b) => a.startsWith("all-") - b.startsWith("all-") || (a < b ? -1 : 1)).map((n) => Object.assign({ name: n }, read(path.join(setsDir, n))));
  const all = new Set(now.concat(sets.map((s) => s.system)).concat(Object.keys((prevIndex && prevIndex.files) || {})));
  for (const system of [...all].sort()) {
    if (!buttons[system] && now.includes(system)) { errors.push(`games/${system}: add the console's buttons to buttons.json first`); continue; }
    const records = [];
    const sysDir = path.join(gamesDir, system);
    for (const f of (fs.existsSync(sysDir) ? fs.readdirSync(sysDir) : []).filter((n) => n.endsWith(".json")).sort()) {
      let rec;
      try { rec = read(path.join(sysDir, f)); } catch (e) { errors.push(`games/${system}/${f}: ${e.message}`); continue; }
      const found = faults(rec, f.slice(0, -5), buttons[system]);
      found.forEach((m) => errors.push(`games/${system}/${f}: ${m}`));
      if (!found.length) records.push(published(rec));
    }
    // a game's own file wins over a set's line with the same id
    const ids = new Set(records.map((r) => r.id));
    for (const set of sets.filter((s) => s.system === system)) {
      const mine = new Set();
      for (const rec of fromSet(set)) {
        const found = faults(rec, rec.id, buttons[system] || []);
        if (mine.has(rec.id)) found.push("two lines give this id");
        mine.add(rec.id);
        found.forEach((m) => errors.push(`sets/${set.name}: ${rec.title}: ${m}`));
        if (!found.length && !ids.has(rec.id)) { ids.add(rec.id); records.push(published(rec)); }
      }
    }
    const doc = revise(system, records, read(path.join(v1, system + ".json")), today);
    const body = textOfDoc(doc);
    files[system + ".json"] = body;
    index.files[system] = {
      path: system + ".json", version: doc.version, sha256: crypto.createHash("sha256").update(body).digest("hex"),
      bytes: Buffer.byteLength(body), count: doc.records.filter((r) => !r.retired).length,
    };
  }
  const list = read(path.join(dir, "extras", "all.json"));
  if (list) {
    const games = {};
    for (const [name, body] of Object.entries(files)) games[name.slice(0, -5)] = new Set(JSON.parse(body).records.filter((r) => !r.retired).map((r) => r.id));
    const seen = new Set();
    list.extras.forEach((x) => {
      const found = extraFaults(x, games);
      if (seen.has(keyOf(x))) found.push("two lines give this id");
      seen.add(keyOf(x));
      found.forEach((m) => errors.push(`extras/all.json: ${x.system}/${x.id}: ${m}`));
    });
    const { system, ...doc } = revise("extras", list.extras, read(path.join(v1, "extras.json")), today);
    doc.kind = "extras";
    const body = textOfDoc(doc);
    files["extras.json"] = body;
    // beside "files", not in it: apps read every entry there as a console
    index.extras = {
      path: "extras.json", version: doc.version, sha256: crypto.createHash("sha256").update(body).digest("hex"),
      bytes: Buffer.byteLength(body), count: doc.records.filter((r) => !r.retired).length,
    };
  }
  const same = prevIndex && JSON.stringify(prevIndex.extras) === JSON.stringify(index.extras) && JSON.stringify(prevIndex.files) === JSON.stringify(index.files);
  index.version = prevIndex ? prevIndex.version + (same ? 0 : 1) : 1;
  index.updatedAt = same ? prevIndex.updatedAt : today;
  files["index.json"] = text(index);
  return { files, errors };
}

function main(argv) {
  const root = path.join(__dirname, "..");
  const di = argv.indexOf("--date");
  const { files, errors } = build(root, di >= 0 ? argv[di + 1] : new Date().toISOString().slice(0, 10));
  if (errors.length) { console.error(errors.join("\n")); return 1; }
  const v1 = path.join(root, "v1");
  const behind = Object.keys(files).filter((f) => !fs.existsSync(path.join(v1, f)) || fs.readFileSync(path.join(v1, f), "utf8") !== files[f]);
  if (argv.includes("--check")) {
    if (behind.length) { console.error("v1 is behind: run node scripts/build.js"); return 1; }
    console.log("manuals are valid and up to date");
    return 0;
  }
  fs.mkdirSync(v1, { recursive: true });
  // index.json last, so it never names a file that isn't there yet
  behind.sort((a, b) => (a === "index.json") - (b === "index.json")).forEach((f) => fs.writeFileSync(path.join(v1, f), files[f]));
  console.log(behind.length ? "wrote " + behind.join(", ") : "nothing changed");
  return 0;
}

if (require.main === module) process.exit(main(process.argv.slice(2)));
module.exports = { faults, isChecked, sectionsChecked, published, revise, knownButton, fromSet, extraFaults };
