/* Shared, versioned browser-local reading state for the homepage and desk. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.PublicationState = api;
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";
  const STORAGE_KEY = "adam_publication_aggregator_v1";
  const VERSION = 2;
  const SECTIONS = ["politics", "culture", "literature"];
  const plain = (value) => Boolean(value) && typeof value === "object" && !Array.isArray(value);
  const strings = (value) => Array.isArray(value) ? [...new Set(value.filter((v) => typeof v === "string" && v.length <= 500))] : [];
  const empty = () => ({ version: VERSION, read: {}, hidden: {}, replacements: {}, undo: null });
  const clone = (value) => JSON.parse(JSON.stringify(value));

  function create() {
    let state = empty();
    let byId = new Map();
    let edition = null;
    let listeners = new Set();
    let storageAvailable = true;

    function currentEditionId() { return edition && typeof edition.edition_id === "string" ? edition.edition_id : null; }
    function item(id) { return byId.get(id) || null; }
    function cleanHidden(raw) {
      const result = {};
      if (!plain(raw)) return result;
      for (const key of Object.keys(raw)) if (key.length <= 100) result[key] = strings(raw[key]);
      return result;
    }
    function cleanReplacementMaps(raw) {
      const result = {};
      if (!plain(raw)) return result;
      for (const editionKey of Object.keys(raw)) {
        if (editionKey.length > 100 || !plain(raw[editionKey])) continue;
        const sectionMap = {};
        for (const section of SECTIONS) {
          const pairs = raw[editionKey][section];
          if (!plain(pairs)) continue;
          const cleaned = {};
          for (const slotId of Object.keys(pairs)) {
            const replacementId = pairs[slotId];
            if (typeof replacementId !== "string" || slotId === replacementId || slotId.length > 500 || replacementId.length > 500) continue;
            const baseItem = item(slotId);
            const replacement = item(replacementId);
            if (baseItem && baseItem.section && baseItem.section !== section) continue;
            if (replacement && replacement.section && replacement.section !== section) continue;
            cleaned[slotId] = replacementId;
          }
          if (Object.keys(cleaned).length) sectionMap[section] = cleaned;
        }
        if (Object.keys(sectionMap).length) result[editionKey] = sectionMap;
      }
      return result;
    }
    function cleanUndo(raw) {
      if (!plain(raw) || typeof raw.edition !== "string" || raw.edition.length > 100) return null;
      return { edition: raw.edition, hidden: strings(raw.hidden), replacements: cleanReplacementMaps({ [raw.edition]: raw.replacements || {} })[raw.edition] || {} };
    }
    function sanitizeV2(raw) {
      const next = empty();
      if (!plain(raw) || raw.version !== VERSION) return next;
      if (plain(raw.read)) {
        for (const id of Object.keys(raw.read).slice(0, 50000)) {
          if (id.length <= 500 && raw.read[id] === true) next.read[id] = true;
        }
      }
      next.hidden = cleanHidden(raw.hidden);
      next.replacements = cleanReplacementMaps(raw.replacements);
      next.undo = cleanUndo(raw.undo);
      return next;
    }
    function migrateV1(raw) {
      const next = empty();
      if (plain(raw.read)) {
        for (const id of Object.keys(raw.read).slice(0, 50000)) if (id.length <= 500 && raw.read[id] === true) next.read[id] = true;
      }
      next.hidden = cleanHidden(raw.hidden);
      if (!plain(raw.replacements)) return next;
      for (const editionKey of Object.keys(raw.replacements)) {
        const hiddenIds = next.hidden[editionKey] || [];
        const oldReserveIds = strings(raw.replacements[editionKey]);
        const hiddenBySection = Object.fromEntries(SECTIONS.map((section) => [section, []]));
        const reserveBySection = Object.fromEntries(SECTIONS.map((section) => [section, []]));
        for (const id of hiddenIds) {
          const row = item(id);
          if (row && SECTIONS.includes(row.section)) hiddenBySection[row.section].push(id);
        }
        for (const id of oldReserveIds) {
          const row = item(id);
          if (row && SECTIONS.includes(row.section)) reserveBySection[row.section].push(id);
        }
        for (const section of SECTIONS) {
          const pairs = {};
          const count = Math.min(hiddenBySection[section].length, reserveBySection[section].length);
          for (let index = 0; index < count; index += 1) pairs[hiddenBySection[section][index]] = reserveBySection[section][index];
          if (Object.keys(pairs).length) {
            next.replacements[editionKey] ||= {};
            next.replacements[editionKey][section] = pairs;
          }
        }
      }
      // The v1 undo snapshot used a flat reserve list and cannot be safely
      // reconstructed across sections. Keep read/hidden/replacement state only.
      return next;
    }
    function fromRaw(raw) {
      if (!plain(raw)) return empty();
      if (raw.version === VERSION) return sanitizeV2(raw);
      if (raw.version === 1) return migrateV1(raw);
      return empty();
    }
    function emit() {
      const snapshot = clone(state);
      for (const listener of listeners) listener(snapshot, storageAvailable);
    }
    function persist() {
      try {
        globalThis.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
        storageAvailable = true;
      } catch (_) { storageAvailable = false; }
      emit();
    }
    function readStorage(rawOverride) {
      try {
        const raw = rawOverride === undefined ? globalThis.localStorage.getItem(STORAGE_KEY) : rawOverride;
        state = raw ? fromRaw(JSON.parse(raw)) : empty();
        storageAvailable = true;
      } catch (_) {
        state = empty();
        try {
          globalThis.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
          storageAvailable = true;
        } catch (_) { storageAvailable = false; }
      }
      emit();
    }
    function setData(nextItems, nextEdition) {
      byId = new Map((Array.isArray(nextItems) ? nextItems : []).filter((row) => row && typeof row.id === "string").map((row) => [row.id, row]));
      edition = nextEdition && typeof nextEdition === "object" ? nextEdition : null;
      readStorage();
    }
    function sectionBases(section) {
      if (!edition) return [];
      if (plain(edition.selected_by_section) && Array.isArray(edition.selected_by_section[section])) return strings(edition.selected_by_section[section]);
      return strings(edition.selected_ids).filter((id) => item(id)?.section === section);
    }
    function hiddenFor(key) { return new Set(state.hidden[key] || []); }
    function replacementMap(key, section) {
      const map = state.replacements[key];
      return map && plain(map[section]) ? map[section] : {};
    }
    function slots(section) {
      const key = currentEditionId();
      if (!key || !SECTIONS.includes(section)) return [];
      const hidden = hiddenFor(key);
      const replacements = replacementMap(key, section);
      return sectionBases(section).map((slotId) => {
        const replacementId = replacements[slotId];
        const replacement = replacementId && item(replacementId);
        const base = item(slotId);
        let visible = replacement && replacement.section === section && !hidden.has(replacement.id) ? replacement : null;
        if (!visible && base && base.section === section && !hidden.has(base.id)) visible = base;
        return { slotId, item: visible };
      });
    }
    function reserveIds(section) {
      if (!edition) return [];
      if (plain(edition.reserves_by_section) && Array.isArray(edition.reserves_by_section[section])) return strings(edition.reserves_by_section[section]);
      return strings(edition.reserve_ids).filter((id) => item(id)?.section === section);
    }
    function toggleRead(id) {
      if (typeof id !== "string" || !id) return;
      if (state.read[id]) delete state.read[id]; else state.read[id] = true;
      persist();
    }
    function markRead(id) {
      if (typeof id !== "string" || !id || state.read[id]) return;
      state.read[id] = true;
      persist();
    }
    function replaceItem(itemId) {
      const key = currentEditionId();
      if (!key || typeof itemId !== "string") return { replaced: false, message: "No current edition." };
      let section = null;
      let target = null;
      let slotId = null;
      for (const candidateSection of SECTIONS) {
        const found = slots(candidateSection).find((row) => row.item && row.item.id === itemId);
        if (found) { section = candidateSection; target = found.item; slotId = found.slotId; break; }
      }
      if (!target || !section) return { replaced: false, message: "That item is not a visible edition slot." };
      const beforeHidden = [...(state.hidden[key] || [])];
      const beforeReplacements = clone(state.replacements[key] || {});
      state.undo = { edition: key, hidden: beforeHidden, replacements: beforeReplacements };
      const hidden = new Set(beforeHidden);
      hidden.add(target.id);
      state.hidden[key] = [...hidden];
      const otherSources = new Set(slots(section).filter((row) => row.item && row.item.id !== target.id).map((row) => row.item.source_id).filter(Boolean));
      const nextId = reserveIds(section).find((id) => {
        const row = item(id);
        return row && row.section === section && !hidden.has(id) && id !== target.id && row.source_id && !otherSources.has(row.source_id);
      });
      state.replacements[key] ||= {};
      state.replacements[key][section] ||= {};
      if (nextId) state.replacements[key][section][slotId] = nextId;
      else delete state.replacements[key][section][slotId];
      persist();
      return { replaced: true, next: nextId || null, message: nextId ? "Hidden for this edition; a same-section reserve took its slot." : "Hidden for this edition; no unused same-section reserve remains." };
    }
    function canUndo() { return Boolean(state.undo && state.undo.edition === currentEditionId()); }
    function undo() {
      if (!canUndo()) return false;
      const key = state.undo.edition;
      state.hidden[key] = [...state.undo.hidden];
      if (Object.keys(state.undo.replacements).length) state.replacements[key] = clone(state.undo.replacements);
      else delete state.replacements[key];
      state.undo = null;
      persist();
      return true;
    }
    function reset() { state = empty(); persist(); }
    function subscribe(listener) {
      if (typeof listener !== "function") return () => {};
      listeners.add(listener);
      return () => listeners.delete(listener);
    }

    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("storage", (event) => {
        if (event.key === STORAGE_KEY) readStorage(event.newValue);
      });
    }
    return { key: STORAGE_KEY, setData, getState: () => clone(state), isStorageAvailable: () => storageAvailable,
      slots, reserveIds, toggleRead, markRead, replaceItem, canUndo, undo, reset, subscribe };
  }

  return { key: STORAGE_KEY, version: VERSION, create };
});
