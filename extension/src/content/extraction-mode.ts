import type { RecordedExtraction } from "../types/recording";
import { sanitizeText } from "../services/sanitizer";
import { isOverlayEventTarget } from "../services/event-normalizer";

function escape(value: string) { return value.replace(/[^a-zA-Z0-9_-]/g, char => `\\${char}`); }
export function visible(element: Element): boolean {
  if (element.closest("[hidden], [aria-hidden='true'], input, textarea, select, [contenteditable], [data-echo-extension]")) return false;
  const style = getComputedStyle(element);
  if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0" || element.getClientRects().length === 0) return false;
  let ancestor = element.parentElement;
  for (let depth = 0; ancestor && depth < 50; depth++, ancestor = ancestor.parentElement) {
    const parentStyle = getComputedStyle(ancestor);
    if (parentStyle.display === "none" || parentStyle.visibility === "hidden" || parentStyle.opacity === "0") return false;
  }
  return ancestor === null;
}
function selector(element: Element, relative = false): string | null {
  for (const attribute of ["data-field", "data-record", "data-testid"]) {
    const value = element.getAttribute(attribute);
    if (value && /^[a-zA-Z0-9_-]{1,100}$/.test(value)) return `[${attribute}="${value}"]`;
  }
  if (element.id && !relative) return `#${escape(element.id)}`;
  const cls = Array.from(element.classList).find(c => /^[a-zA-Z][a-zA-Z0-9_-]{0,80}$/.test(c));
  return cls ? `.${escape(cls)}` : null;
}
export function inspectCollection(element: Element): RecordedExtraction | null {
  if (!visible(element)) return null;
  const pageUrl = new URL(element.ownerDocument.URL);
  if (pageUrl.origin === "https://huggingface.co" && /^\/models\/?$/.test(pageUrl.pathname)) {
    return inspectHuggingFaceModel(element);
  }
  if (pageUrl.origin === "https://news.ycombinator.com" && pageUrl.pathname === "/newest") {
    return inspectHackerNewsStory(element);
  }
  if (pageUrl.origin === "https://finance.yahoo.com" && /^\/markets\/stocks\/most-active\/?$/.test(pageUrl.pathname)) {
    return inspectYahooStock(element);
  }
  const record = element.closest("[data-record], article, li, tr, [role='listitem']") || element;
  if (!visible(record)) return null;
  const collection = record.classList[0] && /^[a-zA-Z][a-zA-Z0-9_-]{0,80}$/.test(record.classList[0]) ? `.${record.classList[0]}` : selector(record);
  if (!collection) return null;
  const fields: Record<string, string> = {};
  const specs: RecordedExtraction["field_specs"] = {};
  const children = Array.from(record.querySelectorAll("[data-field], h1, h2, h3, p, span, a, time, td")).slice(0, 80);
  for (const child of children) {
    if (Object.keys(fields).length >= 20) break;
    if (!visible(child) || child.querySelector("input, textarea, select, [hidden], [aria-hidden='true']")) continue;
    const semanticSelector = selector(child, true);
    const sel = child.classList[0] && /^[a-zA-Z][a-zA-Z0-9_-]{0,80}$/.test(child.classList[0]) ? `.${child.classList[0]}` : semanticSelector;
    if (!sel || record.querySelectorAll(sel).length !== 1) continue;
    const name = (child.getAttribute("data-field") || child.getAttribute("aria-label") || child.classList[0] || child.tagName).replace(/[^a-zA-Z0-9_]/g, "_").slice(0, 64).toLowerCase();
    if (!name || fields[name] || /password|token|secret|auth|cookie|session|credit|card|ssn/i.test(name)) continue;
    const text = sanitizeText((child as HTMLElement).innerText, 200) ?? "";
    if (!text) continue;
    let type: RecordedExtraction["field_specs"][string]["type"] = "text";
    if (/^(true|false|yes|no)$/i.test(text)) type = "boolean";
    else if (/^[+-]?\d+$/.test(text)) type = "integer";
    else if (/^[+-]?\d+\.\d+$/.test(text)) type = "number";
    else if (/^USD\s+\d[\d,.]*$/.test(text)) type = "currency";
    else if (/^\d{4}-\d{2}-\d{2}$/.test(text)) type = "date";
    else if (child.tagName === "A") type = "url";
    const alternatives = [semanticSelector, ...Array.from(child.classList).filter(c => /^[a-zA-Z][a-zA-Z0-9_-]{0,80}$/.test(c)).map(c => `.${escape(c)}`)].filter((s): s is string => !!s && s !== sel && record.querySelectorAll(s).length === 1).slice(0, 5);
    fields[name] = sel;
    specs[name] = { type, required: true, evidence: "observed", selector_alternatives: alternatives, ...(type === "currency" ? { currency: "USD" } : {}) };
  }
  if (!Object.keys(fields).length) return null;
  const alternative = record.getAttribute("data-record") && selector(record)?.startsWith("[data-record=") ? selector(record) : null;
  // A record-specific ID/test ID cannot stand in for an entire repeated collection.
  const collectionAlternatives = alternative && alternative !== collection &&
    record.ownerDocument.querySelectorAll(alternative).length === record.ownerDocument.querySelectorAll(collection).length ? [alternative] : [];
  return { collection_selector: collection, collection_alternatives: collectionAlternatives, collection_container: record.parentElement ? selector(record.parentElement) : null, fields, field_specs: specs, identity_field: fields.id ? "id" : null, confirmed: true };
}

