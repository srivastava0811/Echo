import { isOverlayEventTarget } from "../services/event-normalizer";
import { extractElementMetadata, findAssociatedLabel } from "../services/metadata-extractor";
import { isSensitiveOrUnrecognizedField, sanitizeText, sanitizeUrl } from "../services/sanitizer";
import { generateSelectors } from "../services/selector-generator";
import type { BrowserEvent, RecordedEventParameters } from "../types/recording";
import { visible } from "./extraction-mode";

export type CapturedEventPayload = Omit<BrowserEvent, "recording_id" | "sequence_number">;

function generateEventId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `evt_${crypto.randomUUID().replace(/-/g, "").slice(0, 10)}`;
  }
  return `evt_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

function resolveInteractiveTarget(rawTarget: EventTarget | null): Element | null {
  if (!(rawTarget instanceof Element)) return null;
  return (
    rawTarget.closest(
      'button, a[href], input, select, textarea, [role="button"], [role="link"], [role="checkbox"], [role="radio"]'
    ) || rawTarget
  );
}

export class BrowserEventCapturer {
  private active = false;
  private scrollTimer: number | null = null;
  private lastRecordedScrollY = 0;
  private lastClick: { id: string; element: Element; at: number } | null = null;

  constructor(private readonly onCapture: (event: CapturedEventPayload) => void) {}

  captureExtraction(spec: NonNullable<RecordedEventParameters["extraction"]>): void {
    this.emit("extract", null, { extraction: spec }, "Explicitly confirmed visible structured extraction");
  }

  start(): void {
    if (this.active) return;
    this.active = true;
    this.lastClick = null;
    this.lastRecordedScrollY = Math.round(window.scrollY || 0);

    document.addEventListener("click", this.handleClick, true);
    document.addEventListener("change", this.handleChange, true);
    document.addEventListener("blur", this.handleBlur, true);
    document.addEventListener("keydown", this.handleKeydown, true);
    document.addEventListener("submit", this.handleSubmit, true);
    window.addEventListener("scroll", this.handleScroll, { passive: true });
    window.addEventListener("popstate", this.handleNavigation);
    window.addEventListener("hashchange", this.handleNavigation);
  }

  stop(): void {
    if (!this.active) return;
    this.active = false;
    if (this.scrollTimer !== null) {
      window.clearTimeout(this.scrollTimer);
      this.scrollTimer = null;
    }

    document.removeEventListener("click", this.handleClick, true);
    document.removeEventListener("change", this.handleChange, true);
    document.removeEventListener("blur", this.handleBlur, true);
    document.removeEventListener("keydown", this.handleKeydown, true);
    document.removeEventListener("submit", this.handleSubmit, true);
    window.removeEventListener("scroll", this.handleScroll);
    window.removeEventListener("popstate", this.handleNavigation);
    window.removeEventListener("hashchange", this.handleNavigation);
  }

  private emit(
    type: CapturedEventPayload["type"],
    element: Element | null,
    parameters: RecordedEventParameters,
    semanticContext?: string | null
  ): string | undefined {
    if (!this.active) return;

    let metadata = null;
    let selectors: CapturedEventPayload["selectors"] = [];

    if (element) {
      const label = findAssociatedLabel(element);
      if (isSensitiveOrUnrecognizedField(element, label)) {
        return;
      }
      metadata = extractElementMetadata(element);
      selectors = generateSelectors(element, metadata);
      metadata.selectors = selectors;
    }

    const id = generateEventId();
    this.onCapture({
      id,
      timestamp: new Date().toISOString(),
      type,
      page_url: sanitizeUrl(window.location.href),
      page_title: sanitizeText(document.title, 240),
      element: metadata,
      selectors,
      parameters,
      semantic_context: sanitizeText(semanticContext, 300),
      structural_context: element ? boundedContext(element) : null,
    });
    return id;
  }

  private readonly handleClick = (event: MouseEvent): void => {
    if (!this.active || isOverlayEventTarget(event)) return;
    const target = resolveInteractiveTarget(event.target);
    if (!target) return;

    const tag = target.tagName.toLowerCase();
    // Avoid recording redundant click events when focusing text inputs/selects/checkboxes/radios
    // (their finalized change/input/checkbox/radio events capture the interaction cleanly).
    if (tag === "select" || tag === "textarea") return;
    if (tag === "input") {
      const type = (target.getAttribute("type") || "text").toLowerCase();
      if (type !== "submit" && type !== "button") {
        return;
      }
    }

    // Only capture clicks on genuinely interactive elements (not bare layout divs/body)
    const isInteractive =
      tag === "button" ||
      tag === "a" ||
      tag === "input" ||
      target.hasAttribute("role") ||
      target.hasAttribute("data-testid");
    if (!isInteractive) return;

    const buttonName =
      event.button === 1 ? "middle" : event.button === 2 ? "right" : "left";

    const id = this.emit(
      "click",
      target,
      { button: buttonName },
      `Clicked ${sanitizeText(target.textContent, 80) || tag}`
    );
    this.lastClick = id ? { id, element: target, at: Date.now() } : null;
  };

  private readonly handleChange = (event: Event): void => {
    if (!this.active || isOverlayEventTarget(event)) return;
    const target = event.target;
    if (!(target instanceof Element)) return;

    if (target instanceof HTMLSelectElement) {
      const selectedOption = target.options[target.selectedIndex];
      this.emit(
        "select",
        target,
        {
          selected_value: sanitizeText(target.value, 500),
          selected_label: sanitizeText(selectedOption?.text, 500),
        },
        "Selected dropdown option"
      );
      return;
    }

    if (target instanceof HTMLInputElement) {
      const type = (target.type || "text").toLowerCase();
      if (type === "checkbox") {
        this.emit(
          "checkbox",
          target,
          { checked: target.checked },
          target.checked ? "Checked option" : "Unchecked option"
        );
        return;
      }
      if (type === "radio") {
        this.emit(
          "radio",
          target,
          {
            value: sanitizeText(target.value, 200),
            checked: target.checked,
          },
          "Selected radio option"
        );
        return;
      }
      this.emitInputCompletion(target);
      return;
    }

    if (target instanceof HTMLTextAreaElement) {
      this.emitInputCompletion(target);
    }
  };

  private readonly handleBlur = (event: FocusEvent): void => {
    if (!this.active || isOverlayEventTarget(event)) return;
    const target = event.target;
    if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) {
      const type = target instanceof HTMLInputElement ? (target.type || "text").toLowerCase() : "text";
      if (type === "text" || type === "search" || type === "number") {
        this.emitInputCompletion(target);
      }
    }
  };

  private readonly handleKeydown = (event: KeyboardEvent): void => {
    if (!this.active || isOverlayEventTarget(event)) return;
    // Never log individual keystrokes; only finalize text input when Enter is pressed.
    if (event.key !== "Enter") return;
    const target = event.target;
    if (target instanceof HTMLInputElement) {
      const type = (target.type || "text").toLowerCase();
      if (type === "text" || type === "search" || type === "number") {
        this.emitInputCompletion(target);
      }
    }
  };

  private emitInputCompletion(target: HTMLInputElement | HTMLTextAreaElement): void {
    const cleanValue = sanitizeText(target.value, 2000);
    if (cleanValue === null) return;
    this.emit(
      "input",
      target,
      { value: cleanValue },
      "Completed text input"
    );
  }

  private readonly handleSubmit = (event: SubmitEvent): void => {
    if (!this.active || isOverlayEventTarget(event)) return;
    const target = event.target;
    if (!(target instanceof HTMLFormElement)) return;
    this.emit(
      "submit",
      target,
      { submit_method: (target.method || "get").toLowerCase(),
        trigger_event_id: this.lastClick && event.submitter === this.lastClick.element && Date.now() - this.lastClick.at < 1000
          ? this.lastClick.id : undefined },
      "Submitted form"
    );
    this.lastClick = null;
  };

  private readonly handleScroll = (): void => {
    if (!this.active) return;
    if (this.scrollTimer !== null) {
      window.clearTimeout(this.scrollTimer);
    }
    this.scrollTimer = window.setTimeout(() => {
      const currentY = Math.max(0, Math.round(window.scrollY || 0));
      const currentX = Math.max(0, Math.round(window.scrollX || 0));
      const delta = currentY - this.lastRecordedScrollY;
      if (Math.abs(delta) < 150) {
        return;
      }
      const direction = delta >= 0 ? "down" : "up";
      this.lastRecordedScrollY = currentY;
      this.emit(
        "scroll",
        null,
        {
          scroll_x: currentX,
          scroll_y: currentY,
          scroll_direction: direction,
        },
        `Scrolled ${direction}`
      );
    }, 350);
  };

  private readonly handleNavigation = (): void => {
    if (!this.active) return;
    const cleanUrl = sanitizeUrl(window.location.href);
    this.emit("navigate", null, { url: cleanUrl }, "Page navigation");
  };
}

export function boundedContext(element: Element): BrowserEvent["structural_context"] {
  const container = element.closest("form, article, section, [role='dialog'], li") || element.parentElement;
  if (!container || !visible(container)) return null;
  const heading = Array.from(container.querySelectorAll("h1, h2, h3, legend")).find(visible);
  return { container_tag: container.tagName.toLowerCase(),
    container_selector: container.id && /^[a-zA-Z][a-zA-Z0-9_-]{0,100}$/.test(container.id) ? `#${container.id}` : null,
    nearby_heading: heading ? sanitizeText((heading as HTMLElement).innerText, 160) : null,
    child_tags: Array.from(container.children).filter(visible).slice(0, 20).map(e => e.tagName.toLowerCase()) };
}
