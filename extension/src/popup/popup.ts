import { checkBackendHealth } from "../services/backend-client";
import { computeLiveDurationMs } from "../storage/state-store";
import type { BrowserEvent, ExtensionMessage, RecordingSessionState } from "../types/recording";
import {
  EVENT_TYPE_ICONS,
  formatDuration,
  summarizeBrowserEvent,
  UI_ICONS,
} from "../utils/event-format";
import {
  applyDocumentTheme,
  type ExtensionThemePreference,
  getStoredThemePreference,
  nextThemePreference,
  resolveExtensionTheme,
  setStoredThemePreference,
} from "../utils/theme";
import {
  DEFAULT_ALLOWED_DEMO_ORIGINS,
  DEFAULT_FRONTEND_URL,
  isAuthorizedOrigin,
} from "../utils/url-authorization";

const brandMark = document.getElementById("brand-mark") as HTMLSpanElement;
const statusPill = document.getElementById("status-pill") as HTMLSpanElement;
const backendBadge = document.getElementById("backend-badge") as HTMLSpanElement;
const themeToggleBtn = document.getElementById("theme-toggle-btn") as HTMLButtonElement;
const dashboardLink = document.getElementById("dashboard-link") as HTMLAnchorElement;

const viewIdle = document.getElementById("view-idle") as HTMLElement;
const viewActive = document.getElementById("view-active") as HTMLElement;
const viewCompleted = document.getElementById("view-completed") as HTMLElement;
const viewError = document.getElementById("view-error") as HTMLElement;

const authPill = document.getElementById("auth-pill") as HTMLSpanElement;
const activeSiteValue = document.getElementById("active-site-value") as HTMLParagraphElement;
const nameInput = document.getElementById("recording-name-input") as HTMLInputElement;
const startBtn = document.getElementById("start-btn") as HTMLButtonElement;
const openDemoLink = document.getElementById("open-demo-link") as HTMLAnchorElement;
const idleGuidance = document.getElementById("idle-guidance") as HTMLParagraphElement;

const activeRecDot = document.getElementById("active-rec-dot") as HTMLSpanElement;
const activeRecLabel = document.getElementById("active-rec-label") as HTMLSpanElement;
const activeOriginChip = document.getElementById("active-origin-chip") as HTMLSpanElement;
const durationValue = document.getElementById("duration-value") as HTMLDivElement;
const eventCountValue = document.getElementById("event-count-value") as HTMLDivElement;
const pauseBtn = document.getElementById("pause-btn") as HTMLButtonElement;
const resumeBtn = document.getElementById("resume-btn") as HTMLButtonElement;
const stopBtn = document.getElementById("stop-btn") as HTMLButtonElement;
const cancelBtn = document.getElementById("cancel-btn") as HTMLButtonElement;

const reviewEventCount = document.getElementById("review-event-count") as HTMLElement;
const reviewDuration = document.getElementById("review-duration") as HTMLElement;
const reviewStatusLabel = document.getElementById("review-status-label") as HTMLElement;
const submittedBanner = document.getElementById("submitted-banner") as HTMLDivElement;
const reviewControls = document.getElementById("review-controls") as HTMLDivElement;
const toggleReviewBtn = document.getElementById("toggle-review-btn") as HTMLButtonElement;
const eventsList = document.getElementById("events-list") as HTMLDivElement;
const confirmCheckbox = document.getElementById("confirm-submit-checkbox") as HTMLInputElement;
const discardBtn = document.getElementById("discard-btn") as HTMLButtonElement;
const submitBtn = document.getElementById("submit-btn") as HTMLButtonElement;
const clearBtn = document.getElementById("clear-btn") as HTMLButtonElement;

const errorMessageText = document.getElementById("error-message-text") as HTMLParagraphElement;
const retrySubmitBtn = document.getElementById("retry-submit-btn") as HTMLButtonElement;
const errorResetBtn = document.getElementById("error-reset-btn") as HTMLButtonElement;

brandMark.innerHTML = UI_ICONS.echoMark;
dashboardLink.href = DEFAULT_FRONTEND_URL;
dashboardLink.innerHTML = `${UI_ICONS.externalLink}<span>Console</span>`;
openDemoLink.href = DEFAULT_ALLOWED_DEMO_ORIGINS[0];
pauseBtn.innerHTML = `${UI_ICONS.pause}<span>Pause</span>`;
resumeBtn.innerHTML = `${UI_ICONS.play}<span>Resume</span>`;
stopBtn.innerHTML = `${UI_ICONS.stop}<span>Stop</span>`;
discardBtn.innerHTML = `${UI_ICONS.trash}<span>Discard</span>`;

let currentState: RecordingSessionState | null = null;
let currentTabAuthorized = false;
let activeTabInfo: chrome.tabs.Tab | null = null;
let reviewVisible = true;
let timerInterval: number | null = null;
let themePreference: ExtensionThemePreference = "dark";

