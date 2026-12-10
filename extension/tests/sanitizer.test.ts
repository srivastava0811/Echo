import { describe, expect, it } from "vitest";
import {
  isSensitiveOrUnrecognizedField,
  sanitizeText,
  sanitizeUrl,
} from "../src/services/sanitizer";

describe("Privacy sanitizer", () => {
  it("excludes password, hidden, sensitive, and unrecognized inputs", () => {
    document.body.innerHTML = `
      <input id="pwd" type="password" aria-label="Password" />
      <input id="secret-token" type="hidden" value="abc" />
      <input id="card-number" type="text" placeholder="Credit card number" />
      <input type="text" />
      <input id="product-search" type="search" aria-label="Search products" />
    `;

    const pwd = document.getElementById("pwd")!;
    const hidden = document.getElementById("secret-token")!;
    const card = document.getElementById("card-number")!;
    const bare = document.querySelector('input[type="text"]:not([id])')!;
    const safeSearch = document.getElementById("product-search")!;

    expect(isSensitiveOrUnrecognizedField(pwd)).toBe(true);
    expect(isSensitiveOrUnrecognizedField(hidden)).toBe(true);
    expect(isSensitiveOrUnrecognizedField(card)).toBe(true);
    expect(isSensitiveOrUnrecognizedField(bare)).toBe(true);
    expect(isSensitiveOrUnrecognizedField(safeSearch)).toBe(false);
  });

  it("redacts sensitive URL query parameters and embedded secrets", () => {
    const cleanUrl = sanitizeUrl("http://localhost:8080/?token=secret123&q=laptop#frag");
    expect(cleanUrl).not.toContain("secret123");
    expect(cleanUrl).toContain("q=laptop");
    expect(cleanUrl).not.toContain("#frag");

    const cleanVal = sanitizeText("<script>alert(1)</script> Bearer mysecrettoken123");
    expect(cleanVal).not.toContain("<script>");
    expect(cleanVal).toContain("[REDACTED]");
  });
});
