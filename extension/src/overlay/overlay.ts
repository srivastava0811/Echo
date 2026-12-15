import { computeLiveDurationMs } from "../storage/state-store";
import type { RecordingSessionState } from "../types/recording";
import {
  EVENT_TYPE_ICONS,
  formatDuration,
  summarizeBrowserEvent,
  UI_ICONS,
} from "../utils/event-format";
import {
  getStoredThemePreference,
  resolveExtensionTheme,
  THEME_STORAGE_KEY,
} from "../utils/theme";
import { DEFAULT_FRONTEND_URL } from "../utils/url-authorization";

export interface OverlayCallbacks {
  onExtract?: () => void;
  onPause: () => void;
  onResume: () => void;
  onStop: () => void;
  onRename: (name: string) => void;
  onSubmit: (name: string, userConfirmed: boolean) => void;
  onDiscard: () => void;
}

export class RecordingOverlay {
  private host: HTMLDivElement | null = null;
  private shadow: ShadowRoot | null = null;
  private timerHandle: number | null = null;
  private currentState: RecordingSessionState | null = null;
  private prevStatus: RecordingSessionState["status"] | null = null;
  private minimized = false;
  private confirmedChecked = false;
  private storageListenerAttached = false;

  constructor(private readonly callbacks: OverlayCallbacks) {}

  render(state: RecordingSessionState, isAuthorizedTab: boolean): void {
    const previousStatus = this.prevStatus;
    this.prevStatus = state.status;
    this.currentState = state;

    if (
      state.status === "recording" ||
      (state.status === "completed" &&
        (previousStatus === "recording" || previousStatus === "paused"))
    ) {
      this.minimized = false;
    }
    if (state.status === "recording" && previousStatus !== "recording") {
      this.confirmedChecked = false;
    }

    const isActiveCapture =
      state.status === "recording" || state.status === "paused";
    const isReviewable =
      state.status === "completed" ||
      state.status === "processing" ||
      (state.status === "error" && state.events.length > 0);

    const shouldShow = isAuthorizedTab && (isActiveCapture || isReviewable);

    if (!shouldShow) {
      this.confirmedChecked = false;
      this.minimized = false;
      this.unmount();
      return;
    }

    if (!this.host) {
      this.mount();
      void this.syncTheme();
    }
    this.updateView();
  }

  private async syncTheme(): Promise<void> {
    if (!this.host) return;
    const pref = await getStoredThemePreference();
    if (!this.host) return;
    this.host.dataset.theme = resolveExtensionTheme(pref);
  }

