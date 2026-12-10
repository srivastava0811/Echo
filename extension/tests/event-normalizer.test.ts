import { describe, expect, it } from "vitest";
import {
  appendAndConsolidateEvent,
  isOverlayEventTarget,
} from "../src/services/event-normalizer";
import type { BrowserEvent } from "../src/types/recording";

function makeEvent(overrides: Partial<BrowserEvent>): BrowserEvent {
  return {
    id: "evt_1",
    recording_id: "rec_1",
    sequence_number: 1,
    timestamp: "2026-12-10T10:00:00.000Z",
    type: "click",
    page_url: "http://localhost:8080/",
    selectors: [{ type: "css", value: "#search-btn", confidence: 0.9 }],
    parameters: { button: "left" },
    element: {
      tag_name: "button",
      element_id: "search-btn",
      selectors: [],
    },
    ...overrides,
  };
}

describe("Event normalizer & overlay exclusion", () => {
  it("consolidates consecutive inputs, drops duplicate rapid clicks, and drops small scrolls", () => {
    let events: BrowserEvent[] = [];

    events = appendAndConsolidateEvent(
      events,
      makeEvent({
        id: "e1",
        type: "input",
        parameters: { value: "Lap" },
        element: { tag_name: "input", element_id: "product-search", selectors: [] },
      })
    );
    events = appendAndConsolidateEvent(
      events,
      makeEvent({
        id: "e2",
        type: "input",
        timestamp: "2026-12-10T10:00:01.000Z",
        parameters: { value: "Laptop" },
        element: { tag_name: "input", element_id: "product-search", selectors: [] },
      })
    );
    expect(events).toHaveLength(1);
    expect(events[0].parameters.value).toBe("Laptop");

    events = appendAndConsolidateEvent(
      events,
      makeEvent({
        id: "e3",
        type: "click",
        timestamp: "2026-12-10T10:00:02.000Z",
      })
    );
    events = appendAndConsolidateEvent(
      events,
      makeEvent({
        id: "e4",
        type: "click",
        timestamp: "2026-12-10T10:00:02.200Z",
      })
    );
    expect(events).toHaveLength(2);

    events = appendAndConsolidateEvent(
      events,
      makeEvent({
        id: "e5",
        type: "scroll",
        element: null,
        selectors: [],
        parameters: { scroll_y: 45, scroll_direction: "down" },
      })
    );
    expect(events).toHaveLength(2);
  });

  it("identifies and excludes Echo overlay interactions including Shadow DOM composedPath", () => {
    document.body.innerHTML = `
      <div id="echo-overlay-host" data-echo-extension="true"></div>
      <button id="normal-btn">Click me</button>
    `;

    const overlayHost = document.getElementById("echo-overlay-host")!;
    const shadow = overlayHost.attachShadow({ mode: "open" });
    const innerBtn = document.createElement("button");
    innerBtn.id = "echo-overlay-stop-btn";
    shadow.appendChild(innerBtn);

    let capturedOverlay = false;
    let capturedNormal = false;
    document.addEventListener("click", (ev) => {
      if (ev.target === overlayHost) {
        capturedOverlay = isOverlayEventTarget(ev);
      }
      if (ev.target === document.getElementById("normal-btn")) {
        capturedNormal = isOverlayEventTarget(ev);
      }
    });

    innerBtn.click();
    document.getElementById("normal-btn")!.click();

    expect(capturedOverlay).toBe(true);
    expect(capturedNormal).toBe(false);
  });
});