function updateThemeButtonLabel(): void {
  if (themePreference === "dark") {
    themeToggleBtn.innerHTML = UI_ICONS.moon;
    themeToggleBtn.title = "Theme: Dark (click to switch)";
  } else if (themePreference === "light") {
    themeToggleBtn.innerHTML = UI_ICONS.sun;
    themeToggleBtn.title = "Theme: Light (click to switch)";
  } else {
    themeToggleBtn.innerHTML = UI_ICONS.monitor;
    themeToggleBtn.title = "Theme: System (click to switch)";
  }
}

async function sendBgMessage(
  msg: ExtensionMessage
): Promise<RecordingSessionState | null> {
  const res = (await chrome.runtime.sendMessage(msg)) as
    | RecordingSessionState
    | { error: string }
    | undefined;
  if (res && "error" in res) {
    if (currentState) {
      currentState = {
        ...currentState,
        status: "error",
        errorMessage: res.error,
      };
      render();
    }
    return null;
  }
  if (res) {
    currentState = res;
    render();
    return res;
  }
  return null;
}

function renderEvents(events: BrowserEvent[]): void {
  eventsList.innerHTML = "";
  for (const evt of events) {
    const summary = summarizeBrowserEvent(evt);
    const row = document.createElement("div");
    row.className = "event-row";

    const seq = document.createElement("span");
    seq.className = "event-seq mono";
    seq.textContent = String(evt.sequence_number).padStart(2, "0");

    const iconBox = document.createElement("span");
    iconBox.className = `evt-icon ${summary.tone}`;
    iconBox.innerHTML = EVENT_TYPE_ICONS[evt.type] || EVENT_TYPE_ICONS.click;

    const textWrap = document.createElement("div");
    textWrap.className = "evt-text";

    const detailDiv = document.createElement("div");
    detailDiv.className = "event-detail";
    detailDiv.textContent = summary.title;
    textWrap.appendChild(detailDiv);

    if (summary.subtitle) {
      const metaDiv = document.createElement("div");
      metaDiv.className = "event-meta mono";
      metaDiv.textContent = summary.subtitle;
      textWrap.appendChild(metaDiv);
    }

    row.appendChild(seq);
    row.appendChild(iconBox);
    row.appendChild(textWrap);
    eventsList.appendChild(row);
  }
}

function render(): void {
  const state = currentState;
  if (!state) return;

  statusPill.textContent = state.status.charAt(0).toUpperCase() + state.status.slice(1);
  statusPill.dataset.status = state.status;

  if (!nameInput.matches(":focus") && nameInput.value !== state.recordingName) {
    nameInput.value = state.recordingName;
  }

  const showIdle = state.status === "idle";
  const showActive = state.status === "recording" || state.status === "paused";
  const showCompleted = state.status === "completed" || state.status === "processing";
  const showError = state.status === "error";

  viewIdle.classList.toggle("hidden", !showIdle);
  viewActive.classList.toggle("hidden", !showActive);
  viewCompleted.classList.toggle("hidden", !showCompleted);
  viewError.classList.toggle("hidden", !showError);

  if (showIdle) {
    startBtn.disabled = !currentTabAuthorized;
    openDemoLink.classList.toggle("hidden", currentTabAuthorized);
    idleGuidance.textContent = currentTabAuthorized
      ? "Manual capture only. Passwords, hidden inputs, tokens, and unrecognized fields are excluded automatically."
      : "Open Hugging Face, Hacker News, Yahoo Finance or the local demonstration catalog in a standard tab to start recording.";
  }

  if (showActive) {
    const isRecording = state.status === "recording";
    activeRecDot.className = isRecording ? "rec-dot" : "rec-dot paused";
    activeRecLabel.textContent = isRecording ? "Recording" : "Paused";
    activeOriginChip.textContent = state.authorizedOrigin || "localhost:8080";
    durationValue.textContent = formatDuration(computeLiveDurationMs(state));
    eventCountValue.textContent = String(state.events.length);
    pauseBtn.classList.toggle("hidden", !isRecording);
    resumeBtn.classList.toggle("hidden", isRecording);
  }

  if (showCompleted) {
    reviewEventCount.textContent = String(state.events.length);
    reviewDuration.textContent = formatDuration(computeLiveDurationMs(state));
    reviewStatusLabel.textContent = state.submittedRecordingId
      ? "Submitted"
      : state.status === "processing"
        ? "Submitting"
        : "Review";

    if (state.submittedRecordingId) {
      submittedBanner.innerHTML = "";
      const text = document.createTextNode("Recording saved cleanly. ");
      const link = document.createElement("a");
      link.href = `${DEFAULT_FRONTEND_URL}/recordings/${encodeURIComponent(state.submittedRecordingId)}`;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Create Workflow in Echo";
      submittedBanner.appendChild(text);
      submittedBanner.appendChild(link);
      submittedBanner.classList.remove("hidden");
      reviewControls.classList.add("hidden");
      clearBtn.classList.remove("hidden");
    } else {
      submittedBanner.classList.add("hidden");
      reviewControls.classList.remove("hidden");
      clearBtn.classList.add("hidden");
      renderEvents(state.events);
      eventsList.classList.toggle("hidden", !reviewVisible);
      toggleReviewBtn.textContent = reviewVisible ? "Hide" : "Show";
      const isProcessing = state.status === "processing";
      submitBtn.disabled = !confirmCheckbox.checked || isProcessing;
      submitBtn.innerHTML = isProcessing
        ? "<span>Submitting...</span>"
        : `${UI_ICONS.send}<span>Submit Recording</span>`;
    }
  }

  if (showError) {
    errorMessageText.textContent =
      state.errorMessage || "An unexpected error occurred during recording.";
    retrySubmitBtn.classList.toggle("hidden", state.events.length === 0);
  }
}

