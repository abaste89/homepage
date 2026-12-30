/* Shared metadata-only rendering for both publication views. */
(() => {
  "use strict";
  const dates = new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Paris",
  });
  const node = (tag, name, text) => {
    const el = document.createElement(tag);
    if (name) el.className = name;
    if (text) el.textContent = text;
    return el;
  };
  const epoch = (value) => {
    const timestamp = Date.parse(value || "");
    return Number.isFinite(timestamp) ? timestamp : -Infinity;
  };
  async function json(name) {
    const response = await fetch(`aggregator/data/${name}.json`, { cache: "no-cache" });
    if (!response.ok) throw new Error(`Publication data: HTTP ${response.status}`);
    return response.json();
  }
  function displayable(item) {
    if (!item || typeof item.title !== "string" || !item.title.trim() || typeof item.source !== "string") return false;
    try { return ["https:", "http:"].includes(new URL(item.url).protocol); }
    catch { return false; }
  }
  function article(item, passive, showGenre) {
    const row = node("li", "reading-item");
    row.dataset.id = item.id;
    row.dataset.source = item.source_id;
    if (Number.isFinite(epoch(item.published_at))) row.dataset.published = item.published_at;
    const title = node("a", "", item.title);
    title.href = item.url;
    title.target = "_blank";
    title.rel = "noopener noreferrer";
    title.addEventListener("click", () => passive.store?.markRead(item.id));
    row.append(title);
    if (item.access === "restricted") {
      const lock = node("span", "reading-lock", "🔒");
      lock.title = "Confirmed restricted access";
      lock.setAttribute("role", "img");
      lock.setAttribute("aria-label", lock.title);
      row.append(lock);
    }
    const meta = node("span", "reading-meta", item.source);
    if (showGenre && item.kind) meta.append(` · ${item.kind.replace(/[-_]/g, " ")}`);
    if (row.dataset.published) {
      const date = node("time", "", dates.format(epoch(item.published_at)));
      date.dateTime = item.published_at;
      meta.append(" · ", date);
    } else if (/^\d{4}-(0[1-9]|1[0-2])$/.test(item.issue_period || "")) {
      const [year, month] = item.issue_period.split("-").map(Number);
      meta.append(` · ${new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(Date.UTC(year, month - 1, 1)))} issue`);
    }
    row.append(meta);
    return row;
  }
  function columns(host, sections, bySection, passive, { weekly = false } = {}) {
    const fragment = document.createDocumentFragment();
    const announcement = node("span", "reading-category-announcement");
    announcement.setAttribute("role", "status");
    announcement.setAttribute("aria-live", "polite");
    fragment.append(announcement);
    for (const name of sections) {
      const col = node("section", "reading-column");
      const heading = node(weekly ? "h3" : "h2");
      const switcher = node("button", "reading-category-heading");
      switcher.type = "button";
      const label = node("span", "", name[0].toUpperCase() + name.slice(1));
      label.id = `reading-${name}`;
      switcher.append(label);
      heading.append(switcher);
      col.id = `reading-panel-${name}`;
      col.dataset.section = name;
      col.setAttribute("aria-labelledby", label.id);
      col.append(heading);
      const list = node("ul", "reading-items");
      for (const item of bySection[name] || []) {
        if (item?.section === name && displayable(item)) list.append(article(item, passive, !weekly && Boolean(item.kind)));
      }
      col.append(list);
      if (!weekly && !list.childElementCount) col.append(node("p", "reading-empty", "No items available."));
      fragment.append(col);
    }
    host.replaceChildren(fragment);
    const mobile = window.matchMedia("(max-width: 760px)");
    const panels = [...host.querySelectorAll(".reading-column")];
    const switches = panels.map((panel) => panel.querySelector(".reading-category-heading"));
    let active = 0;
    function update() {
      const compact = mobile.matches;
      panels.forEach((panel, index) => {
        panel.hidden = compact && index !== active;
        const switcher = switches[index];
        switcher.disabled = !compact || index !== active;
        if (compact) {
          switcher.setAttribute("aria-label", `${sections[index]} — show ${sections[(index + 1) % sections.length]}`);
          switcher.setAttribute("aria-controls", panels[(index + 1) % sections.length].id);
        } else {
          switcher.removeAttribute("aria-label");
          switcher.removeAttribute("aria-controls");
        }
      });
    }
    switches.forEach((switcher, index) => switcher.addEventListener("click", () => {
      if (!mobile.matches || index !== active) return;
      active = (active + 1) % sections.length;
      update();
      switches[active].focus({ preventScroll: true });
      announcement.textContent = `${sections[active]} · ${active + 1} of ${sections.length}`;
    }));
    mobile.addEventListener("change", update);
    update();
    passive.repaint();
  }
  function passiveRead(host, items, edition = null) {
    const store = window.PublicationState?.create();
    let read = {};
    function repaint() {
      for (const row of host.querySelectorAll(".reading-item")) row.classList.toggle("is-read", read[row.dataset.id] === true);
    }
    store?.subscribe((state) => { read = state.read; repaint(); });
    store?.setData(items, edition);
    return { store, repaint };
  }
  window.PublicationView = { json, columns, passiveRead,
    newest: (a, b) => epoch(b.published_at) - epoch(a.published_at) || String(a.id).localeCompare(String(b.id)) };
})();
