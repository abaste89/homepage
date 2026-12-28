(() => {
  "use strict";
  const STORAGE_KEY = "adam_publication_aggregator_v1";
  const $ = (id) => document.getElementById(id);
  const dom = {
    editionTab: $("editionTab"), feedTab: $("feedTab"), editionPanel: $("editionPanel"), feedPanel: $("feedPanel"),
    editionLabel: $("editionLabel"), undo: $("undoButton"), reset: $("resetButton"), status: $("status"), items: $("items"),
    section: $("sectionFilter"), source: $("sourceFilter"), kind: $("kindFilter"), access: $("accessFilter"), unread: $("unreadOnly")
  };
  let items = [];
  let edition = null;
  let mode = "edition";
  let storageAvailable = true;
  let state = { version: 1, read: {}, hidden: {}, replacements: {}, undo: null };

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : null;
      if (parsed && parsed.version === 1 && typeof parsed.read === "object") {
        state = { version: 1, read: parsed.read || {}, hidden: parsed.hidden || {}, replacements: parsed.replacements || {}, undo: parsed.undo || null };
      }
    } catch (_) { state = { version: 1, read: {}, hidden: {}, replacements: {}, undo: null }; }
    persistState();
  }
  function persistState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); storageAvailable = true; }
    catch (_) { storageAvailable = false; }
  }
  function setStatus(message, isError = false) {
    dom.status.textContent = message;
    dom.status.classList.toggle("error", isError);
  }
  function itemById(id) { return items.find((item) => item.id === id); }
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
    const li = document.createElement("li");
    li.className = "item" + (state.read[item.id] ? " is-read" : "");
    const h = document.createElement("h3");
    const link = document.createElement("a");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = item.title;
    h.appendChild(link);
    li.appendChild(h);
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
    const readButton = document.createElement("button"); readButton.type = "button"; readButton.dataset.action = "read"; readButton.dataset.id = item.id; readButton.setAttribute("aria-pressed", state.read[item.id] ? "true" : "false"); readButton.textContent = state.read[item.id] ? "mark unread" : "mark read"; actions.appendChild(readButton);
    if (options.replace) { const replaceButton = document.createElement("button"); replaceButton.type = "button"; replaceButton.dataset.action = "replace"; replaceButton.dataset.id = item.id; replaceButton.textContent = "hide & replace"; actions.appendChild(replaceButton); }
    li.appendChild(actions);
    return li;
  }
  function currentEditionIds() {
    if (!edition) return [];
    const key = edition.edition_id;
    const hidden = new Set(state.hidden[key] || []);
    const replaced = state.replacements[key] || [];
    return [...edition.selected_ids.filter((id) => !hidden.has(id)), ...replaced.filter((id) => !hidden.has(id))];
  }
  function renderEdition() {
    dom.items.replaceChildren();
    if (!edition) { dom.editionLabel.textContent = "No weekly edition available."; return; }
    dom.editionLabel.textContent = `week of ${edition.edition_id} · ${edition.status === "generated" ? "ready" : "no eligible dated items"}`;
    const ids = currentEditionIds();
    const rows = ids.map(itemById).filter(Boolean);
    if (!rows.length) { const empty = document.createElement("li"); empty.className = "empty"; empty.textContent = "No eligible dated items have been selected for this week yet."; dom.items.appendChild(empty); }
    else for (const item of rows) dom.items.appendChild(createItemRow(item, { replace: true }));
    dom.undo.disabled = !state.undo || state.undo.edition !== edition.edition_id;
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
    if (!rows.length) { const empty = document.createElement("li"); empty.className = "empty"; empty.textContent = "No titles match these filters."; dom.items.appendChild(empty); }
    else for (const item of rows) dom.items.appendChild(createItemRow(item));
    setStatus(`${rows.length} of ${items.length} publisher entries` + (storageAvailable ? " · saved in this browser only" : " · browser storage unavailable"));
  }
  function render() { if (mode === "edition") { renderEdition(); setStatus(storageAvailable ? "Read marks and replacements are local to this browser." : "Browser storage unavailable; changes may not persist.", !storageAvailable); } else renderFeed(); }
  function selectMode(next) {
    mode = next;
    const isEdition = next === "edition";
    dom.editionPanel.hidden = !isEdition;
    dom.feedPanel.hidden = isEdition;
    dom.editionTab.setAttribute("aria-pressed", String(isEdition));
    dom.feedTab.setAttribute("aria-pressed", String(!isEdition));
    render();
  }
  function markRead(id) { state.read[id] = !state.read[id]; persistState(); render(); }
  function replaceItem(id) {
    if (!edition) return;
    const key = edition.edition_id;
    const beforeHidden = [...(state.hidden[key] || [])];
    const beforeReplacements = [...(state.replacements[key] || [])];
    const selected = currentEditionIds();
    state.undo = { edition: key, hidden: beforeHidden, replacements: beforeReplacements };
    state.hidden[key] = [...new Set([...beforeHidden, id])];
    state.replacements[key] = beforeReplacements.filter((candidate) => candidate !== id);
    const used = new Set(currentEditionIds());
    const next = (edition.reserve_ids || []).find((candidate) => !used.has(candidate) && !(state.hidden[key] || []).includes(candidate) && itemById(candidate));
    if (next) state.replacements[key].push(next);
    persistState();
    render();
    setStatus(next ? "Item hidden for this edition; a reserve took its place." : "Item hidden. No unused reserve remains for this edition.");
  }
  function undoReplacement() {
    if (!state.undo) return;
    const key = state.undo.edition;
    state.hidden[key] = state.undo.hidden;
    state.replacements[key] = state.undo.replacements;
    state.undo = null;
    persistState(); render(); setStatus("Last replacement undone.");
  }
  dom.items.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    if (button.dataset.action === "read") markRead(button.dataset.id);
    if (button.dataset.action === "replace") replaceItem(button.dataset.id);
  });
  dom.editionTab.addEventListener("click", () => selectMode("edition"));
  dom.feedTab.addEventListener("click", () => selectMode("feed"));
  for (const select of [dom.section, dom.source, dom.kind, dom.access]) select.addEventListener("change", renderFeed);
  dom.unread.addEventListener("change", renderFeed);
  dom.undo.addEventListener("click", undoReplacement);
  dom.reset.addEventListener("click", () => {
    if (!window.confirm("Clear reading marks, hidden edition entries, replacements, and undo history from this browser?")) return;
    state = { version: 1, read: {}, hidden: {}, replacements: {}, undo: null }; persistState(); render(); setStatus("Browser reading state reset.");
  });

  async function init() {
    loadState();
    try {
      const responses = await Promise.all([fetch("aggregator/data/items.json", { cache: "no-cache" }), fetch("aggregator/data/latest-edition.json", { cache: "no-cache" })]);
      if (!responses[0].ok || !responses[1].ok) throw new Error("publisher data is not available yet");
      const data = await responses[0].json(); edition = await responses[1].json();
      items = Array.isArray(data.items) ? data.items : [];
      populateFilters();
      render();
    } catch (error) {
      dom.editionLabel.textContent = "Reading data is unavailable.";
      setStatus(`${error.message}. Try again after the static feed refresh.`, true);
    }
  }
  init();
})();