// Observed on the public model listing. Use repository URLs for identity rather
// than timestamps, counters, or utility classes shared by unrelated elements.
function inspectHuggingFaceModel(element: Element): RecordedExtraction | null {
  const url = new URL(element.ownerDocument.URL);
  if (url.origin !== "https://huggingface.co" || !/^\/models\/?$/.test(url.pathname)) return null;
  const collection = "article.overview-card-wrapper";
  const record = element.closest(collection);
  if (!record || !visible(record)) return null;
  const titleSelector = "h4";
  const linkSelector = ":scope > a[href]";
  if (record.querySelectorAll(titleSelector).length !== 1 || record.querySelectorAll(linkSelector).length !== 1) return null;
  const title = record.querySelector(titleSelector)!;
  const link = record.querySelector(linkSelector)!;
  const name = sanitizeText((title as HTMLElement).innerText, 200)?.trim();
  const href = link.getAttribute("href");
  if (!visible(title) || !visible(link) || !name || !href) return null;
  const target = new URL(href, url);
  if (target.origin !== url.origin || target.pathname !== `/${name}` || name.split("/").length !== 2) return null;
  return {
    collection_selector: collection, collection_alternatives: [], collection_container: null,
    fields: { repository_name: titleSelector, repository_url: linkSelector },
    field_specs: {
      repository_name: { type: "text", required: true, evidence: "observed", selector_alternatives: [] },
      repository_url: { type: "url", required: true, evidence: "observed", selector_alternatives: [] },
    },
    identity_field: "repository_url", confirmed: true,
  };
}

function inspectHackerNewsStory(element: Element): RecordedExtraction | null {
  const collection = "tr.athing[id]";
  const selectedRow = element.closest("tr");
  const record = element.closest(collection) ||
    (selectedRow?.previousElementSibling?.matches(collection) ? selectedRow.previousElementSibling : null);
  if (!record || !visible(record) || !/^\d+$/.test(record.id)) return null;
  const titleSelector = ".titleline > a";
  const titles = record.querySelectorAll(titleSelector);
  const metadata = record.nextElementSibling;
  const discussions = metadata?.querySelectorAll(".age > a");
  if (titles.length !== 1 || !discussions || discussions.length !== 1) return null;
  const title = titles[0];
  const discussion = discussions[0];
  if (!visible(title) || !visible(discussion) || !sanitizeText((title as HTMLElement).innerText, 200)) return null;
  const href = title.getAttribute("href");
  const discussionHref = discussion.getAttribute("href");
  if (!href || !discussionHref) return null;
  const base = element.ownerDocument.URL;
  const articleUrl = new URL(href, base);
  const storyUrl = new URL(discussionHref, base);
  if (!["http:", "https:"].includes(articleUrl.protocol) || articleUrl.username || articleUrl.password ||
      storyUrl.origin !== "https://news.ycombinator.com" || storyUrl.pathname !== "/item" ||
      storyUrl.searchParams.get("id") !== record.id) return null;
  return {
    collection_selector: collection, collection_alternatives: [], collection_container: null,
    fields: {
      story_title: titleSelector, article_url: titleSelector,
      // Playwright XPath keeps the observed adjacent metadata paired with its story.
      story_url: "xpath=following-sibling::tr[1]//span[@class='age']/a[@href=concat('item?id=',ancestor::tr/preceding-sibling::tr[1]/@id)]",
    },
    field_specs: {
      story_title: { type: "text", required: true, evidence: "observed", selector_alternatives: [] },
      article_url: { type: "url", required: true, evidence: "observed", selector_alternatives: [] },
      story_url: { type: "url", required: true, evidence: "observed", selector_alternatives: [] },
    },
    identity_field: "story_url", confirmed: true,
  };
}

