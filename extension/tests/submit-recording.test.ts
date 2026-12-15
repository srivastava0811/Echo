import { afterEach, expect, it, vi } from "vitest";
import { BrowserEventCapturer, type CapturedEventPayload } from "../src/content/event-capturer";

afterEach(() => { document.body.replaceChildren(); vi.restoreAllMocks(); });

it("links only a submitter's actual click to its submit event", () => {
  document.body.innerHTML = '<form id="catalog-search-form"><input aria-label="Search products"><button id="search" type="submit">Search</button><button type="button" id="other">Other</button></form>';
  const events: CapturedEventPayload[] = [];
  const recorder = new BrowserEventCapturer(e => events.push(e));
  const form = document.querySelector("form")!;
  form.addEventListener("submit", e => e.preventDefault());
  recorder.start();
  try {
    document.getElementById("search")!.click();
    const click = events.find(e => e.type === "click")!;
    const submit = events.find(e => e.type === "submit")!;
    expect(submit.parameters.trigger_event_id).toBe(click.id);
    events.length = 0;
    document.getElementById("other")!.click();
    form.dispatchEvent(new SubmitEvent("submit", { bubbles: true, cancelable: true, submitter: document.getElementById("search") }));
    expect(events.find(e => e.type === "submit")!.parameters.trigger_event_id).toBeUndefined();
  } finally { recorder.stop(); }
});
