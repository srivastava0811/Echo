(function () {
  const products = window.ECHO_DEMO_PRODUCTS || [];

  const form = document.getElementById("catalog-search-form");
  const searchInput = document.getElementById("product-search");
  const categorySelect = document.getElementById("category-filter");
  const sortSelect = document.getElementById("sort-by");
  const inStockCheckbox = document.getElementById("in-stock-checkbox");
  const resetBtn = document.getElementById("reset-filters-btn");
  const densityRadios = document.querySelectorAll('input[name="view-density"]');

  const resultsGrid = document.getElementById("product-results");
  const resultsSummary = document.getElementById("results-summary");
  const emptyState = document.getElementById("empty-state");

  const modal = document.getElementById("product-modal");
  const modalTitle = document.getElementById("modal-title");
  const modalCategory = document.getElementById("modal-category");
  const modalDescription = document.getElementById("modal-description");
  const modalPrice = document.getElementById("modal-price");
  const modalStock = document.getElementById("modal-stock");
  const closeModalBtn = document.getElementById("close-modal-btn");

  const state = {
    query: "",
    category: "all",
    sort: "featured",
    inStockOnly: false,
    layout: "grid",
  };

  function syncUrlQuery() {
    const params = new URLSearchParams();
    if (state.query) params.set("q", state.query);
    if (state.category !== "all") params.set("category", state.category);
    if (state.sort !== "featured") params.set("sort", state.sort);
    if (state.inStockOnly) params.set("in_stock", "true");
    const qs = params.toString();
    const target = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    window.history.replaceState({}, "", target);
  }

  function formatPrice(amount) {
    return `$${amount.toLocaleString("en-US")}`;
  }

  function getFilteredProducts() {
    const needle = state.query.trim().toLowerCase();
    const list = products.filter((item) => {
      if (state.category !== "all" && item.category !== state.category) {
        return false;
      }
      if (state.inStockOnly && !item.inStock) {
        return false;
      }
      if (needle) {
        const haystack = `${item.name} ${item.description} ${item.category}`.toLowerCase();
        if (!haystack.includes(needle)) {
          return false;
        }
      }
      return true;
    });

    list.sort((a, b) => {
      switch (state.sort) {
        case "price-asc":
          return a.price - b.price;
        case "price-desc":
          return b.price - a.price;
        case "name-asc":
          return a.name.localeCompare(b.name);
        default:
          return a.featuredRank - b.featuredRank;
      }
    });

    return list;
  }

  function openModal(product) {
    modalCategory.textContent = product.category;
    modalTitle.textContent = product.name;
    modalDescription.textContent = product.description;
    modalPrice.textContent = formatPrice(product.price);
    modalStock.textContent = product.inStock ? "In Stock" : "Backordered";
    modalStock.className = product.inStock ? "stock-badge" : "stock-badge out-of-stock";
    modal.classList.remove("hidden");
  }

  function closeModal() {
    modal.classList.add("hidden");
  }

  function render() {
    const items = getFilteredProducts();
    resultsGrid.className = state.layout === "list" ? "product-grid list-view" : "product-grid";
    resultsGrid.innerHTML = "";

    resultsSummary.textContent = `Showing ${items.length} of ${products.length} products`;

    if (items.length === 0) {
      emptyState.classList.remove("hidden");
      return;
    }

    emptyState.classList.add("hidden");

    for (const product of items) {
      const card = document.createElement("article");
      card.className = "product-card";
      card.setAttribute("data-product-id", product.id);
      card.setAttribute("data-testid", `product-card-${product.id}`);

      const top = document.createElement("div");
      top.className = "product-card-top";

      const chip = document.createElement("span");
      chip.className = "category-chip";
      chip.textContent = product.category;

      const stock = document.createElement("span");
      stock.className = product.inStock ? "stock-badge" : "stock-badge out-of-stock";
      stock.textContent = product.inStock ? "In Stock" : "Backordered";

      top.appendChild(chip);
      top.appendChild(stock);

      const body = document.createElement("div");
      const title = document.createElement("h3");
      title.className = "product-title";
      title.textContent = product.name;

      const desc = document.createElement("p");
      desc.className = "product-desc";
      desc.textContent = product.description;

      body.appendChild(title);
      body.appendChild(desc);

      const footer = document.createElement("div");
      footer.className = "product-card-footer";

      const price = document.createElement("span");
      price.className = "product-price";
      price.textContent = formatPrice(product.price);

      const detailsBtn = document.createElement("button");
      detailsBtn.type = "button";
      detailsBtn.className = "btn btn-secondary";
      detailsBtn.textContent = "View Details";
      detailsBtn.setAttribute("data-testid", `view-details-${product.id}`);
      detailsBtn.addEventListener("click", () => openModal(product));

      footer.appendChild(price);
      footer.appendChild(detailsBtn);

      card.appendChild(top);
      card.appendChild(body);
      card.appendChild(footer);

      resultsGrid.appendChild(card);
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    state.query = searchInput.value;
    syncUrlQuery();
    render();
  });

  searchInput.addEventListener("change", () => {
    state.query = searchInput.value;
    syncUrlQuery();
    render();
  });

  categorySelect.addEventListener("change", () => {
    state.category = categorySelect.value;
    syncUrlQuery();
    render();
  });

  sortSelect.addEventListener("change", () => {
    state.sort = sortSelect.value;
    syncUrlQuery();
    render();
  });

  inStockCheckbox.addEventListener("change", () => {
    state.inStockOnly = inStockCheckbox.checked;
    syncUrlQuery();
    render();
  });

  densityRadios.forEach((radio) => {
    radio.addEventListener("change", () => {
      if (radio.checked) {
        state.layout = radio.value;
        render();
      }
    });
  });

  resetBtn.addEventListener("click", () => {
    state.query = "";
    state.category = "all";
    state.sort = "featured";
    state.inStockOnly = false;
    state.layout = "grid";

    searchInput.value = "";
    categorySelect.value = "all";
    sortSelect.value = "featured";
    inStockCheckbox.checked = false;
    const gridRadio = document.getElementById("layout-grid");
    if (gridRadio) gridRadio.checked = true;

    syncUrlQuery();
    render();
  });

  closeModalBtn.addEventListener("click", closeModal);
  modal.addEventListener("click", (event) => {
    if (event.target === modal) {
      closeModal();
    }
  });

  render();
})();