function inspectYahooStock(element: Element): RecordedExtraction | null {
  const container = 'table:has(th[data-testid-header="ticker"])';
  const collection = `${container} tbody > tr[data-testid="data-table-v2-row"]`;
  const record = element.closest('tr[data-testid="data-table-v2-row"]');
  if (!record || !record.matches(collection) || !visible(record)) return null;
  const fields = {
    symbol: 'td[data-testid-cell="ticker"] a[data-testid="table-cell-ticker"]',
    company: 'td[data-testid-cell="companyshortname.raw"] > div',
    price: 'td[data-testid-cell="full_day_price"] [data-testid="change"]',
    change: 'td[data-testid-cell="full_day_change"] [data-testid="colorChange"]',
    change_percent: 'td[data-testid-cell="full_day_change_percent"] [data-testid="colorChange"]',
    volume: 'td[data-testid-cell="dayvolume"] [data-testid="change"]',
    quote_url: 'td[data-testid-cell="ticker"] a[data-testid="table-cell-ticker"]',
  };
  const observed = Object.fromEntries(Object.entries(fields).map(([name, sel]) => {
    const matches = record.querySelectorAll(sel);
    const node = matches.length === 1 && visible(matches[0]) ? matches[0] : null;
    return [name, node];
  }));
  if (Object.values(observed).some(node => !node || !sanitizeText((node as HTMLElement).innerText, 200)?.trim())) return null;
  const symbol = (observed.symbol as HTMLElement).innerText.trim();
  const href = observed.quote_url!.getAttribute("href");
  if (!/^[A-Z0-9][A-Z0-9.^=-]{0,31}$/i.test(symbol) || !href) return null;
  const quote = new URL(href, element.ownerDocument.URL);
  if (quote.origin !== "https://finance.yahoo.com" || quote.pathname.replace(/\/$/, "") !== `/quote/${encodeURIComponent(symbol)}`) return null;
  return {
    collection_selector: collection, collection_container: container, collection_alternatives: [], fields,
    field_specs: {
      symbol: { type: "text", required: true, evidence: "observed", selector_alternatives: [] },
      company: { type: "text", required: true, evidence: "observed", selector_alternatives: [] },
      price: { type: "number", required: true, evidence: "observed", selector_alternatives: [] },
      change: { type: "number", required: true, evidence: "observed", selector_alternatives: [] },
      change_percent: { type: "number", unit: "%", required: true, evidence: "observed", selector_alternatives: [] },
      // Yahoo abbreviates volume (e.g. 12.3M); retain its displayed text.
      volume: { type: "text", required: true, evidence: "observed", selector_alternatives: [] },
      quote_url: { type: "url", required: true, evidence: "observed", selector_alternatives: [] },
    },
    identity_field: "symbol", confirmed: true,
  };
}

