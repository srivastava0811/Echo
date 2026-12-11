(function () {
  const searchInput = document.getElementById("announcement-search");
  const categorySelect = document.getElementById("category-filter");
  const filterBtn = document.getElementById("filter-submit-btn");
  const listEl = document.getElementById("announcements-list");
  const summaryEl = document.getElementById("announcement-summary");

  const params = new URLSearchParams(window.location.search);
  const datasetParam = params.get("dataset") === "v2" ? "dataset_v2.json" : "dataset_v1.json";

  let entries = [];

  function render() {
    const query = (searchInput.value || "").trim().toLowerCase();
    const category = categorySelect.value;

    const filtered = entries.filter((item) => {
      const catOk = category === "all" || item.category === category;
      const textOk =
        !query ||
        item.title.toLowerCase().includes(query) ||
        item.summary.toLowerCase().includes(query);
      return catOk && textOk;
    });

    summaryEl.textContent = `Showing ${filtered.length} announcement(s) from ${datasetParam}`;
    listEl.innerHTML = "";

    for (const item of filtered) {
      const article = document.createElement("article");
      article.className = "product-card announcement-card";
      article.setAttribute("data-testid", `announcement-${item.id}`);

      article.innerHTML = `
        <div class="card-top">
          <span class="category-pill announcement-category">${item.category}</span>
          <span class="announcement-date">${item.published_at}</span>
        </div>
        <h2 class="product-name announcement-title">${item.title}</h2>
        <p class="product-desc announcement-summary">${item.summary}</p>
        <div class="card-footer">
          <span class="product-price announcement-status">${item.status}</span>
          <span class="stock-label">${item.id}</span>
        </div>
      `;
      listEl.appendChild(article);
    }
  }

  fetch(`./${datasetParam}`)
    .then((r) => r.json())
    .then((data) => {
      entries = Array.isArray(data.items) ? data.items : [];
      render();
    })
    .catch(() => {
      summaryEl.textContent = "Failed to load announcement dataset.";
    });

  filterBtn.addEventListener("click", render);
})();
