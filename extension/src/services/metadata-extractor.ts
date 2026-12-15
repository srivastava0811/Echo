import type { ElementMetadata, ParentElementSummary } from "../types/recording";
import { sanitizeText } from "./sanitizer";

function escapeCssIdent(value: string): string {
  if (typeof globalThis.CSS !== "undefined" && typeof globalThis.CSS.escape === "function") {
    return globalThis.CSS.escape(value);
  }
  return value.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
}

export function findAssociatedLabel(element: Element): string | null {
  const id = element.getAttribute("id");
  if (id && element.ownerDocument) {
    const explicit = element.ownerDocument.querySelector(`label[for="${escapeCssIdent(id)}"]`);
    if (explicit?.textContent) {
      return sanitizeText(explicit.textContent, 200);
    }
  }

  const wrappingLabel = element.closest("label");
  if (wrappingLabel?.textContent) {
    return sanitizeText(wrappingLabel.textContent, 200);
  }

  const ariaLabelledBy = element.getAttribute("aria-labelledby");
  if (ariaLabelledBy && element.ownerDocument) {
    const parts = ariaLabelledBy
      .split(/\s+/)
      .map((refId) => element.ownerDocument?.getElementById(refId)?.textContent?.trim())
      .filter(Boolean);
    if (parts.length > 0) {
      return sanitizeText(parts.join(" "), 200);
    }
  }
  return null;
}

export function inferAriaRole(element: Element): string | null {
  const explicitRole = element.getAttribute("role");
  if (explicitRole) {
    return explicitRole.trim().toLowerCase();
  }

  const tag = element.tagName.toLowerCase();
  if (tag === "button") return "button";
  if (tag === "a" && element.hasAttribute("href")) return "link";
  if (tag === "select") return "combobox";
  if (tag === "textarea") return "textbox";
  if (tag === "input") {
    const type = (element.getAttribute("type") || "text").toLowerCase();
    if (type === "search") return "searchbox";
    if (type === "checkbox") return "checkbox";
    if (type === "radio") return "radio";
    if (type === "submit" || type === "button") return "button";
    if (type === "number") return "spinbutton";
    return "textbox";
  }
  return null;
}

export function computeAccessibleName(element: Element, labelText: string | null): string | null {
  const ariaLabel = element.getAttribute("aria-label");
  if (ariaLabel) return sanitizeText(ariaLabel, 240);
  if (labelText) return labelText;
  const tag = element.tagName.toLowerCase();
  if (tag === "button" || tag === "a") {
    return sanitizeText(element.textContent, 240);
  }
  const placeholder = element.getAttribute("placeholder");
  if (placeholder) return sanitizeText(placeholder, 240);
  const title = element.getAttribute("title");
  if (title) return sanitizeText(title, 240);
  return null;
}

function extractParentSummary(element: Element): ParentElementSummary | null {
  const parent = element.parentElement;
  if (!parent) return null;
  const meaningful =
    parent.closest("form, section, nav, main, article, header, footer, [role]") || parent;
  return {
    tag_name: meaningful.tagName.toLowerCase(),
    id: sanitizeText(meaningful.getAttribute("id"), 120),
    role: sanitizeText(meaningful.getAttribute("role"), 64),
    accessible_name: sanitizeText(meaningful.getAttribute("aria-label"), 160),
  };
}

function extractSurroundingContext(element: Element): string | null {
  const container = element.closest("form, section, article, main, nav, [role='dialog']");
  if (!container) return null;
  const ariaLabel = container.getAttribute("aria-label");
  if (ariaLabel) return sanitizeText(ariaLabel, 240);
  const heading = container.querySelector("h1, h2, h3, legend");
  if (heading?.textContent) return sanitizeText(heading.textContent, 240);
  const containerId = container.getAttribute("id");
  return containerId ? sanitizeText(containerId, 120) : null;
}

export function extractElementMetadata(element: Element): ElementMetadata {
  const associatedLabel = findAssociatedLabel(element);
  const role = inferAriaRole(element);
  const accessibleName = computeAccessibleName(element, associatedLabel);
  const tag = element.tagName.toLowerCase();

  let visibleText: string | null = null;
  if (tag !== "input" && tag !== "textarea" && tag !== "select") {
    visibleText = sanitizeText((element as HTMLElement).innerText, 240);
  }

  return {
    tag_name: tag,
    element_id: sanitizeText(element.getAttribute("id"), 160),
    role,
    accessible_name: accessibleName,
    associated_label: associatedLabel,
    placeholder: sanitizeText(element.getAttribute("placeholder"), 240),
    input_type:
      tag === "input" ? (element.getAttribute("type") || "text").toLowerCase() : null,
    name_attr: sanitizeText(element.getAttribute("name"), 160),
    visible_text: visibleText,
    test_id: sanitizeText(
      element.getAttribute("data-testid") || element.getAttribute("data-test-id"),
      160
    ),
    surrounding_context: extractSurroundingContext(element),
    parent: extractParentSummary(element),
    selectors: [],
  };
}
