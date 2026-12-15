// @vitest-environment-options {"url":"https://finance.yahoo.com/markets/stocks/most-active/"}
import { afterEach, expect, it, vi } from "vitest";
import { ExtractionMode, inspectCollection } from "../src/content/extraction-mode";

afterEach(() => { document.body.replaceChildren(); vi.restoreAllMocks(); });
function setup() {
  document.body.innerHTML = `<table><thead><tr><th data-testid-header="ticker">Symbol</th></tr></thead><tbody>
    <tr data-testid="data-table-v2-row"><td data-testid-cell="ticker"><a data-testid="table-cell-ticker" href="/quote/TEST/">TEST</a></td>
    <td data-testid-cell="companyshortname.raw"><div>Test Company</div></td>
    <td data-testid-cell="full_day_price"><div><span data-testid="change">1,234.50</span><div hidden><fin-streamer>-1.25</fin-streamer><fin-streamer>(-0.10%)</fin-streamer></div></div></td>
    <td data-testid-cell="full_day_change"><span data-testid="colorChange">-1.25</span></td>
    <td data-testid-cell="full_day_change_percent"><span data-testid="colorChange">-0.10%</span></td>
    <td data-testid-cell="dayvolume"><span data-testid="change">12.3M</span></td></tr>
    </tbody></table>`;
  vi.spyOn(Element.prototype, "getClientRects").mockReturnValue([{ width: 100, height: 30 }] as unknown as DOMRectList);
  document.querySelectorAll("*").forEach(node => Object.defineProperty(node, "innerText", { configurable: true, get: () => node.textContent ?? "" }));
}

it("captures observed stock columns with numeric prices, percent units and ticker identity", () => {
  setup();
  const spec = inspectCollection(document.querySelector('td[data-testid-cell="full_day_price"]')!)!;
  expect(spec.identity_field).toBe("symbol");
  expect(spec.field_specs.price.type).toBe("number");
  expect(spec.field_specs.change_percent).toMatchObject({ type: "number", unit: "%" });
  expect(spec.field_specs.volume.type).toBe("text");
  const row = document.querySelector(spec.collection_selector)!;
  expect(row.querySelector(spec.fields.price)?.textContent).toBe("1,234.50");
  expect(Object.keys(spec.fields)).toEqual(["symbol", "company", "price", "change", "change_percent", "volume", "quote_url"]);
});

it("rejects a mismatched quote link and ambiguous prices", () => {
  setup(); const target = document.querySelector('a[data-testid="table-cell-ticker"]')!;
  target.setAttribute("href", "/quote/OTHER/");
  expect(inspectCollection(target)).toBeNull();
  target.setAttribute("href", "/quote/TEST/");
  document.querySelector('td[data-testid-cell="full_day_price"]')!.insertAdjacentHTML("beforeend", '<span data-testid="change">99</span>');
  expect(inspectCollection(target)).toBeNull();
});

it("focuses a stock row rather than the table header for keyboard extraction", () => {
  setup(); const confirmed = vi.fn(); const mode = new ExtractionMode(confirmed); mode.start();
  expect(document.activeElement).toBe(document.querySelector('tr[data-testid="data-table-v2-row"]'));
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  const shadow = document.querySelector("[data-echo-extension]")!.shadowRoot!;
  (shadow.getElementById("confirm") as HTMLButtonElement).click();
  expect(confirmed).toHaveBeenCalledOnce(); mode.stop();
});
