(async function () {
  const searchInput = document.getElementById("announcement-search");
  const categorySelect = document.getElementById("category-filter");
  const filterBtn = document.getElementById("filter-submit-btn");
  const list = document.getElementById("announcements-list");
  const summary = document.getElementById("announcement-summary");
  const legacy = new URLSearchParams(location.search).get("dataset");
  const state = await fetch("/api/lab/state").then(r => r.json());
  let entries = state.items;
  if (legacy === "v2") entries = (await fetch("/dataset_v2.json").then(r => r.json())).items;
  if (state.ids) { filterBtn.id = "apply-news-filter"; filterBtn.removeAttribute("data-testid"); }
  if (state.labels) { filterBtn.textContent = "Find announcements"; filterBtn.setAttribute("aria-label", "Find announcements"); }
  if (state.position) filterBtn.parentElement.parentElement.prepend(filterBtn.parentElement);
  if (state.structure) { const wrap = document.createElement("div"); list.parentElement.insertBefore(wrap, list); wrap.append(list); }
  function field(tag, cls, name, value) {
    const el = document.createElement(tag);
    el.className = state.fields ? `news-${name}` : cls;
    el.dataset.field = name;
    el.textContent = value ?? "";
    return el;
  }
  function render() {
    const query = searchInput.value.trim().toLowerCase();
    const filtered = entries.filter(i => (categorySelect.value === "all" || i.category === categorySelect.value) &&
      (!query || `${i.title} ${i.summary}`.toLowerCase().includes(query)));
    summary.textContent = `Showing ${filtered.length} announcement(s) | ${query || "all topics"} | Synthetic dataset`;
    summary.dataset.query = query;
    list.replaceChildren();
    for (const item of filtered) {
      const article = document.createElement(state.structure ? "div" : "article");
      article.className = state.structure ? "news-record product-card" : "announcement-card product-card";
      article.dataset.record = "announcement";
      article.dataset.testid = `announcement-${item.id}`;
      article.append(field("span", "announcement-id stock-label", "id", item.id));
      if (!state.missing) article.append(field("h2", "announcement-title product-name", "title", item.title));
      article.append(field("span", "announcement-category category-pill", "category", item.category),
        field("time", "announcement-date", "published_at", item.published_at),
        field("p", "announcement-summary product-desc", "summary", item.summary),
        field("span", "announcement-status", "status", item.status));
      if (state.ambiguity) article.append(field("h2", "announcement-title product-name", "title", "Unrelated synthetic title"));
      list.append(article);
    }
  }
  filterBtn.addEventListener("click", render);
  render();
})().catch(() => { document.getElementById("announcement-summary").textContent = "Demo Lab unavailable. Start the local demo server."; });
