// @vitest-environment-options {"url":"https://news.ycombinator.com/newest"}
import { afterEach, expect, it, vi } from "vitest";
import { ExtractionMode, inspectCollection } from "../src/content/extraction-mode";

afterEach(() => { document.body.replaceChildren(); vi.restoreAllMocks(); });
function setup() {
  document.body.innerHTML = `<table><tbody><tr><td>Navigation</td></tr>
    <tr class="athing submission" id="123"><td><span class="titleline"><a href="https://example.com/post">A new story</a></span></td></tr>
    <tr><td><span class="score">1 point</span><span class="age"><a href="item?id=123">2 minutes ago</a></span></td></tr>
    </tbody></table>`;
  vi.spyOn(Element.prototype, "getClientRects").mockReturnValue([{ width: 100, height: 30 }] as unknown as DOMRectList);
  Object.defineProperty(document.querySelector(".titleline > a"), "innerText", { value: "A new story" });
}

it("pairs a story with its discussion identity when selecting title or metadata", () => {
  setup();
  const spec = inspectCollection(document.querySelector(".titleline > a")!)!;
  expect(inspectCollection(document.querySelector(".age > a")!)).toEqual(spec);
  expect(spec.identity_field).toBe("story_url");
  expect(Object.keys(spec.fields)).toEqual(["story_title", "article_url", "story_url"]);
  expect(spec.field_specs.story_title.type).toBe("text");
  expect(spec.field_specs.story_url.type).toBe("url");
  expect(JSON.stringify(spec)).not.toMatch(/minutes|points|score/);
  const story = document.querySelector("tr.athing")!;
  expect(document.evaluate(spec.fields.story_url.replace("xpath=", ""), story, null, XPathResult.FIRST_ORDERED_NODE_TYPE).singleNodeValue).toBe(document.querySelector(".age > a"));
});

it("rejects mismatched or ambiguous adjacent metadata", () => {
  setup();
  document.querySelector(".age > a")!.setAttribute("href", "item?id=999");
  expect(inspectCollection(document.querySelector(".titleline > a")!)).toBeNull();
  document.querySelector(".age")!.innerHTML = '<a href="item?id=123">now</a><a href="item?id=123">duplicate</a>';
  expect(inspectCollection(document.querySelector(".titleline > a")!)).toBeNull();
});

it("focuses story rows and blocks link navigation until extraction is confirmed", () => {
  setup();
  const onConfirm = vi.fn(); const mode = new ExtractionMode(onConfirm);
  mode.start();
  expect(document.activeElement).toBe(document.querySelector("tr.athing"));
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  const shadow = document.querySelector("[data-echo-extension]")!.shadowRoot!;
  (shadow.getElementById("confirm") as HTMLButtonElement).click();
  expect(onConfirm).toHaveBeenCalledOnce();
  expect(document.querySelector("tr.athing")!.hasAttribute("tabindex")).toBe(false);
  mode.stop();
});
