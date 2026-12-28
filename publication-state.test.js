"use strict";
const assert = require("node:assert/strict");
const PublicationState = require("./publication-state.js");

function fakeStorage(initial = {}) {
  const values = new Map(Object.entries(initial));
  return {
    getItem(key) { return values.has(key) ? values.get(key) : null; },
    setItem(key, value) { values.set(key, String(value)); },
    removeItem(key) { values.delete(key); },
  };
}
function item(id, section, sourceId) {
  return { id, section, source_id: sourceId, title: id, url: `https://example.test/${id}` };
}
function edition() {
  return {
    edition_id: "2026-12-28",
    selected_by_section: { politics: ["p0"], culture: ["c0", "c1"], literature: ["l0"] },
    reserves_by_section: { politics: ["p1"], culture: ["c2", "c3", "p1"], literature: ["l1"] },
  };
}
const items = [
  item("p0", "politics", "pub-p0"), item("p1", "politics", "pub-p1"),
  item("c0", "culture", "pub-c1"), item("c1", "culture", "pub-c2"),
  item("c2", "culture", "pub-c2"), item("c3", "culture", "pub-c1"),
  item("l0", "literature", "pub-l0"), item("l1", "literature", "pub-l1"),
];

// v1 read state survives migration; old flat replacement IDs are paired only
// with hidden items in the same section. The unsafe old undo is discarded.
{
  const key = PublicationState.key;
  globalThis.localStorage = fakeStorage({ [key]: JSON.stringify({
    version: 1, read: { c0: true }, hidden: { "2026-12-28": ["c0", "p0"] },
    replacements: { "2026-12-28": ["c3", "p1"] }, undo: { edition: "2026-12-28" },
  }) });
  const store = PublicationState.create();
  store.setData(items, edition());
  assert.equal(store.getState().version, 2);
  assert.equal(store.getState().read.c0, true);
  assert.deepEqual(store.slots("culture").map((row) => row.item?.id), ["c3", "c1"]);
  assert.deepEqual(store.slots("politics").map((row) => row.item?.id), ["p1"]);
  assert.equal(store.canUndo(), false);
  const secondTab = PublicationState.create();
  secondTab.setData(items, edition());
  assert.equal(secondTab.getState().read.c0, true);
  assert.deepEqual(secondTab.slots("culture").map((row) => row.item?.id), ["c3", "c1"]);
}

// Per-section reserve choice cannot cross sections or duplicate another
// visible publication; replacing and undoing preserves one item per source.
{
  globalThis.localStorage = fakeStorage();
  const store = PublicationState.create();
  store.setData(items, edition());
  const result = store.replaceItem("c0");
  assert.equal(result.replaced, true);
  assert.equal(result.next, "c3"); // c2 duplicates c1's source; p1 is a politics reserve.
  assert.deepEqual(store.slots("culture").map((row) => row.item?.id), ["c3", "c1"]);
  assert.deepEqual(store.slots("politics").map((row) => row.item?.id), ["p0"]);
  assert.equal(store.canUndo(), true);
  assert.equal(store.undo(), true);
  assert.deepEqual(store.slots("culture").map((row) => row.item?.id), ["c0", "c1"]);
  assert.equal(store.canUndo(), false);
}

// Corrupt JSON resets state without claiming browser storage is unavailable.
{
  globalThis.localStorage = fakeStorage({ [PublicationState.key]: "{" });
  const store = PublicationState.create();
  store.setData(items, edition());
  assert.deepEqual(store.getState(), { version: 2, read: {}, hidden: {}, replacements: {}, undo: null });
  assert.equal(store.isStorageAvailable(), true);
  assert.doesNotThrow(() => JSON.parse(globalThis.localStorage.getItem(PublicationState.key)));
}

console.log("publication-state: 3 scenarios passed");
