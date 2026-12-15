// @vitest-environment-options {"url":"https://huggingface.co/models?sort=created"}
import { afterEach, expect, it, vi } from "vitest";
import { inspectCollection } from "../src/content/extraction-mode";

afterEach(() => { document.body.replaceChildren(); vi.restoreAllMocks(); });

it("extracts repository identity without volatile metadata or shared utility classes", () => {
  document.body.innerHTML = `<section><article class="overview-card-wrapper group/repo">
    <a class="flex items-center" href="/example/new-model"><div class="truncate">
      <header class="flex" title="example/new-model"><h4 class="text-md truncate">example/new-model</h4></header>
      <div class="flex"><span>Updated <time>2 minutes ago</time></span><span>123</span></div>
    </div></a></article></section>`;
  vi.spyOn(Element.prototype, "getClientRects").mockReturnValue([{ width: 100, height: 30 }] as unknown as DOMRectList);
  Object.defineProperty(document.querySelector("h4"), "innerText", { value: "example/new-model" });
  const spec = inspectCollection(document.querySelector("time")!)!;
  expect(spec.fields).toEqual({ repository_name: "h4", repository_url: ":scope > a[href]" });
  expect(spec.identity_field).toBe("repository_url");
  expect(spec.field_specs.repository_url.type).toBe("url");
  expect(document.querySelector(spec.collection_selector)?.querySelector(spec.fields.repository_url)?.getAttribute("href")).toBe("/example/new-model");
  expect(JSON.stringify(spec)).not.toMatch(/minutes|123|\.flex/);
});
