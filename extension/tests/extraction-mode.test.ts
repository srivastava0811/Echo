import { afterEach, describe, expect, it, vi } from "vitest";
import { ExtractionMode, inspectCollection } from "../src/content/extraction-mode";
import { isAuthorizedOrigin } from "../src/utils/url-authorization";

afterEach(() => { document.body.replaceChildren(); vi.restoreAllMocks(); });
function setup() {
  document.body.innerHTML = '<section id="records"><article class="record" data-record="announcement"><h2 class="title" data-field="title">Synthetic title</h2><span class="price" data-field="price">USD 12.50</span><span hidden data-field="token">private</span><input type="password" value="secret"></article></section>';
  vi.spyOn(Element.prototype, "getClientRects").mockReturnValue([{ width: 100, height: 30 }] as unknown as DOMRectList);
  document.querySelectorAll("h2, span").forEach(el => Object.defineProperty(el, "innerText", { value: el.textContent }));
  return document.querySelector("article")!;
}
describe("explicit extraction", () => {
  it("excludes Demo Lab controls from recording scope", () => {
    expect(isAuthorizedOrigin("http://localhost:8080/control.html")).toBe(false);
    expect(isAuthorizedOrigin("http://localhost:8080/api/lab/state")).toBe(false);
    expect(isAuthorizedOrigin("http://localhost:8080/announcements.html")).toBe(true);
  });
  it("keeps bounded observed fields, excludes hidden credentials and captures alternatives", () => {
    const spec = inspectCollection(setup())!;
    expect(Object.keys(spec.fields)).toEqual(["title", "price"]);
    expect(spec.field_specs.title.selector_alternatives).toContain('[data-field="title"]');
    expect(spec.field_specs.price.currency).toBe("USD");
    expect(JSON.stringify(spec)).not.toContain("secret");
  });
  it("blocks underlying actions and only emits after field confirmation", () => {
    const card = setup(); const click = vi.fn(); card.addEventListener("click", click);
    const confirmed = vi.fn(); const mode = new ExtractionMode(confirmed); mode.start();
    card.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    expect(click).not.toHaveBeenCalled(); expect(confirmed).not.toHaveBeenCalled();
    const shadow = document.querySelector('[data-echo-extension]')!.shadowRoot!;
    (shadow.getElementById("confirm") as HTMLButtonElement).click();
    expect(confirmed).toHaveBeenCalledOnce(); expect(document.querySelector('[data-echo-extension]')).toBeNull();
    mode.stop();
  });
  it("Escape exits without emitting extraction", () => {
    setup(); const confirmed = vi.fn(); const mode = new ExtractionMode(confirmed); mode.start();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(confirmed).not.toHaveBeenCalled(); expect(document.querySelector('[data-echo-extension]')).toBeNull(); mode.stop();
  });
  it("supports keyboard record selection and restores temporary focus attributes", () => {
    const card = setup(); const confirmed = vi.fn(); const mode = new ExtractionMode(confirmed); mode.start();
    expect(document.activeElement).toBe(card);
    card.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    const shadow = document.querySelector('[data-echo-extension]')!.shadowRoot!;
    expect((shadow.getElementById("confirm") as HTMLButtonElement).disabled).toBe(false);
    (shadow.getElementById("confirm") as HTMLButtonElement).click();
    expect(confirmed).toHaveBeenCalledOnce(); expect(card.hasAttribute("tabindex")).toBe(false); mode.stop();
  });
});
