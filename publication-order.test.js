"use strict";
const assert = require("node:assert/strict");
const { order, band } = require("./publication-order.js");
const item = (id, source, date) => ({ id, source_id: source, published_at: date });
const rows = [item("a1", "a", "2026-12-27T12:00:00Z"), item("a2", "a", "2026-12-26T12:00:00Z"),
  item("a3", "a", "2026-12-25T12:00:00Z"), item("b1", "b", "2026-12-24T12:00:00Z"),
  item("c1", "c", "2026-12-22T12:00:00Z"), item("old", "d", "2026-12-20T12:00:00Z"),
  item("undated", "z", null)];
assert.deepEqual(order(rows, "politics").map(x => x.id), ["a1", "b1", "c1", "a2", "a3", "old", "undated"]);
assert.deepEqual(order([...rows].reverse(), "politics").map(x => x.id), ["a1", "b1", "c1", "a2", "a3", "old", "undated"]);
assert.equal(band(item("boundary", "x", "2026-12-27T23:30:00Z"), "politics"), "2026-12-28");
assert.equal(band(item("boundary", "x", "2026-12-31T23:30:00Z"), "literature"), "2027-01");
assert.equal(order(rows, "literature").length, rows.length);
const issue = item("issue-poem", "poetry", null);
issue.issue_period = "2026-12";
assert.equal(band(issue, "literature"), "2026-12");
assert.ok(order([...rows, issue], "literature").findIndex(x => x.id === issue.id) < rows.length - 1);
assert.equal(band({ ...issue, issue_period: "2020-20" }, "literature"), "");
const dataset = require("./aggregator/data/items.json").items;
for (const section of ["politics", "culture", "literature"]) {
  const input = dataset.filter(x => x.section === section);
  const result = order(input, section);
  assert.equal(result.length, input.length);
  assert.deepEqual(new Set(result.map(x => x.id)), new Set(input.map(x => x.id)));
  for (let i = 1; i < result.length; i++) assert.ok(band(result[i - 1], section) >= band(result[i], section));
}
console.log("publication-order: banding, round robin, Paris boundaries and full dataset passed");
