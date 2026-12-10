import type { ElementMetadata, ElementSelector } from "../types/recording";

function escapeQuotes(value: string): string {
  return value.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

function escapeCssIdent(value: string): string {
  if (typeof globalThis.CSS !== "undefined" && typeof globalThis.CSS.escape === "function") {
    return globalThis.CSS.escape(value);
  }
  return value.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
}

function isStableId(id: string | null | undefined): id is string {
  if (!id) return false;
  // Reject obvious auto-generated UUID/random numeric suffixes where possible
  if (/^[a-f0-9-]{24,}$/i.test(id)) return false;
  return true;
}

function buildStableCssSelector(element: Element, metadata: ElementMetadata): string {
  if (isStableId(metadata.element_id)) {
    return `#${escapeCssIdent(metadata.element_id)}`;
  }
  if (metadata.test_id) {
    return `[data-testid="${escapeQuotes(metadata.test_id)}"]`;
  }
  const tag = metadata.tag_name;
  if (metadata.name_attr) {
    return `${tag}[name="${escapeQuotes(metadata.name_attr)}"]`;
  }
  if (metadata.accessible_name && (tag === "button" || tag === "input" || tag === "select")) {
    const aria = element.getAttribute("aria-label");
    if (aria) {
      return `${tag}[aria-label="${escapeQuotes(aria)}"]`;
    }
  }

  // Fallback: shortest semantic CSS path with parent ID if available
  const parts: string[] = [];
  let current: Element | null = element;
  let depth = 0;
  while (current && depth < 4) {
    const currentTag = current.tagName.toLowerCase();
    const currentId = current.getAttribute("id");
    if (isStableId(currentId)) {
      parts.unshift(`#${escapeCssIdent(currentId)}`);
      break;
    }
    const parentEl: Element | null = current.parentElement;
    if (parentEl) {
      const sameTagSiblings = Array.from(parentEl.children).filter(
        (child) => child.tagName === current?.tagName
      );
      if (sameTagSiblings.length > 1) {
        const idx = sameTagSiblings.indexOf(current) + 1;
        parts.unshift(`${currentTag}:nth-of-type(${idx})`);
      } else {
        parts.unshift(currentTag);
      }
    } else {
      parts.unshift(currentTag);
    }
    current = parentEl;
    depth += 1;
  }
  return parts.join(" > ");
}

export function generateSelectors(
  element: Element,
  metadata: ElementMetadata
): ElementSelector[] {
  const selectors: ElementSelector[] = [];

  if (metadata.role && metadata.accessible_name) {
    selectors.push({
      type: "role",
      value: `${metadata.role}[name="${escapeQuotes(metadata.accessible_name)}"]`,
      confidence: 0.96,
    });
  }

  if (metadata.associated_label) {
    selectors.push({
      type: "label",
      value: metadata.associated_label,
      confidence: 0.93,
    });
  }

  if (metadata.test_id) {
    selectors.push({
      type: "test_id",
      value: metadata.test_id,
      confidence: 0.98,
    });
  }

  if (metadata.placeholder) {
    selectors.push({
      type: "placeholder",
      value: metadata.placeholder,
      confidence: 0.86,
    });
  }

  if (metadata.visible_text && metadata.visible_text.length <= 80) {
    selectors.push({
      type: "text",
      value: metadata.visible_text,
      confidence: 0.82,
    });
  }

  const cssSelector = buildStableCssSelector(element, metadata);
  if (cssSelector) {
    selectors.push({
      type: "css",
      value: cssSelector,
      confidence: isStableId(metadata.element_id) ? 0.9 : 0.72,
    });
  }

  return selectors.slice(0, 12);
}