export class ExtractionMode {
  private host: HTMLDivElement | null = null;
  private selected: RecordedExtraction | null = null;
  private focusBefore: HTMLElement | null = null;
  private tabIndices = new Map<Element, string | null>();
  constructor(private readonly onConfirm: (spec: RecordedExtraction) => void) {}
  start() {
    this.stop();
    const active = document.activeElement;
    this.focusBefore = (active?.shadowRoot?.activeElement || active) as HTMLElement | null;
    const pageUrl = new URL(document.URL);
    const recordSelector = pageUrl.origin === "https://news.ycombinator.com" && pageUrl.pathname === "/newest"
      ? "tr.athing[id]" : pageUrl.origin === "https://finance.yahoo.com" && /^\/markets\/stocks\/most-active\/?$/.test(pageUrl.pathname)
        ? 'tr[data-testid="data-table-v2-row"]' : "[data-record], article, li, tr, [role='listitem']";
    for (const record of Array.from(document.querySelectorAll(recordSelector)).filter(visible).slice(0, 50)) {
      this.tabIndices.set(record, record.getAttribute("tabindex"));
      record.setAttribute("tabindex", "0");
    }
    this.host = document.createElement("div"); this.host.dataset.echoExtension = "true";
    this.host.style.cssText = "position:fixed;right:20px;top:20px;z-index:2147483647";
    const overlay = document.getElementById("echo-overlay-host");
    if (overlay) for (const token of ["--ov-text", "--ov-surface", "--ov-border", "--ov-elevated"]) {
      this.host.style.setProperty(token, getComputedStyle(overlay).getPropertyValue(token));
    }
    const shadow = this.host.attachShadow({ mode: "open" });
    shadow.innerHTML = `<style>:host{font:13px Geist,system-ui;color:var(--ov-text,#f4f4f5)}section{background:var(--ov-surface,#141419);border:1px solid var(--ov-border,#3b3b46);border-radius:12px;padding:16px;width:min(360px,80vw);max-height:75vh;overflow:auto}button,select,input{font:inherit;background:var(--ov-elevated,#23232b);color:inherit;border:1px solid var(--ov-border,#52525b);border-radius:6px;padding:8px;margin:4px}label{display:block}h2{font-size:16px}</style><section role="dialog" aria-label="Extract Data"><h2>Extract Data</h2><p id="help">Select a visible record, or Tab to a record and press Enter. Page actions are blocked while selecting. Escape cancels.</p><div id="fields"></div><button id="confirm" disabled>Confirm fields</button><button id="cancel">Cancel</button></section>`;
    document.documentElement.append(this.host);
    shadow.getElementById("cancel")!.addEventListener("click", () => this.stop());
    shadow.getElementById("confirm")!.addEventListener("click", () => {
      if (this.selected && Object.keys(this.selected.fields).length) {
        this.selected.field_specs = Object.fromEntries(Object.keys(this.selected.fields).map(key => [key, this.selected!.field_specs[key]]));
        if (this.selected.identity_field && !(this.selected.identity_field in this.selected.fields)) this.selected.identity_field = null;
        this.onConfirm(this.selected);
      }
      this.stop();
    });
    window.addEventListener("click", this.pick, true); window.addEventListener("pointerdown", this.block, true); window.addEventListener("keydown", this.key, true);
    (this.tabIndices.keys().next().value as HTMLElement | undefined)?.focus();
  }
  stop() { window.removeEventListener("click", this.pick, true); window.removeEventListener("pointerdown", this.block, true); window.removeEventListener("keydown", this.key, true);
    for (const [record, tabindex] of this.tabIndices) { if (tabindex === null) record.removeAttribute("tabindex"); else record.setAttribute("tabindex", tabindex); }
    this.tabIndices.clear(); this.host?.remove(); this.host = null; this.selected = null;
    this.focusBefore?.focus?.(); this.focusBefore = null;
  }
  private block = (event: Event) => { if (!isOverlayEventTarget(event)) { event.preventDefault(); event.stopImmediatePropagation(); } };
  private key = (event: KeyboardEvent) => {
    if (event.key === "Escape") { event.preventDefault(); this.stop(); }
    else if (!isOverlayEventTarget(event) && event.key !== "Tab") {
      event.preventDefault(); event.stopImmediatePropagation();
      if ((event.key === "Enter" || event.key === " ") && event.target instanceof Element) this.choose(event.target);
    }
  };
  private pick = (event: MouseEvent) => {
    if (isOverlayEventTarget(event)) return;
    event.preventDefault(); event.stopImmediatePropagation();
    if (!(event.target instanceof Element)) return;
    this.choose(event.target);
  };
  private choose(target: Element) {
    if (!this.host?.shadowRoot) return;
    this.selected = inspectCollection(target);
    const shadow = this.host.shadowRoot;
    shadow.getElementById("help")!.textContent = this.selected ? "Review observed fields and types. Uncheck fields you do not want." : "No bounded visible fields found. Select a record with stable selectors.";
    const container = shadow.getElementById("fields")!; container.replaceChildren();
    (shadow.getElementById("confirm") as HTMLButtonElement).disabled = !this.selected;
    if (!this.selected) return;
    for (const [name, spec] of Object.entries(this.selected.field_specs)) {
      const label = document.createElement("label"); const check = document.createElement("input"); check.type = "checkbox"; check.checked = true;
      const original = this.selected.fields[name];
      check.addEventListener("change", () => { if (this.selected) { if (check.checked) this.selected.fields[name] = original; else delete this.selected.fields[name]; } });
      const input = document.createElement("select"); input.setAttribute("aria-label", `${name} type`);
      for (const type of ["text", "integer", "number", "currency", "boolean", "url", "date"] as const) { const option = document.createElement("option"); option.textContent = type; input.append(option); }
      const currency = document.createElement("input"); currency.placeholder = "Currency code (e.g. USD)"; currency.maxLength = 3; currency.value = spec.currency ?? ""; currency.setAttribute("aria-label", `${name} currency`); currency.hidden = spec.type !== "currency";
      currency.addEventListener("input", () => { spec.currency = currency.value.toUpperCase(); });
      input.value = spec.type; input.addEventListener("change", () => { spec.type = input.value as typeof spec.type; currency.hidden = spec.type !== "currency"; });
      label.append(check, document.createTextNode(name), input, currency); container.append(label);
    }
    (container.querySelector("input") as HTMLElement | null)?.focus();
  }
}
