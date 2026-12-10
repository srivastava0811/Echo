import fs from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { RecordingOverlay } from "../src/overlay/overlay";
import { isOverlayEventTarget } from "../src/services/event-normalizer";
import { createInitialState } from "../src/storage/state-store";
import type { BrowserEvent } from "../src/types/recording";
import { nextThemePreference, resolveExtensionTheme } from "../src/utils/theme";

const SAMPLE_EVENT: BrowserEvent = {
  id: "evt_sample_1",
  recording_id: "rec_ov_1",
  sequence_number: 1,
  timestamp: "2026-12-10T10:00:02.000Z",
  type: "input",
  page_url: "http://localhost:8080/",
  element: {
    tag_name: "input",
    element_id: "product-search",
    accessible_name: "Search products",
    selectors: [],
  },
  selectors: [{ type: "css", value: "#product-search", confidence: 0.9 }],
  parameters: { value: "Laptop" },
};

describe("RecordingOverlay, post-stop Review & Submit Modal, and Obsidian tokens", () => {
  it("shows floating toolbar during recording/paused, opens Review & Submit modal on stop, and excludes all overlay clicks", () => {
    document.body.innerHTML = "";
    const onPause = vi.fn();
    const onResume = vi.fn();
    const onStop = vi.fn();
    const onRename = vi.fn();
    const onSubmit = vi.fn();
    const onDiscard = vi.fn();

    const overlay = new RecordingOverlay({
      onPause,
      onResume,
      onStop,
      onRename,
      onSubmit,
      onDiscard,
    });

    const recState = {
      ...createInitialState(),
      status: "recording" as const,
      recordingId: "rec_ov_1",
      recordingName: "Search Laptops",
      authorizedTabId: 1,
      authorizedOrigin: "http://localhost:8080",
      lastResumedAtMs: Date.now(),
      events: [SAMPLE_EVENT],
    };

    overlay.render(recState, true);

    const host = document.getElementById("echo-overlay-host");
    expect(host).not.toBeNull();
    expect(host?.getAttribute("data-echo-extension")).toBe("true");

    const shadow = host?.shadowRoot;
    expect(shadow?.getElementById("echo-overlay-label")?.textContent).toBe("REC");
    expect(
      shadow?.getElementById("echo-review-modal-backdrop")?.classList.contains("hidden")
    ).toBe(true);

    let excluded = false;
    document.addEventListener(
      "click",
      (ev) => {
        if (ev.target === host) {
          excluded = isOverlayEventTarget(ev);
        }
      },
      true
    );

    (shadow?.getElementById("echo-overlay-toggle-btn") as HTMLButtonElement).click();
    expect(onPause).toHaveBeenCalledTimes(1);
    expect(excluded).toBe(true);

    overlay.render({ ...recState, status: "paused" }, true);
    expect(shadow?.getElementById("echo-overlay-label")?.textContent).toBe("PAUSED");
    (shadow?.getElementById("echo-overlay-toggle-btn") as HTMLButtonElement).click();
    expect(onResume).toHaveBeenCalledTimes(1);

    (shadow?.getElementById("echo-overlay-stop-btn") as HTMLButtonElement).click();
    expect(onStop).toHaveBeenCalledTimes(1);

    // Transition to completed -> Review & Submit modal opens automatically
    overlay.render({ ...recState, status: "completed", accumulatedDurationMs: 4200 }, true);
    expect(
      shadow?.getElementById("echo-review-modal-backdrop")?.classList.contains("hidden")
    ).toBe(false);
    expect(shadow?.getElementById("echo-modal-events-list")?.textContent).toContain(
      'Enter "Laptop" into Search products'
    );

    const submitBtn = shadow?.getElementById("echo-modal-submit-btn") as HTMLButtonElement;
    const confirmCheckbox = shadow?.getElementById(
      "echo-modal-confirm-checkbox"
    ) as HTMLInputElement;
    expect(submitBtn.disabled).toBe(true);

    confirmCheckbox.checked = true;
    confirmCheckbox.dispatchEvent(new Event("change"));
    expect(submitBtn.disabled).toBe(false);

    // Minimize and restore modal
    (shadow?.getElementById("echo-modal-minimize-btn") as HTMLButtonElement).click();
    expect(
      shadow?.getElementById("echo-review-modal-backdrop")?.classList.contains("hidden")
    ).toBe(true);
    expect(shadow?.getElementById("echo-overlay-label")?.textContent).toBe("REVIEW");
    (shadow?.getElementById("echo-overlay-restore-btn") as HTMLButtonElement).click();
    expect(
      shadow?.getElementById("echo-review-modal-backdrop")?.classList.contains("hidden")
    ).toBe(false);

    // Submit from modal
    const modalNameInput = shadow?.getElementById(
      "echo-modal-name-input"
    ) as HTMLInputElement;
    modalNameInput.value = "Updated Laptop Search";
    submitBtn.click();
    expect(onSubmit).toHaveBeenCalledWith("Updated Laptop Search", true);

    // Render submitted confirmation state
    overlay.render(
      {
        ...recState,
        status: "completed",
        submittedRecordingId: "rec_ov_1",
      },
      true
    );
    const consoleLink = shadow?.getElementById(
      "echo-modal-console-link"
    ) as HTMLAnchorElement;
    expect(consoleLink.href).toBe("http://localhost:3100/recordings/rec_ov_1");

    // Clicking Done triggers onDiscard and returning to idle unmounts overlay
    (shadow?.getElementById("echo-modal-done-btn") as HTMLButtonElement).click();
    expect(onDiscard).toHaveBeenCalledTimes(1);

    overlay.render(createInitialState(), false);
    expect(document.getElementById("echo-overlay-host")).toBeNull();
  });

  it("cycles theme preferences and aligns extension CSS tokens with shared/design-tokens.json", () => {
    expect(nextThemePreference("dark")).toBe("light");
    expect(nextThemePreference("light")).toBe("system");
    expect(nextThemePreference("system")).toBe("dark");
    expect(resolveExtensionTheme("light")).toBe("light");
    expect(resolveExtensionTheme("dark")).toBe("dark");

    const sharedTokens = JSON.parse(
      fs.readFileSync(path.resolve(__dirname, "../../shared/design-tokens.json"), "utf8")
    ) as { themes: { dark: { bgApp: string; accent: string }; light: { bgApp: string; accent: string } } };

    const extensionCss = fs.readFileSync(
      path.resolve(__dirname, "../src/styles/obsidian-tokens.css"),
      "utf8"
    );

    expect(extensionCss).toContain(sharedTokens.themes.dark.bgApp);
    expect(extensionCss).toContain(sharedTokens.themes.dark.accent);
    expect(extensionCss).toContain(sharedTokens.themes.light.bgApp);
    expect(extensionCss).toContain(sharedTokens.themes.light.accent);
  });
});
