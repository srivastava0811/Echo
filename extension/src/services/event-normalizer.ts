import type { BrowserEvent } from "../types/recording";

const MIN_SCROLL_DELTA_PX = 150;
const DUPLICATE_CLICK_WINDOW_MS = 400;

export function isOverlayEventTarget(event: Event): boolean {
  const path = typeof event.composedPath === "function" ? event.composedPath() : [];
  for (const node of path) {
    if (node instanceof Element) {
      if (
        node.getAttribute("data-echo-extension") === "true" ||
        (node.id && node.id.startsWith("echo-overlay"))
      ) {
        return true;
      }
    }
  }
  const target = event.target;
  if (target instanceof Element) {
    return Boolean(
      target.closest('[data-echo-extension="true"]') ||
        target.closest('[id^="echo-overlay"]')
    );
  }
  return false;
}

function elementFingerprint(event: BrowserEvent): string {
  if (!event.element) return `page:${event.page_url}`;
  return [
    event.element.tag_name,
    event.element.element_id || "",
    event.element.test_id || "",
    event.element.name_attr || "",
    event.selectors[0]?.value || "",
  ].join("|");
}

export function appendAndConsolidateEvent(
  existingEvents: BrowserEvent[],
  incoming: BrowserEvent
): BrowserEvent[] {
  const next = [...existingEvents];
  const prev = next[next.length - 1];

  if (!prev) {
    if (
      incoming.type === "scroll" &&
      Math.abs(incoming.parameters.scroll_y ?? 0) < MIN_SCROLL_DELTA_PX
    ) {
      return next;
    }
    return [{ ...incoming, sequence_number: 1 }];
  }

  // Consolidate consecutive input completions on the same element.
  if (
    incoming.type === "input" &&
    prev.type === "input" &&
    incoming.page_url === prev.page_url &&
    elementFingerprint(incoming) === elementFingerprint(prev)
  ) {
    next[next.length - 1] = {
      ...incoming,
      sequence_number: prev.sequence_number,
    };
    return next;
  }

  // Consolidate or drop insignificant scrolls.
  if (incoming.type === "scroll") {
    const incomingY = incoming.parameters.scroll_y ?? 0;
    const prevScroll = [...next].reverse().find((e) => e.type === "scroll" && e.page_url === incoming.page_url);
    const baseScrollY = prevScroll?.parameters.scroll_y ?? 0;

    if (prev.type === "scroll" && prev.page_url === incoming.page_url) {
      next[next.length - 1] = {
        ...incoming,
        sequence_number: prev.sequence_number,
      };
      return next;
    }

    if (Math.abs(incomingY - baseScrollY) < MIN_SCROLL_DELTA_PX) {
      return next;
    }
  }

  // Deduplicate rapid double clicks or identical consecutive actions.
  const prevTime = Date.parse(prev.timestamp);
  const currTime = Date.parse(incoming.timestamp);
  if (
    incoming.type === prev.type &&
    elementFingerprint(incoming) === elementFingerprint(prev) &&
    JSON.stringify(incoming.parameters) === JSON.stringify(prev.parameters) &&
    currTime - prevTime >= 0 &&
    currTime - prevTime <= DUPLICATE_CLICK_WINDOW_MS
  ) {
    return next;
  }

  next.push({
    ...incoming,
    sequence_number: next.length + 1,
  });
  return next;
}