  private mount(): void {
    const host = document.createElement("div");
    host.id = "echo-overlay-host";
    host.setAttribute("data-echo-extension", "true");
    host.dataset.theme = "dark";
    host.style.cssText =
      "all: initial; position: fixed !important; top: 0 !important; left: 0 !important; right: 0 !important; bottom: 0 !important; z-index: 2147483647 !important; pointer-events: none !important; display: block !important;";

    const shadow = host.attachShadow({ mode: "open" });
    shadow.innerHTML = `
      <style>
        :host {
          --ov-app: #0C0C0F;
          --ov-surface: #141419;
          --ov-elevated: #1D1D24;
          --ov-hover: #23232B;
          --ov-border: #2B2B35;
          --ov-border-strong: #3B3B46;
          --ov-text: #F4F4F5;
          --ov-secondary: #A1A1AA;
          --ov-muted: #85858F;
          --ov-accent: #8B5CF6;
          --ov-accent-text: #A78BFA;
          --ov-accent-bg: rgba(139, 92, 246, 0.14);
          --ov-accent-border: rgba(139, 92, 246, 0.35);
          --ov-btn-bg: #7C3AED;
          --ov-btn-hover: #8B5CF6;
          --ov-btn-fg: #FFFFFF;
          --ov-success: #34D399;
          --ov-success-bg: rgba(52, 211, 153, 0.12);
          --ov-success-border: rgba(52, 211, 153, 0.32);
          --ov-warning: #FBBF24;
          --ov-error: #F87171;
          --ov-error-bg: rgba(248, 113, 113, 0.14);
          --ov-error-border: rgba(248, 113, 113, 0.36);
          --ov-info: #60A5FA;
          --ov-info-bg: rgba(96, 165, 250, 0.12);
          --ov-info-border: rgba(96, 165, 250, 0.32);
          --ov-glass-pill: rgba(20, 20, 25, 0.90);
          --ov-glass-dialog: rgba(20, 20, 25, 0.95);
          --ov-scrim: rgba(0, 0, 0, 0.62);
          --ov-shadow: 0 20px 48px rgba(0, 0, 0, 0.52);
          --ov-shadow-pill: 0 12px 32px rgba(0, 0, 0, 0.45);
        }
        :host([data-theme="light"]) {
          --ov-app: #F8F8FA;
          --ov-surface: #FFFFFF;
          --ov-elevated: #EEEEF3;
          --ov-hover: #E7E7ED;
          --ov-border: #DDDDE5;
          --ov-border-strong: #C5C5D0;
          --ov-text: #18181B;
          --ov-secondary: #52525B;
          --ov-muted: #71717A;
          --ov-accent: #7C3AED;
          --ov-accent-text: #6D28D9;
          --ov-accent-bg: rgba(124, 58, 237, 0.09);
          --ov-accent-border: rgba(124, 58, 237, 0.28);
          --ov-btn-bg: #7C3AED;
          --ov-btn-hover: #6D28D9;
          --ov-btn-fg: #FFFFFF;
          --ov-success: #047857;
          --ov-success-bg: rgba(4, 120, 87, 0.09);
          --ov-success-border: rgba(4, 120, 87, 0.26);
          --ov-warning: #B45309;
          --ov-error: #DC2626;
          --ov-error-bg: rgba(220, 38, 38, 0.09);
          --ov-error-border: rgba(220, 38, 38, 0.26);
          --ov-info: #2563EB;
          --ov-info-bg: rgba(37, 99, 235, 0.09);
          --ov-info-border: rgba(37, 99, 235, 0.26);
          --ov-glass-pill: rgba(255, 255, 255, 0.92);
          --ov-glass-dialog: rgba(255, 255, 255, 0.96);
          --ov-scrim: rgba(24, 24, 27, 0.42);
          --ov-shadow: 0 20px 48px rgba(24, 24, 27, 0.16);
          --ov-shadow-pill: 0 10px 28px rgba(24, 24, 27, 0.14);
        }
        * {
          box-sizing: border-box;
        }
        .hidden {
          display: none !important;
        }
        .mono {
          font-family: "Geist Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
          font-variant-numeric: tabular-nums;
        }
        .pill-anchor {
          position: fixed;
          right: 20px;
          bottom: 20px;
          pointer-events: none;
        }
        .toolbar {
          pointer-events: auto;
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 7px 10px;
          border-radius: 10px;
          background: var(--ov-surface);
          background: var(--ov-glass-pill);
          border: 1px solid var(--ov-border-strong);
          box-shadow: var(--ov-shadow-pill);
          backdrop-filter: blur(12px);
          -webkit-backdrop-filter: blur(12px);
          color: var(--ov-text);
          font-family: "Geist", Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          font-size: 12px;
          line-height: 1;
        }
        .mark {
          display: inline-flex;
          align-items: center;
          flex-shrink: 0;
        }
        .status-badge {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          font-weight: 600;
          letter-spacing: 0.02em;
        }
        .status-dot {
          width: 7px;
          height: 7px;
          border-radius: 50%;
          background: var(--ov-error);
          flex-shrink: 0;
        }
        .status-dot.paused {
          background: var(--ov-warning);
        }
        .status-dot.review {
          background: var(--ov-accent);
        }
        .divider {
          width: 1px;
          height: 14px;
          background: var(--ov-border-strong);
        }
        .meta {
          color: var(--ov-secondary);
          font-size: 11px;
        }
        .btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 5px;
          border: 1px solid var(--ov-border-strong);
          background: var(--ov-elevated);
          color: var(--ov-text);
          border-radius: 6px;
          height: 28px;
          padding: 0 10px;
          font-family: inherit;
          font-size: 12px;
          font-weight: 500;
          cursor: pointer;
          text-decoration: none;
        }
        .btn:hover:not(:disabled) {
          background: var(--ov-hover);
        }
        .btn:disabled {
          opacity: 0.45;
          cursor: not-allowed;
        }
        .btn:focus-visible,
        .icon-btn:focus-visible,
        .input:focus-visible {
          outline: 2px solid var(--ov-accent);
          outline-offset: 2px;
        }
        .btn-primary {
          background: var(--ov-btn-bg);
          border-color: transparent;
          color: var(--ov-btn-fg);
          height: 34px;
          padding: 0 14px;
          font-size: 13px;
        }
        .btn-primary:hover:not(:disabled) {
          background: var(--ov-btn-hover);
        }
        .btn-secondary {
          height: 34px;
          padding: 0 14px;
          font-size: 13px;
        }
        .btn-stop {
          background: var(--ov-error-bg);
          border-color: var(--ov-error-border);
          color: var(--ov-error);
        }
        .icon-btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          width: 28px;
          height: 28px;
          border-radius: 6px;
          border: 1px solid var(--ov-border);
          background: var(--ov-elevated);
          color: var(--ov-secondary);
          cursor: pointer;
        }
        .icon-btn:hover {
          background: var(--ov-hover);
          color: var(--ov-text);
        }

        @keyframes echo-modal-in {
          from {
            opacity: 0;
            transform: scale(0.97) translateY(6px);
          }
          to {
            opacity: 1;
            transform: scale(1) translateY(0);
          }
        }
        @media (prefers-reduced-motion: reduce) {
          .modal-card {
            animation: none !important;
          }
        }
        /* Centered Post-Stop Review & Submit Modal */
        .modal-backdrop {
          pointer-events: auto;
          position: fixed;
          inset: 0;
          background: var(--ov-scrim);
          backdrop-filter: blur(4px);
          -webkit-backdrop-filter: blur(4px);
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 16px;
          font-family: "Geist", Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          color: var(--ov-text);
        }
        .modal-card {
          width: 100%;
          max-width: 460px;
          max-height: calc(100vh - 32px);
          display: flex;
          flex-direction: column;
          background: var(--ov-surface);
          background: var(--ov-glass-dialog);
          border: 1px solid var(--ov-border-strong);
          border-radius: 14px;
          box-shadow: var(--ov-shadow);
          backdrop-filter: blur(20px);
          -webkit-backdrop-filter: blur(20px);
          overflow: hidden;
          animation: echo-modal-in 160ms cubic-bezier(0.2, 0, 0, 1) both;
        }
        .modal-header {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding: 14px 16px;
          border-bottom: 1px solid var(--ov-border);
        }
        .modal-title-group {
          display: flex;
          align-items: center;
          gap: 10px;
          min-width: 0;
        }
        .modal-title {
          margin: 0;
          font-size: 15px;
          font-weight: 600;
          line-height: 1.2;
        }
        .modal-subtitle {
          margin: 2px 0 0;
          font-size: 12px;
          color: var(--ov-secondary);
        }
        .modal-body {
          padding: 16px;
          overflow-y: auto;
          display: flex;
          flex-direction: column;
          gap: 14px;
        }
        .field label {
          display: block;
          font-size: 12px;
          font-weight: 500;
          color: var(--ov-secondary);
          margin-bottom: 5px;
        }
        .input {
          width: 100%;
          height: 36px;
          border-radius: 6px;
          border: 1px solid var(--ov-border-strong);
          background: var(--ov-app);
          color: var(--ov-text);
          padding: 0 10px;
          font-family: inherit;
          font-size: 13px;
        }
        .summary-grid {
          display: grid;
          grid-template-columns: repeat(3, 1fr);
          border: 1px solid var(--ov-border);
          border-radius: 10px;
          background: var(--ov-app);
          overflow: hidden;
        }
        .summary-cell {
          padding: 9px 11px;
        }
        .summary-cell + .summary-cell {
          border-left: 1px solid var(--ov-border);
        }
        .summary-label {
          display: block;
          font-size: 11px;
          color: var(--ov-muted);
        }
        .summary-val {
          display: block;
          margin-top: 2px;
          font-size: 12px;
          font-weight: 600;
          color: var(--ov-text);
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .timeline-box {
          border: 1px solid var(--ov-border);
          border-radius: 10px;
          background: var(--ov-app);
          max-height: 196px;
          overflow-y: auto;
        }
        .timeline-row {
          display: flex;
          align-items: flex-start;
          gap: 10px;
          padding: 8px 11px;
        }
        .timeline-row + .timeline-row {
          border-top: 1px solid var(--ov-border);
        }
        .seq {
          width: 20px;
          font-size: 11px;
          color: var(--ov-muted);
          padding-top: 3px;
          flex-shrink: 0;
        }
        .evt-icon {
          width: 24px;
          height: 24px;
          border-radius: 6px;
          border: 1px solid var(--ov-border);
          background: var(--ov-elevated);
          color: var(--ov-text);
          display: inline-flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
        }
        .evt-icon.accent {
          color: var(--ov-accent-text);
          background: var(--ov-accent-bg);
          border-color: var(--ov-accent-border);
        }
        .evt-icon.info {
          color: var(--ov-info);
          background: var(--ov-info-bg);
          border-color: var(--ov-info-border);
        }
        .evt-icon.success {
          color: var(--ov-success);
          background: var(--ov-success-bg);
          border-color: var(--ov-success-border);
        }
        .evt-text {
          min-width: 0;
          flex: 1;
        }
        .evt-title {
          font-size: 12px;
          font-weight: 500;
          color: var(--ov-text);
          word-break: break-word;
        }
        .evt-sub {
          margin-top: 2px;
          font-size: 11px;
          color: var(--ov-muted);
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .confirm-row {
          display: flex;
          align-items: flex-start;
          gap: 8px;
          font-size: 12px;
          color: var(--ov-secondary);
          cursor: pointer;
          line-height: 1.4;
        }
        .confirm-row input {
          margin-top: 2px;
          accent-color: var(--ov-accent);
        }
        .banner {
          display: flex;
          align-items: flex-start;
          gap: 9px;
          border-radius: 8px;
          padding: 10px 12px;
          border: 1px solid var(--ov-border);
          font-size: 12px;
        }
        .banner-error {
          background: var(--ov-error-bg);
          border-color: var(--ov-error-border);
          color: var(--ov-text);
        }
        .banner-error svg {
          color: var(--ov-error);
          flex-shrink: 0;
        }
        .banner-success {
          background: var(--ov-success-bg);
          border-color: var(--ov-success-border);
          color: var(--ov-text);
        }
        .banner-success svg {
          color: var(--ov-success);
          flex-shrink: 0;
        }
        .modal-footer {
          display: flex;
          align-items: center;
          justify-content: flex-end;
          gap: 8px;
          padding: 12px 16px;
          border-top: 1px solid var(--ov-border);
          background: var(--ov-elevated);
        }
        @supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
          .toolbar {
            background: var(--ov-surface);
          }
          .modal-card {
            background: var(--ov-surface);
          }
        }
      </style>

      <!-- Active Recording / Paused Toolbar OR Minimized Review Pill -->
      <div class="pill-anchor hidden" id="echo-pill-anchor" data-echo-extension="true">
        <div
          class="toolbar"
          id="echo-overlay-pill"
          role="toolbar"
          aria-label="Echo recording controls"
          data-echo-extension="true"
        >
          <span class="mark" id="echo-pill-mark" aria-hidden="true"></span>
          <span class="status-badge">
            <span class="status-dot" id="echo-overlay-dot"></span>
            <span id="echo-overlay-label">REC</span>
          </span>
          <span class="divider" aria-hidden="true"></span>
          <span class="meta mono" id="echo-overlay-timer">00:00</span>
          <span class="meta mono" id="echo-overlay-count">0 events</span>
          <button type="button" class="btn" id="echo-overlay-toggle-btn"></button>
          <button type="button" class="btn" id="echo-overlay-extract-btn">Extract Data</button>
          <button type="button" class="btn btn-stop" id="echo-overlay-stop-btn"></button>
          <button type="button" class="btn btn-primary hidden" id="echo-overlay-restore-btn" style="height:26px;padding:0 10px;font-size:11px;">
            Review &amp; Submit
          </button>
        </div>
      </div>

      <!-- Post-Stop Review & Submit Modal -->
      <div class="modal-backdrop hidden" id="echo-review-modal-backdrop" data-echo-extension="true">
        <div
          class="modal-card"
          id="echo-review-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="echo-modal-title"
          data-echo-extension="true"
        >
          <div class="modal-header">
            <div class="modal-title-group">
              <span class="mark" id="echo-modal-mark" aria-hidden="true"></span>
              <div>
                <h2 class="modal-title" id="echo-modal-title">Review &amp; Submit Recording</h2>
                <p class="modal-subtitle" id="echo-modal-subtitle">
                  Verify sanitized events before sending to the local Echo backend.
                </p>
              </div>
            </div>
            <button
              type="button"
              class="icon-btn"
              id="echo-modal-minimize-btn"
              aria-label="Minimize review dialog"
              title="Minimize"
            ></button>
          </div>

          <div class="modal-body">
            <div class="summary-grid">
              <div class="summary-cell">
                <span class="summary-label">Events</span>
                <span class="summary-val mono" id="echo-modal-events-count">0</span>
              </div>
              <div class="summary-cell">
                <span class="summary-label">Duration</span>
                <span class="summary-val mono" id="echo-modal-duration">00:00</span>
              </div>
              <div class="summary-cell">
                <span class="summary-label">Authorized Site</span>
                <span class="summary-val mono" id="echo-modal-origin">localhost:8080</span>
              </div>
            </div>

            <div class="banner banner-error hidden" id="echo-modal-error" role="alert">
              <span id="echo-modal-error-icon" aria-hidden="true"></span>
              <span id="echo-modal-error-text"></span>
            </div>

            <div class="banner banner-success hidden" id="echo-modal-success">
              <span id="echo-modal-success-icon" aria-hidden="true"></span>
              <div>
                <strong>Recording saved to Echo</strong>
                <div class="mono" id="echo-modal-saved-id" style="margin-top:2px;font-size:11px;"></div>
              </div>
            </div>

            <div id="echo-modal-review-fields" style="display:flex;flex-direction:column;gap:12px;">
              <div class="field">
                <label for="echo-modal-name-input">Recording Name</label>
                <input
                  id="echo-modal-name-input"
                  class="input"
                  type="text"
                  maxlength="160"
                  placeholder="Product Catalog Recording"
                />
              </div>

              <div class="timeline-box" id="echo-modal-events-list"></div>

              <label class="confirm-row" for="echo-modal-confirm-checkbox">
                <input id="echo-modal-confirm-checkbox" type="checkbox" />
                <span>
                  I reviewed these sanitized events and confirm submission to the local Echo backend.
                </span>
              </label>
            </div>
          </div>

          <div class="modal-footer" id="echo-modal-footer-review">
            <button type="button" class="btn btn-secondary" id="echo-modal-discard-btn"></button>
            <button type="button" class="btn btn-primary" id="echo-modal-submit-btn" disabled></button>
          </div>

          <div class="modal-footer hidden" id="echo-modal-footer-done">
            <button type="button" class="btn btn-secondary" id="echo-modal-done-btn">Done</button>
            <a
              id="echo-modal-console-link"
              class="btn btn-primary"
              href="${DEFAULT_FRONTEND_URL}"
              target="_blank"
              rel="noopener noreferrer"
            ></a>
          </div>
        </div>
      </div>
    `;

    const pillMark = shadow.getElementById("echo-pill-mark");
    const modalMark = shadow.getElementById("echo-modal-mark");
    if (pillMark) pillMark.innerHTML = UI_ICONS.echoMark;
    if (modalMark) modalMark.innerHTML = UI_ICONS.echoMark;

    const minBtn = shadow.getElementById("echo-modal-minimize-btn");
    if (minBtn) minBtn.innerHTML = UI_ICONS.minimize;

    const errIcon = shadow.getElementById("echo-modal-error-icon");
    if (errIcon) errIcon.innerHTML = UI_ICONS.alertTriangle;

    const okIcon = shadow.getElementById("echo-modal-success-icon");
    if (okIcon) okIcon.innerHTML = UI_ICONS.checkCircle;

    const discardBtn = shadow.getElementById("echo-modal-discard-btn");
    if (discardBtn) discardBtn.innerHTML = `${UI_ICONS.trash}<span>Discard</span>`;

    const submitBtn = shadow.getElementById("echo-modal-submit-btn");
    if (submitBtn) submitBtn.innerHTML = `${UI_ICONS.send}<span>Submit Recording</span>`;

    const consoleLink = shadow.getElementById("echo-modal-console-link");
    if (consoleLink) consoleLink.innerHTML = `<span>Create Workflow in Echo</span>${UI_ICONS.externalLink}`;

    // Wire toolbar controls
    shadow.getElementById("echo-overlay-toggle-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      if (this.currentState?.status === "recording") {
        this.callbacks.onPause();
      } else {
        this.callbacks.onResume();
      }
    });

    shadow.getElementById("echo-overlay-stop-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this.callbacks.onStop();
    });
    shadow.getElementById("echo-overlay-extract-btn")?.addEventListener("click", () => this.callbacks.onExtract?.());

    shadow.getElementById("echo-overlay-restore-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this.minimized = false;
      this.updateView();
    });

    // Wire modal controls
    shadow.getElementById("echo-modal-minimize-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this.minimized = true;
      this.updateView();
    });

    const nameInput = shadow.getElementById("echo-modal-name-input") as HTMLInputElement | null;
    if (nameInput) {
      for (const evtType of ["keydown", "keyup", "keypress", "input"]) {
        nameInput.addEventListener(evtType, (e) => e.stopPropagation());
      }
      nameInput.addEventListener("change", () => {
        this.callbacks.onRename(nameInput.value);
      });
    }

    const confirmCheckbox = shadow.getElementById(
      "echo-modal-confirm-checkbox"
    ) as HTMLInputElement | null;
    confirmCheckbox?.addEventListener("change", () => {
      this.confirmedChecked = confirmCheckbox.checked;
      this.syncSubmitButtonState();
    });

    shadow.getElementById("echo-modal-discard-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this.confirmedChecked = false;
      this.callbacks.onDiscard();
    });

    shadow.getElementById("echo-modal-done-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this.confirmedChecked = false;
      this.callbacks.onDiscard();
    });

    shadow.getElementById("echo-modal-submit-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      const title = nameInput?.value || this.currentState?.recordingName || "Product Catalog Recording";
      this.callbacks.onSubmit(title, this.confirmedChecked);
    });

    shadow.getElementById("echo-review-modal-backdrop")?.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this.currentState?.status !== "processing") {
        e.stopPropagation();
        this.minimized = true;
        this.updateView();
      }
    });

    document.documentElement.appendChild(host);
    this.host = host;
    this.shadow = shadow;

    if (!this.storageListenerAttached && typeof chrome !== "undefined" && chrome.storage?.onChanged) {
      chrome.storage.onChanged.addListener((changes, areaName) => {
        if (areaName === "local" && THEME_STORAGE_KEY in changes) {
          void this.syncTheme();
        }
      });
      this.storageListenerAttached = true;
    }

    if (this.timerHandle === null) {
      this.timerHandle = window.setInterval(() => this.updateTimerOnly(), 1000);
    }
  }

  private updateTimerOnly(): void {
    if (!this.shadow || !this.currentState) return;
    const timerEl = this.shadow.getElementById("echo-overlay-timer");
    if (timerEl) {
      timerEl.textContent = formatDuration(computeLiveDurationMs(this.currentState));
    }
  }

  private syncSubmitButtonState(): void {
    if (!this.shadow || !this.currentState) return;
    const submitBtn = this.shadow.getElementById("echo-modal-submit-btn") as HTMLButtonElement | null;
    if (!submitBtn) return;
    const isProcessing = this.currentState.status === "processing";
    submitBtn.disabled = !this.confirmedChecked || isProcessing;
    submitBtn.innerHTML = isProcessing
      ? "<span>Submitting...</span>"
      : `${UI_ICONS.send}<span>Submit Recording</span>`;
  }

  private updateView(): void {
    if (!this.shadow || !this.currentState) return;
    const state = this.currentState;
    const isActiveCapture =
      state.status === "recording" || state.status === "paused";
    const showModal = !isActiveCapture && !this.minimized;

    const pillAnchor = this.shadow.getElementById("echo-pill-anchor");
    const modalBackdrop = this.shadow.getElementById("echo-review-modal-backdrop");
    pillAnchor?.classList.toggle("hidden", showModal);
    modalBackdrop?.classList.toggle("hidden", !showModal);

    // Update pill/toolbar state (used for active recording/paused OR minimized review)
    const dot = this.shadow.getElementById("echo-overlay-dot");
    const label = this.shadow.getElementById("echo-overlay-label");
    const count = this.shadow.getElementById("echo-overlay-count");
    const toggleBtn = this.shadow.getElementById("echo-overlay-toggle-btn");
    const stopBtn = this.shadow.getElementById("echo-overlay-stop-btn");
    this.shadow.getElementById("echo-overlay-extract-btn")?.classList.toggle("hidden", state.status !== "recording");
    const restoreBtn = this.shadow.getElementById("echo-overlay-restore-btn");

    if (count) {
      const n = state.events.length;
      count.textContent = `${n} ${n === 1 ? "event" : "events"}`;
    }
    this.updateTimerOnly();

    if (isActiveCapture) {
      const isRecording = state.status === "recording";
      if (dot) dot.className = isRecording ? "status-dot" : "status-dot paused";
      if (label) label.textContent = isRecording ? "REC" : "PAUSED";
      toggleBtn?.classList.remove("hidden");
      stopBtn?.classList.remove("hidden");
      restoreBtn?.classList.add("hidden");
      if (toggleBtn) {
        toggleBtn.innerHTML = isRecording
          ? `${UI_ICONS.pause}<span>Pause</span>`
          : `${UI_ICONS.play}<span>Resume</span>`;
      }
      if (stopBtn) {
        stopBtn.innerHTML = `${UI_ICONS.stop}<span>Stop</span>`;
      }
      return;
    }

    // Minimized review pill
    if (this.minimized) {
      if (dot) dot.className = "status-dot review";
      if (label) label.textContent = state.submittedRecordingId ? "SAVED" : "REVIEW";
      toggleBtn?.classList.add("hidden");
      stopBtn?.classList.add("hidden");
      restoreBtn?.classList.remove("hidden");
      return;
    }

    // Expanded Review & Submit Modal
    const modalEventsCount = this.shadow.getElementById("echo-modal-events-count");
    const modalDuration = this.shadow.getElementById("echo-modal-duration");
    const modalOrigin = this.shadow.getElementById("echo-modal-origin");
    const modalTitle = this.shadow.getElementById("echo-modal-title");
    const modalSubtitle = this.shadow.getElementById("echo-modal-subtitle");
    const errBanner = this.shadow.getElementById("echo-modal-error");
    const errText = this.shadow.getElementById("echo-modal-error-text");
    const okBanner = this.shadow.getElementById("echo-modal-success");
    const savedIdEl = this.shadow.getElementById("echo-modal-saved-id");
    const reviewFields = this.shadow.getElementById("echo-modal-review-fields");
    const footerReview = this.shadow.getElementById("echo-modal-footer-review");
    const footerDone = this.shadow.getElementById("echo-modal-footer-done");
    const consoleLink = this.shadow.getElementById("echo-modal-console-link") as HTMLAnchorElement | null;
    const nameInput = this.shadow.getElementById("echo-modal-name-input") as HTMLInputElement | null;
    const confirmCheckbox = this.shadow.getElementById(
      "echo-modal-confirm-checkbox"
    ) as HTMLInputElement | null;

    if (modalEventsCount) modalEventsCount.textContent = String(state.events.length);
    if (modalDuration) modalDuration.textContent = formatDuration(computeLiveDurationMs(state));
    if (modalOrigin) modalOrigin.textContent = state.authorizedOrigin || "localhost:8080";

    if (nameInput && this.shadow.activeElement !== nameInput && nameInput.value !== state.recordingName) {
      nameInput.value = state.recordingName;
    }
    if (confirmCheckbox) {
      confirmCheckbox.checked = this.confirmedChecked;
    }

    if (state.status === "error" && state.errorMessage) {
      errBanner?.classList.remove("hidden");
      if (errText) errText.textContent = state.errorMessage;
    } else {
      errBanner?.classList.add("hidden");
    }

    if (state.submittedRecordingId) {
      if (modalTitle) modalTitle.textContent = "Recording Submitted";
      if (modalSubtitle) modalSubtitle.textContent = "Stored and validated in the local Echo repository.";
      okBanner?.classList.remove("hidden");
      if (savedIdEl) savedIdEl.textContent = state.submittedRecordingId;
      reviewFields?.classList.add("hidden");
      footerReview?.classList.add("hidden");
      footerDone?.classList.remove("hidden");
      if (consoleLink) {
        consoleLink.href = `${DEFAULT_FRONTEND_URL}/recordings/${encodeURIComponent(state.submittedRecordingId)}`;
      }
    } else {
      if (modalTitle) modalTitle.textContent = "Review & Submit Recording";
      if (modalSubtitle) {
        modalSubtitle.textContent =
          "Verify sanitized events before sending to the local Echo backend.";
      }
      okBanner?.classList.add("hidden");
      reviewFields?.classList.remove("hidden");
      footerReview?.classList.remove("hidden");
      footerDone?.classList.add("hidden");
      this.renderModalEventsList(state);
      this.syncSubmitButtonState();
    }
  }

  private renderModalEventsList(state: RecordingSessionState): void {
    const listEl = this.shadow?.getElementById("echo-modal-events-list");
    if (!listEl) return;
    listEl.innerHTML = "";

    for (const evt of state.events) {
      const summary = summarizeBrowserEvent(evt);
      const row = document.createElement("div");
      row.className = "timeline-row";

      const seq = document.createElement("span");
      seq.className = "seq mono";
      seq.textContent = String(evt.sequence_number).padStart(2, "0");

      const iconBox = document.createElement("span");
      iconBox.className = `evt-icon ${summary.tone}`;
      iconBox.innerHTML = EVENT_TYPE_ICONS[evt.type] || EVENT_TYPE_ICONS.click;

      const textWrap = document.createElement("div");
      textWrap.className = "evt-text";

      const title = document.createElement("div");
      title.className = "evt-title";
      title.textContent = summary.title;
      textWrap.appendChild(title);

      if (summary.subtitle) {
        const sub = document.createElement("div");
        sub.className = "evt-sub mono";
        sub.textContent = summary.subtitle;
        textWrap.appendChild(sub);
      }

      row.appendChild(seq);
      row.appendChild(iconBox);
      row.appendChild(textWrap);
      listEl.appendChild(row);
    }
  }

  unmount(): void {
    if (this.timerHandle !== null) {
      window.clearInterval(this.timerHandle);
      this.timerHandle = null;
    }
    if (this.host) {
      this.host.remove();
      this.host = null;
      this.shadow = null;
    }
  }
}
