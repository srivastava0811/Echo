import { describe, expect, it } from "vitest";
import { extractElementMetadata } from "../src/services/metadata-extractor";
import { generateSelectors } from "../src/services/selector-generator";

describe("Metadata extraction & selector generation", () => {
  it("extracts label, role, test_id, and generates prioritized selectors", () => {
    document.body.innerHTML = `
      <form id="catalog-search-form" aria-label="Catalog Search">
        <label for="product-search">Search products</label>
        <input
          id="product-search"
          type="search"
          placeholder="Search hardware..."
          data-testid="product-search-input"
        />
        <button id="search-btn" type="submit" data-testid="search-submit">Search</button>
      </form>
    `;

    const input = document.getElementById("product-search")!;
    const meta = extractElementMetadata(input);
    const selectors = generateSelectors(input, meta);

    expect(meta.tag_name).toBe("input");
    expect(meta.role).toBe("searchbox");
    expect(meta.associated_label).toBe("Search products");
    expect(meta.test_id).toBe("product-search-input");

    const types = selectors.map((s) => s.type);
    expect(types).toContain("role");
    expect(types).toContain("label");
    expect(types).toContain("test_id");
    expect(types).toContain("placeholder");
    expect(types).toContain("css");
  });
});
