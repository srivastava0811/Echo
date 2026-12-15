import { RecordingOverlay } from "../overlay/overlay";
import type { ExtensionMessage, RecordingSessionState } from "../types/recording";
import { isAuthorizedOrigin } from "../utils/url-authorization";
import { BrowserEventCapturer } from "./event-capturer";
import { ExtractionMode } from "./extraction-mode";

declare global {
  interface Window {
    __echoContentScriptCleanup?: () => void;
  }
}

// Clean up any prior instance if content.js is dynamically re-injected after an extension reload.
if (typeof window.__echoContentScriptCleanup === "function") {
  window.__echoContentScriptCleanup();
}
document.querySelectorAll("#echo-overlay-host").forEach((node) => node.remove());

let destroyed = false;

function dispatchAndApply(message: ExtensionMessage): void {
  if (destroyed || !chrome.runtime?.id) return;
  chrome.runtime
    .sendMessage(message)
    .then((response: RecordingSessionState | { error: string } | undefined) => {
      if (destroyed || !response || "error" in response) return;
      if (typeof response.status === "string") {
        applyState(response, response.status !== "idle");
      }
    })
    .catch(() => {
      // Ignore transient errors if extension context is reloading.
    });
}

const overlay = new RecordingOverlay({
  onPause: () => dispatchAndApply({ type: "PAUSE_RECORDING" }),
  onResume: () => dispatchAndApply({ type: "RESUME_RECORDING" }),
  onStop: () => dispatchAndApply({ type: "STOP_RECORDING" }),
  onRename: (name) => dispatchAndApply({ type: "RENAME_RECORDING", name }),
  onSubmit: (name, userConfirmed) =>
    dispatchAndApply({ type: "SUBMIT_RECORDING", name, userConfirmed }),
  onDiscard: () => dispatchAndApply({ type: "CLEAR_RECORDING" }),
  onExtract: () => extractionMode.start(),
});

const capturer = new BrowserEventCapturer((capturedEvent) => {
  if (destroyed || !chrome.runtime?.id) return;
  void chrome.runtime
    .sendMessage({
      type: "RECORD_EVENT",
      event: capturedEvent,
    } satisfies ExtensionMessage)
    .catch(() => {
      // Ignore if context invalidated.
    });
});
const extractionMode = new ExtractionMode(spec => capturer.captureExtraction(spec));

function applyState(state: RecordingSessionState, explicitAuthorized?: boolean): void {
  if (destroyed) return;
  const originOk = isAuthorizedOrigin(window.location.href);
  const tabOk =
    explicitAuthorized !== undefined
      ? explicitAuthorized && originOk
      : state.authorizedTabId !== null && originOk;

  if (tabOk && state.status === "recording") {
    capturer.start();
  } else {
    capturer.stop();
    extractionMode.stop();
  }

  overlay.render(state, tabOk);
}

const messageListener = (message: ExtensionMessage) => {
  if (!destroyed && message.type === "STATE_UPDATED") {
    applyState(message.state, message.tabAuthorized);
  }
};

chrome.runtime.onMessage.addListener(messageListener);

window.__echoContentScriptCleanup = () => {
  destroyed = true;
  capturer.stop();
  extractionMode.stop();
  overlay.unmount();
  chrome.runtime.onMessage.removeListener(messageListener);
};

// Sync initial state on script load without ever auto-starting recording.
if (isAuthorizedOrigin(window.location.href) && chrome.runtime?.id) {
  chrome.runtime
    .sendMessage({ type: "GET_STATE" } satisfies ExtensionMessage)
    .then((response: RecordingSessionState | undefined) => {
      if (!destroyed && response && typeof response.status === "string") {
        applyState(response);
      }
    })
    .catch(() => {
      // Background worker may not have an active session.
    });
}
