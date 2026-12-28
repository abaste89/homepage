(() => {
  "use strict";
  const host = document.getElementById("publicationSections");
  const view = window.PublicationView;
  const sections = ["culture", "literature", "politics"];
  if (!host || !view) return;
  (async () => {
    try {
      const [data, edition] = await Promise.all([view.json("items"), view.json("latest-edition")]);
      const rows = Array.isArray(data?.items) ? data.items.filter(Boolean) : [];
      const items = new Map(rows.map((item) => [item.id, item]));
      const selected = Object.fromEntries(sections.map((section) => {
        const ids = edition?.selected_by_section?.[section];
        return [section, Array.isArray(ids) ? [...new Set(ids)].map((id) => items.get(id)) : []];
      }));
      view.columns(host, sections, selected, view.passiveRead(host, rows, edition), { weekly: true });
    } catch {
      // A missing snapshot must not hide the link to the complete feeds or
      // interfere with the homepage directory, editor and search tools.
      view.columns(host, sections, {}, { repaint() {} }, { weekly: true });
    }
  })();
})();
