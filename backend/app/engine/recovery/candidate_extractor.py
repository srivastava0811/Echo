"""Bounded, privacy-safe interactive candidate extraction from authorized pages."""

from __future__ import annotations

from playwright.async_api import Page

from app.schemas.recovery import CandidateElement

_EXTRACTION_SCRIPT = """
(maxCandidates) => {
  const selector = [
    'button',
    'a[href]',
    'input:not([type="hidden"]):not([type="password"])',
    'select',
    'textarea',
    '[role="button"]',
    '[role="textbox"]',
    '[role="searchbox"]',
    '[role="combobox"]',
    '[role="checkbox"]',
    '[role="radio"]',
    '[role="link"]'
  ].join(', ');

  const overlayHost = document.getElementById('echo-recorder-overlay-host');
  const vw = Math.max(window.innerWidth || 1280, 1);
  const vh = Math.max(window.innerHeight || 800, 1);
  const nodes = Array.from(document.querySelectorAll(selector));
  const results = [];

  for (const el of nodes) {
    if (results.length >= maxCandidates) break;
    if (overlayHost && overlayHost.contains(el)) continue;

    const style = window.getComputedStyle(el);
    if (!style || style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
      continue;
    }
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) continue;

    const tag = el.tagName.toLowerCase();
    const inputType = (el.getAttribute('type') || '').toLowerCase() || null;
    if (tag === 'input' && (inputType === 'password' || inputType === 'hidden')) continue;

    const disabled = Boolean(el.disabled) || el.getAttribute('aria-disabled') === 'true';
    const roleAttr = el.getAttribute('role') || (
      tag === 'button' ? 'button' :
      tag === 'a' ? 'link' :
      tag === 'select' ? 'combobox' :
      tag === 'textarea' ? 'textbox' :
      tag === 'input' && inputType === 'search' ? 'searchbox' :
      tag === 'input' && (inputType === 'checkbox' || inputType === 'radio') ? inputType :
      tag === 'input' && (inputType === 'submit' || inputType === 'button') ? 'button' :
      tag === 'input' ? 'textbox' : null
    );

    const id = el.id ? el.id.trim() : null;
    let labelText = null;
    if (id) {
      const labelEl = document.querySelector(`label[for="${CSS.escape(id)}"]`);
      if (labelEl) labelText = (labelEl.textContent || '').trim().slice(0, 180) || null;
    }
    if (!labelText) {
      const wrappingLabel = el.closest('label');
      if (wrappingLabel) labelText = (wrappingLabel.textContent || '').trim().slice(0, 180) || null;
    }

    const ariaLabel = (el.getAttribute('aria-label') || '').trim().slice(0, 180) || null;
    const placeholder = (el.getAttribute('placeholder') || '').trim().slice(0, 180) || null;
    const testId = (el.getAttribute('data-testid') || el.getAttribute('data-test-id') || '').trim().slice(0, 100) || null;
    const nameAttr = (el.getAttribute('name') || '').trim().slice(0, 100) || null;
    const visibleText = (el.innerText || el.textContent || el.value || '').trim().replace(/\\s+/g, ' ').slice(0, 180) || null;
    const accessibleName = ariaLabel || labelText || (tag === 'button' || tag === 'a' ? visibleText : null) || placeholder;

    let nearbyHeading = null;
    const container = el.closest('section, form, main, article, header, div');
    if (container) {
      const heading = container.querySelector('h1, h2, h3, h4');
      if (heading) nearbyHeading = (heading.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 140) || null;
    }
    const surrounding = container
      ? (container.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 220) || null
      : null;

    let locatorStrategy = 'css';
    let locatorValue = '';
    if (testId) {
      locatorStrategy = 'test_id';
      locatorValue = testId;
    } else if (id) {
      locatorStrategy = 'css';
      locatorValue = `#${CSS.escape(id)}`;
    } else if (roleAttr && accessibleName) {
      locatorStrategy = 'role';
      locatorValue = `${roleAttr}:${accessibleName}`;
    } else if (labelText) {
      locatorStrategy = 'label';
      locatorValue = labelText;
    } else if (placeholder) {
      locatorStrategy = 'placeholder';
      locatorValue = placeholder;
    } else if (nameAttr) {
      locatorStrategy = 'css';
      locatorValue = `${tag}[name="${nameAttr.replace(/"/g, '\\"')}"]`;
    } else if (visibleText && (tag === 'button' || tag === 'a')) {
      locatorStrategy = 'text';
      locatorValue = visibleText;
    } else {
      const cls = Array.from(el.classList || []).slice(0, 2).map((c) => `.${CSS.escape(c)}`).join('');
      locatorStrategy = 'css';
      locatorValue = cls ? `${tag}${cls}` : tag;
    }

    results.push({
      candidate_id: `cand_${String(results.length + 1).padStart(2, '0')}`,
      tag_name: tag,
      role: roleAttr,
      accessible_name: accessibleName,
      visible_text: visibleText,
      input_type: inputType,
      associated_label: labelText,
      placeholder: placeholder,
      test_id: testId,
      element_id: id,
      name_attr: nameAttr,
      surrounding_context: surrounding,
      nearby_heading: nearbyHeading,
      locator_strategy: locatorStrategy,
      locator_value: locatorValue,
      visible: true,
      enabled: !disabled,
      relative_x: Math.max(0, Math.min(1, Number(((rect.left + rect.width / 2) / vw).toFixed(3)))),
      relative_y: Math.max(0, Math.min(1, Number(((rect.top + rect.height / 2) / vh).toFixed(3))))
    });
  }
  return results;
}
"""


async def extract_interactive_candidates(
    page: Page, *, max_candidates: int = 40
) -> list[CandidateElement]:
    """Collect a bounded, privacy-sanitized list of visible interactive DOM candidates."""
    raw = await page.evaluate(_EXTRACTION_SCRIPT, max_candidates)
    candidates: list[CandidateElement] = []
    if not isinstance(raw, list):
        return candidates
    for item in raw:
        try:
            candidates.append(CandidateElement.model_validate(item))
        except Exception:
            continue
    return candidates
