"use strict";
const test = require("node:test");
const assert = require("node:assert");
const { faults, isChecked, sectionsChecked, published, revise, fromSet, extraFaults } = require("./build.js");

const BUTTONS = ["+ Control Pad", "A Button", "R Button"];
const good = () => ({
  id: "a-game-us", title: "A Game", region: "US",
  manual: { archive: "a-game-manual", pages: 20, cover: 0, spreads: true, lang: ["en"] },
  controls: [{ press: ["A Button"], does: "Jump" }],
  sources: [{ archive: "a-game-manual", page: 4 }],
  checks: [{ method: "page-picture", archive: "a-game-manual", page: 4, date: "2026-12-28" }],
});
const second = (url) => ({ method: "second-source", url, date: "2026-12-28" });

test("a good record has no faults", () => assert.deepEqual(faults(good(), "a-game-us", BUTTONS), []));

test("a scan alone is enough, without controls", () => {
  const r = good();
  delete r.controls; delete r.sources; delete r.checks;
  assert.deepEqual(faults(r, "a-game-us", BUTTONS), []);
  assert.equal(published(r).checked, false);
});

test("a button the console doesn't have is refused", () => {
  const r = good();
  r.controls[0].press = ["X Button"];
  assert.match(faults(r, "a-game-us", BUTTONS).join(), /no "X Button"/);
  r.controls[0].press = ["A Button up"];
  assert.match(faults(r, "a-game-us", BUTTONS).join(), /no "A Button up"/);
  r.controls[0].press = ["+ Control Pad up"];
  assert.deepEqual(faults(r, "a-game-us", BUTTONS), []);
});

test("controls need a source, and checked can't be written by hand", () => {
  const r = good();
  delete r.sources;
  r.checked = true;
  const f = faults(r, "a-game-us", BUTTONS).join();
  assert.match(f, /need sources/);
  assert.match(f, /unknown field "checked"/);
});

test("checked needs the page's picture and something else", () => {
  const r = good();
  assert.equal(isChecked(r), false);
  r.checks.push(Object.assign({}, r.checks[0], { page: 5 }));
  assert.equal(isChecked(r), false);
  r.checks.push(second("https://example.org/controls"));
  assert.equal(isChecked(r), true);
  r.checks = [second("https://example.org/controls"), { method: "ocr-text", archive: "a-game-manual", date: "2026-12-28" }];
  assert.equal(isChecked(r), false);
});

test("a PDF inside a zip needs its name and has no page count", () => {
  const r = { id: "a-game", title: "A Game", manual: { archive: "packs", pack: "gba/gba-compressed.zip", file: "A Game (en).pdf", cover: 0, lang: ["en"], unseen: true } };
  assert.deepEqual(faults(r, "a-game", BUTTONS), []);
  r.manual.pages = 4;
  assert.match(faults(r, "a-game", BUTTONS).join(), /manual.pack/);
});

test("a guide site known to be wrong can't confirm anything", () => {
  const r = good();
  r.checks.push(second("https://www.almarsguides.com/x"));
  assert.match(faults(r, "a-game-us", BUTTONS).join(), /not accepted/);
});

test("rev goes up only for a changed record, and a removed one is retired", () => {
  const a = published(good()), b = Object.assign(published(good()), { id: "b-us" });
  const one = revise("gba", [a, b], null, "2026-01-01");
  assert.deepEqual(revise("gba", [a, b], one, "2026-02-02"), one);
  const two = revise("gba", [Object.assign({}, a, { title: "New" })], one, "2026-02-02");
  assert.equal(two.version, 2);
  assert.deepEqual(two.records.map((r) => [r.rev, !!r.retired, r.updatedAt]), [[2, false, "2026-02-02"], [2, true, "2026-02-02"]]);
});

test("a set's line becomes a record with only a manual", () => {
  const [r] = fromSet({ archive: "a-set", region: "US", lang: ["en"], manuals: [{ title: "Pokémon: Tom's & Co.", file: "Pokemon (USA).pdf", pages: 12 }] });
  assert.equal(r.id, "pokemon-toms-and-co-us");
  assert.deepEqual(r.manual, { archive: "a-set", file: "Pokemon (USA).pdf", pages: 12, cover: 0, lang: ["en"] });
  assert.deepEqual(faults(r, r.id, BUTTONS), []);
});

