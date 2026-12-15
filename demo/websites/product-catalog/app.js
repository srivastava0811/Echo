(async function () {
  const products = window.ECHO_DEMO_PRODUCTS || [];
  const lab = await fetch("/api/lab/state").then(r => r.json()).catch(() => ({ priceDelta: 0 }));
  for (const item of products) item.price = Math.max(1, item.price + lab.priceDelta);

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

  const urlParams = new URLSearchParams(window.location.search);
  const activeVariant = urlParams.get("variant") || "";
  const catalogV2 = urlParams.get("catalog_v2") === "true";

  if (catalogV2) {
    for (const item of products) {
      if (typeof item.price === "number" && item.featuredRank <= 2) {
        item.price = Math.max(19, item.price - 25);
      }
    }
    products.push({
      id: "prod-v2-dock",
      name: "Echo Dock Pro",
      category: "peripherals",
      price: 149,
      description: "Thunderbolt workstation hub with dual display support.",
      inStock: true,
      featuredRank: 99,
    });
  }

  // Reproducible Phase 3 DOM drift variants for controlled recovery testing
  const submitBtn = document.getElementById("search-submit-btn");
  if (activeVariant === "v2_changed") {
    if (searchInput) {
      searchInput.id = "catalog-query-field";
      searchInput.removeAttribute("data-testid");
      searchInput.setAttribute("placeholder", "Find hardware or items...");
      searchInput.setAttribute("aria-label", "Find catalog items");
      const labelEl = document.querySelector('label[for="product-search"]');
      if (labelEl) {
        labelEl.setAttribute("for", "catalog-query-field");
        labelEl.textContent = "Find catalog items";
      }
    }
    if (submitBtn) {
      submitBtn.id = "run-catalog-filter";
      submitBtn.removeAttribute("data-testid");
      submitBtn.textContent = "Find Items";
    }
  } else if (activeVariant === "v3_ambiguous") {
    if (submitBtn) {
      submitBtn.id = "primary-ambiguous-btn";
      submitBtn.removeAttribute("data-testid");
      const cloneBtn = submitBtn.cloneNode(true);
      cloneBtn.id = "secondary-ambiguous-btn";
      submitBtn.parentElement?.appendChild(cloneBtn);
    }
  } else if (activeVariant === "v4_missing") {
    submitBtn?.remove();
  }

  const state = {
    query: urlParams.get("q") || "",
    category: urlParams.get("category") || "all",
    sort: urlParams.get("sort") || "featured",
    inStockOnly: urlParams.get("in_stock") === "true",
    layout: "grid",
  };

  function syncUrlQuery() {
    const params = new URLSearchParams();
    if (activeVariant) params.set("variant", activeVariant);
    if (catalogV2) params.set("catalog_v2", "true");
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
