(() => {
  "use strict";
  const host = document.getElementById("readingFeeds");
  const view = window.PublicationView;
  const sections = ["culture", "literature", "politics"];
  if (!host || !view) return;
  (async () => {
    try {
      const data = await view.json("items");
      const rows = Array.isArray(data?.items) ? data.items.filter(Boolean) : [];
      const groups = Object.fromEntries(sections.map((section) => [section,
        rows.filter((item) => item.section === section).sort(view.newest)]));
      view.columns(host, sections, groups, view.passiveRead(host, rows));
    } catch {
      view.columns(host, sections, {}, { repaint() {} });
    }
  })();
})();
