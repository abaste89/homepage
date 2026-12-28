(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const dom = {
    editionTab: $("editionTab"), feedTab: $("feedTab"), editionPanel: $("editionPanel"), feedPanel: $("feedPanel"),
    editionLabel: $("editionLabel"), undo: $("undoButton"), reset: $("resetButton"), status: $("status"), items: $("items"),
    section: $("sectionFilter"), source: $("sourceFilter"), kind: $("kindFilter"), access: $("accessFilter"), unread: $("unreadOnly")
  };
  const stateStore = window.PublicationState.create();
  let items = [];
  let edition = null;
  let mode = "edition";
  let storageAvailable = true;
  let suppressStateRender = false;
  let state = stateStore.getState();
  const sections = ["politics", "culture", "literature"];
  const itemById = (id) => items.find((item) => item.id === id);

  function setStatus(message, isError = false) {
    dom.status.textContent = message;
    dom.status.classList.toggle("error", isError);
  }
  function makeOption(select, value, label) {
    const option = document.createElement("option"); option.value = value; option.textContent = label; select.appendChild(option);
  }
  function populateFilters() {
    const sources = [...new Set(items.map((item) => item.source).filter(Boolean))].sort((a, b) => a.localeCompare(b));
    const kinds = [...new Set(items.map((item) => item.kind).filter(Boolean))].sort((a, b) => a.localeCompare(b));
    for (const source of sources) makeOption(dom.source, source, source);
    for (const kind of kinds) makeOption(dom.kind, kind, kind);
  }
  function dateLabel(value) {
    if (!value) return "date not supplied";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return "date not supplied";
    return new Intl.DateTimeFormat(undefined, { year: "numeric", month: "short", day: "numeric", timeZone: "Europe/Paris" }).format(parsed);
  }
  function createItemRow(item, options = {}) {
    const read = Boolean(state.read[item.id]);
    const li = document.createElement("li");
    li.className = "item" + (read ? " is-read" : "");
    const h = document.createElement("h3");
    const link = document.createElement("a");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = item.title;
    link.addEventListener("click", () => {
      suppressStateRender = true;
      stateStore.markRead(item.id);
      state = stateStore.getState();
      suppressStateRender = false;
      li.classList.add("is-read");
      const button = li.querySelector('button[data-action="read"]');
      if (button) { button.setAttribute("aria-pressed", "true"); button.textContent = "mark unread"; }
    });
    h.appendChild(link); li.appendChild(h);
    const metadata = document.createElement("div"); metadata.className = "item-meta";
    const source = document.createElement("span"); source.textContent = item.source || "Unknown publication"; metadata.appendChild(source);
    if (item.author) { const author = document.createElement("span"); author.textContent = item.author; metadata.appendChild(author); }
    const section = document.createElement("span"); section.textContent = item.section || "unclassified"; metadata.appendChild(section);
    if (item.kind) { const kind = document.createElement("span"); kind.textContent = item.kind; metadata.appendChild(kind); }
    const date = document.createElement("time"); date.textContent = dateLabel(item.published_at); if (item.published_at) date.dateTime = item.published_at; metadata.appendChild(date);
    if (item.access === "restricted") { const access = document.createElement("span"); access.className = "lock"; access.textContent = "🔒 confirmed restricted"; metadata.appendChild(access); }
    else if (item.access === "free") { const access = document.createElement("span"); access.textContent = "confirmed free"; metadata.appendChild(access); }
    else { const access = document.createElement("span"); access.textContent = "access unknown"; metadata.appendChild(access); }
    li.appendChild(metadata);
    const actions = document.createElement("div"); actions.className = "item-actions";
    const readButton = document.createElement("button"); readButton.type = "button"; readButton.dataset.action = "read"; readButton.dataset.id = item.id;
    readButton.setAttribute("aria-pressed", String(read)); readButton.textContent = read ? "mark unread" : "mark read"; actions.appendChild(readButton);
    if (options.replace) {
      const replaceButton = document.createElement("button"); replaceButton.type = "button"; replaceButton.dataset.action = "replace";
      replaceButton.dataset.id = item.id; replaceButton.textContent = "hide & replace"; actions.appendChild(replaceButton);
    }
    li.appendChild(actions);
    return li;
  }
  function addMessage(text) {
    const li = document.createElement("li"); li.className = "empty"; li.textContent = text; dom.items.appendChild(li);
  }
  function renderEdition() {
    dom.items.replaceChildren();
    if (!edition) { dom.editionLabel.textContent = "No weekly edition available."; return; }
    dom.editionLabel.textContent = `week of ${edition.edition_id} · ${edition.status === "generated" ? "ready" : "no eligible dated items"}`;
    let visibleCount = 0;
    for (const sectionName of sections) {
      const slots = stateStore.slots(sectionName);
      const selected = edition.selected_by_section && Array.isArray(edition.selected_by_section[sectionName])
        ? edition.selected_by_section[sectionName] : (edition.selected_ids || []).filter((id) => itemById(id)?.section === sectionName);
      const heading = document.createElement("li"); heading.className = "section-heading"; heading.textContent = sectionName; dom.items.appendChild(heading);
      const rows = slots.map((slot) => slot.item).filter(Boolean);
      if (!rows.length) {
        addMessage(selected.length ? "No visible slots remain; try undo or reset." : "No eligible dated, classified items were selected.");
        continue;
      }
      visibleCount += rows.length;
      for (const item of rows) dom.items.appendChild(createItemRow(item, { replace: true }));
    }
    if (!visibleCount && !sections.some((name) => (edition.selected_by_section?.[name] || []).length)) {
      // Keep the three section labels visible; each already explains the gap.
    }
    dom.undo.disabled = !stateStore.canUndo();
  }
  function matchesFilters(item) {
    const sectionValue = dom.section.value;
    if (sectionValue === "unclassified" ? Boolean(item.section) : sectionValue !== "all" && item.section !== sectionValue) return false;
    if (dom.source.value !== "all" && item.source !== dom.source.value) return false;
    if (dom.kind.value !== "all" && item.kind !== dom.kind.value) return false;
    if (dom.access.value !== "all" && (item.access || "unknown") !== dom.access.value) return false;
    return !(dom.unread.checked && state.read[item.id]);
  }
  function renderFeed() {
    dom.items.replaceChildren();
    const rows = items.filter(matchesFilters).sort((a, b) => (b.published_at || "").localeCompare(a.published_at || "") || a.title.localeCompare(b.title));
    if (!rows.length) addMessage("No titles match these filters.");
    else for (const item of rows) dom.items.appendChild(createItemRow(item));
    setStatus(`${rows.length} of ${items.length} publisher entries` + (storageAvailable ? " · saved in this browser only" : " · browser storage unavailable"));
  }
  function render() {
    if (mode === "edition") {
      renderEdition();
      setStatus(storageAvailable ? "Read marks and replacements are shared by this homepage and reading desk in this browser." : "Browser storage unavailable; changes may not persist.", !storageAvailable);
    } else renderFeed();
  }
  function selectMode(next) {
    mode = next;
    const isEdition = next === "edition";
    dom.editionPanel.hidden = !isEdition;
    dom.feedPanel.hidden = isEdition;
    dom.editionTab.setAttribute("aria-pressed", String(isEdition));
    dom.feedTab.setAttribute("aria-pressed", String(!isEdition));
    render();
  }
  dom.items.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    if (button.dataset.action === "read") stateStore.toggleRead(button.dataset.id);
    if (button.dataset.action === "replace") {
      const result = stateStore.replaceItem(button.dataset.id);
      setStatus(result.message, !result.replaced);
    }
  });
  dom.editionTab.addEventListener("click", () => selectMode("edition"));
  dom.feedTab.addEventListener("click", () => selectMode("feed"));
  for (const select of [dom.section, dom.source, dom.kind, dom.access]) select.addEventListener("change", renderFeed);
  dom.unread.addEventListener("change", renderFeed);
  dom.undo.addEventListener("click", () => {
    setStatus(stateStore.undo() ? "Last replacement undone." : "There is no replacement to undo.");
  });
  dom.reset.addEventListener("click", () => {
    if (!window.confirm("Clear reading marks, hidden edition entries, replacements, and undo history from this browser?")) return;
    stateStore.reset(); setStatus("Browser reading state reset.");
  });
  stateStore.subscribe((next, available) => {
    state = next; storageAvailable = available;
    if (!suppressStateRender && edition) render();
  });

  async function init() {
    try {
      const responses = await Promise.all([fetch("aggregator/data/items.json", { cache: "no-cache" }), fetch("aggregator/data/latest-edition.json", { cache: "no-cache" })]);
      if (!responses[0].ok || !responses[1].ok) throw new Error("publisher data is not available yet");
      const data = await responses[0].json();
      edition = await responses[1].json();
      items = Array.isArray(data.items) ? data.items : [];
      stateStore.setData(items, edition);
      state = stateStore.getState();
      storageAvailable = stateStore.isStorageAvailable();
      populateFilters();
      render();
    } catch (error) {
      dom.editionLabel.textContent = "Reading data is unavailable.";
      setStatus(`${error.message}. Try again after the static feed refresh.`, true);
    }
  }
  init();
})();