async function init(): Promise<void> {
  themePreference = await getStoredThemePreference();
  applyDocumentTheme(resolveExtensionTheme(themePreference));
  updateThemeButtonLabel();

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  activeTabInfo = tab || null;

  if (tab?.url) {
    currentTabAuthorized = isAuthorizedOrigin(tab.url, undefined, {
      incognito: tab.incognito,
    });
    if (currentTabAuthorized) {
      authPill.textContent = "Authorized";
      authPill.className = "chip chip-ok";
      activeSiteValue.textContent = new URL(tab.url).origin;
    } else {
      authPill.textContent = "Restricted";
      authPill.className = "chip chip-warn";
      activeSiteValue.textContent = tab.url;
    }
  } else {
    authPill.textContent = "No Tab";
    authPill.className = "chip chip-neutral";
    activeSiteValue.textContent = "No active tab detected";
  }

  const health = await checkBackendHealth();
  if (health.ok) {
    backendBadge.textContent = "API";
    backendBadge.className = "conn-dot ok";
    backendBadge.title = "Backend connected";
  } else {
    backendBadge.textContent = "Offline";
    backendBadge.className = "conn-dot err";
    backendBadge.title = health.message || "Backend offline";
  }

  await sendBgMessage({ type: "GET_STATE" });

  if (timerInterval === null) {
    timerInterval = window.setInterval(() => {
      if (currentState && currentState.status === "recording") {
        durationValue.textContent = formatDuration(computeLiveDurationMs(currentState));
      }
    }, 1000);
  }
}

themeToggleBtn.addEventListener("click", async () => {
  themePreference = nextThemePreference(themePreference);
  await setStoredThemePreference(themePreference);
  updateThemeButtonLabel();
});

startBtn.addEventListener("click", async () => {
  confirmCheckbox.checked = false;
  const next = await sendBgMessage({
    type: "START_RECORDING",
    tabId: activeTabInfo?.id,
    url: activeTabInfo?.url,
    name: nameInput.value,
  });
  if (next?.status === "recording") {
    window.setTimeout(() => window.close(), 80);
  }
});

pauseBtn.addEventListener("click", () => void sendBgMessage({ type: "PAUSE_RECORDING" }));
resumeBtn.addEventListener("click", () => void sendBgMessage({ type: "RESUME_RECORDING" }));
stopBtn.addEventListener("click", async () => {
  const next = await sendBgMessage({ type: "STOP_RECORDING" });
  if (
    next?.status === "completed" &&
    currentTabAuthorized &&
    activeTabInfo?.id === next.authorizedTabId
  ) {
    window.setTimeout(() => window.close(), 80);
  }
});
cancelBtn.addEventListener("click", () => {
  confirmCheckbox.checked = false;
  void sendBgMessage({ type: "CANCEL_RECORDING" });
});
discardBtn.addEventListener("click", () => {
  confirmCheckbox.checked = false;
  void sendBgMessage({ type: "CLEAR_RECORDING" });
});
clearBtn.addEventListener("click", () => {
  confirmCheckbox.checked = false;
  void sendBgMessage({ type: "CLEAR_RECORDING" });
});
errorResetBtn.addEventListener("click", () => {
  confirmCheckbox.checked = false;
  void sendBgMessage({ type: "CLEAR_RECORDING" });
});

retrySubmitBtn.addEventListener("click", () => {
  void sendBgMessage({
    type: "SUBMIT_RECORDING",
    name: nameInput.value,
    userConfirmed: true,
  });
});

nameInput.addEventListener("change", () => {
  void sendBgMessage({ type: "RENAME_RECORDING", name: nameInput.value });
});

toggleReviewBtn.addEventListener("click", () => {
  reviewVisible = !reviewVisible;
  render();
});

confirmCheckbox.addEventListener("change", () => {
  render();
});

submitBtn.addEventListener("click", () => {
  void sendBgMessage({
    type: "SUBMIT_RECORDING",
    name: nameInput.value,
    userConfirmed: confirmCheckbox.checked,
  });
});

chrome.runtime.onMessage.addListener((message: ExtensionMessage) => {
  if (message.type === "STATE_UPDATED") {
    currentState = message.state;
    render();
  }
});

void init();
