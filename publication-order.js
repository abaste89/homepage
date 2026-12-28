/* Deterministic source round-robin inside Paris civil-time bands. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.PublicationOrder = api;
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";
  const paris = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit" });
  function band(item, section) {
    const timestamp = Date.parse(item.published_at || "");
    if (!Number.isFinite(timestamp)) return section === "literature" && /^\d{4}-(0[1-9]|1[0-2])$/.test(item.issue_period || "") ? item.issue_period : "";
    const parts = Object.fromEntries(paris.formatToParts(timestamp).map((p) => [p.type, p.value]));
    if (section === "literature") return `${parts.year}-${parts.month}`;
    const d = new Date(Date.UTC(+parts.year, +parts.month - 1, +parts.day));
    d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7);
    return d.toISOString().slice(0, 10);
  }
  function order(items, section) {
    const bands = new Map();
    for (const item of items) {
      const key = band(item, section);
      if (!bands.has(key)) bands.set(key, []);
      bands.get(key).push(item);
    }
    const out = [];
    for (const key of [...bands.keys()].sort().reverse()) {
      const rows = bands.get(key).slice().sort((a, b) => {
        const x = Date.parse(a.published_at || ""), y = Date.parse(b.published_at || "");
        return (Number.isFinite(y) ? y : 0) - (Number.isFinite(x) ? x : 0) || String(a.id).localeCompare(String(b.id));
      });
      const sources = new Map();
      for (const item of rows) {
        const source = item.source_id || item.source || item.id;
        if (!sources.has(source)) sources.set(source, []);
        sources.get(source).push(item);
      }
      let remaining = rows.length;
      while (remaining) for (const queue of sources.values()) if (queue.length) { out.push(queue.shift()); remaining--; }
    }
    return out;
  }
  return { band, order };
});
