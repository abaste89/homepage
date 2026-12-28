(() => {
  "use strict";
  const host = document.getElementById("publicationSections");
  const status = document.getElementById("publicationHomeStatus");
  const undoButton = document.getElementById("publicationUndo");
  const resetButton = document.getElementById("publicationReset");
  if (!host || !status || !window.PublicationState) return;

  const store = window.PublicationState.create();
  const sections = ["politics", "culture", "literature"];
  let edition = null;
  let items = [];
  let state = store.getState();
  let storageAvailable = true;
  let suppressRender = false;
  const byId = new Map();
  const $ = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  function dateLabel(value) {
    if (!value) return "date not supplied";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? "date not supplied" : new Intl.DateTimeFormat(undefined, { year: "numeric", month: "short", day: "numeric", timeZone: "Europe/Paris" }).format(parsed);
  }
  function updateStatus(message) {
    status.textContent = message;
  }
  function createItem(item) {
    const article = $("li", "publication-item" + (state.read[item.id] ? " is-read" : ""));
    const link = $("a", "", item.title);
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.addEventListener("click", () => {
      suppressRender = true;
      store.markRead(item.id);
      state = store.getState();
      suppressRender = false;
      article.classList.add("is-read");
      const button = article.querySelector('button[data-action="read"]');
      if (button) { button.textContent = "mark unread"; button.setAttribute("aria-pressed", "true"); }
    });
    article.appendChild(link);
    const parts = [item.source || "Unknown publication", item.author, item.published_at ? dateLabel(item.published_at) : "date not supplied"].filter(Boolean);
    article.appendChild($("div", "publication-meta", parts.join(" · ")));
    const actions = $("div", "publication-actions");
    const readButton = $("button", "", state.read[item.id] ? "mark unread" : "mark read");
    readButton.type = "button"; readButton.dataset.action = "read"; readButton.dataset.id = item.id;
    readButton.setAttribute("aria-pressed", String(Boolean(state.read[item.id]))); actions.appendChild(readButton);
    const replaceButton = $("button", "", "hide & replace");
    replaceButton.type = "button"; replaceButton.dataset.action = "replace"; replaceButton.dataset.id = item.id; actions.appendChild(replaceButton);
    article.appendChild(actions);
    return article;
  }
  function render() {
    host.replaceChildren();
    if (!edition) {
      updateStatus("Publisher titles are unavailable; try again after a static-feed refresh.");
      undoButton.disabled = true;
      return;
    }
    for (const sectionName of sections) {
      const panel = $("section", "publication-section");
      const title = $("h3", "", sectionName);
      panel.appendChild(title);
      const list = $("ul", "");
      const slots = store.slots(sectionName);
      const selected = edition.selected_by_section && Array.isArray(edition.selected_by_section[sectionName])
        ? edition.selected_by_section[sectionName] : (edition.selected_ids || []).filter((id) => byId.get(id)?.section === sectionName);
      const visible = slots.map((slot) => slot.item).filter(Boolean);
      if (!visible.length) {
        const li = $("li", "publication-empty", selected.length ? "No visible slots remain; undo or reset to restore." : "No eligible dated, classified items this week.");
        list.appendChild(li);
      } else {
        for (const item of visible) list.appendChild(createItem(item));
      }
      panel.appendChild(list);
      host.appendChild(panel);
    }
    undoButton.disabled = !store.canUndo();
    updateStatus(`Week of ${edition.edition_id}. Read marks and replacements sync with the reading desk in this browser${storageAvailable ? "." : "; browser storage is unavailable."}`);
  }
  host.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    if (button.dataset.action === "read") store.toggleRead(button.dataset.id);
    if (button.dataset.action === "replace") {
      const result = store.replaceItem(button.dataset.id);
      updateStatus(result.message);
    }
  });
  undoButton.addEventListener("click", () => {
    updateStatus(store.undo() ? "Last replacement undone." : "There is no replacement to undo.");
  });
  resetButton.addEventListener("click", () => {
    if (!window.confirm("Clear reading marks, hidden edition entries, replacements, and undo history from this browser?")) return;
    store.reset();
    updateStatus("Browser reading state reset.");
  });
  store.subscribe((next, available) => {
    state = next;
    storageAvailable = available;
    if (!suppressRender) render();
  });

  async function init() {
    try {
      const responses = await Promise.all([fetch("aggregator/data/items.json", { cache: "no-cache" }), fetch("aggregator/data/latest-edition.json", { cache: "no-cache" })]);
      if (!responses[0].ok || !responses[1].ok) throw new Error("publisher data is not available yet");
      const data = await responses[0].json();
      edition = await responses[1].json();
      items = Array.isArray(data.items) ? data.items : [];
      byId.clear();
      for (const item of items) if (item && typeof item.id === "string") byId.set(item.id, item);
      store.setData(items, edition);
      state = store.getState();
      storageAvailable = store.isStorageAvailable();
      render();
    } catch (_) {
      edition = null;
      render();
    }
  }
  init();
})();