test("a manual needs its number of pictures", () => {
  const r = good();
  delete r.manual.pages;
  assert.match(faults(r, "a-game-us", BUTTONS).join(), /manual.pages/);
});

test("a section needs a known kind, a page, and text or a list", () => {
  const r = good();
  r.sections = [{ heading: "Items", kind: "items", page: 4, list: [{ name: "Herb", text: "Heals a little" }, { name: "Key" }] }];
  assert.deepEqual(faults(r, "a-game-us", BUTTONS), []);
  r.sections = [{ heading: "Items", kind: "stuff" }];
  const f = faults(r, "a-game-us", BUTTONS).join();
  assert.match(f, /kind must be/);
  assert.match(f, /scan picture's number/);
  assert.match(f, /text, a list, or both/);
  r.sections = [{ heading: "Items", kind: "items", page: 4, list: [{ name: "x".repeat(33) }] }];
  assert.match(faults(r, "a-game-us", BUTTONS).join(), /32 characters/);
});

test("sections are checked only when every one of their pages was looked at", () => {
  const r = good();
  assert.equal(sectionsChecked(r), false);
  r.sections = [{ heading: "Story", kind: "story", page: 4, text: "It begins." }];
  assert.equal(published(r).sectionsChecked, true);
  r.sections.push({ heading: "Tips", kind: "tips", page: 9, text: "Save often." });
  assert.equal(published(r).sectionsChecked, false);
});

test("colours must be readable, and icons known", () => {
  const r = good();
  r.palette = { paper: "#e0e8f0", panel: "#ffffff", ink: "#101820", accent: "#135c9f", accent2: "#e0a010" };
  r.sections = [{ chapter: "Actions", heading: "Items", kind: "items", icon: "herb", tip: "Save first.", page: 4, list: [{ name: "Herb", icon: "herb" }] }];
  r.related = [{ title: "Another Game", year: 1999, source: "https://example.org/x" }];
  assert.deepEqual(faults(r, "a-game-us", BUTTONS), []);
  r.palette.ink = "#c0c8d0";
  r.sections[0].icon = "sandwich";
  delete r.related[0].source;
  const f = faults(r, "a-game-us", BUTTONS).join();
  assert.match(f, /too hard to read on paper/);
  assert.match(f, /no icon "sandwich"/);
  assert.match(f, /source link/);
});

test("an unseen scan may lack its page count, but can't have controls", () => {
  const [r] = fromSet({ system: "gba", unseen: true, manuals: [{ id: "a-game-de", title: "A Game", archive: "a-game", lang: ["de"], others: ["a-game-2"] }] });
  assert.deepEqual(faults(r, "a-game-de", BUTTONS), []);
  assert.equal(r.manual.unseen, true);
  r.controls = good().controls; r.region = "EU"; r.sources = good().sources;
  assert.match(faults(r, "a-game-de", BUTTONS).join(), /someone opened it/);
});

test("an extra has a known kind, a scan, and a game that is here", () => {
  const x = { id: "a-game-map-us", kind: "map", system: "gba", title: "A Game", game: "a-game-us", name: "A Game Map", region: "US", archive: "a-game-map", pages: 2, lang: ["en"] };
  const games = { gba: new Set(["a-game-us"]) };
  assert.deepEqual(extraFaults(x, games), []);
  const f = extraFaults(Object.assign({}, x, { kind: "hat", game: "b-game-us", archive: "no good" }), games).join();
  assert.match(f, /kind must be/);
  assert.match(f, /no game "b-game-us"/);
  assert.match(f, /archive.org item name/);
});

test("extras with one id on two consoles stay apart", () => {
  const x = (system) => ({ id: "a-game-map", system, title: "A Game" });
  const first = revise("extras", [x("dos"), x("c64")], null, "2026-01-01");
  const next = revise("extras", [x("dos")], first, "2026-01-02");
  assert.deepEqual(next.records.map((r) => [r.system, !!r.retired]), [["c64", true], ["dos", false]]);
});
