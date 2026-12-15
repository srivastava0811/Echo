import { ChromeStateStorage } from "../storage/state-store";
import type { ExtensionMessage, RecordingSessionState } from "../types/recording";
import { isAuthorizedOrigin } from "../utils/url-authorization";
import { RecordingStateManager } from "./state-manager";

const storage = new ChromeStateStorage();
const manager = new RecordingStateManager(storage);

async function updateActionBadge(state: RecordingSessionState): Promise<void> {
  if (state.status === "recording") {
    await chrome.action.setBadgeText({ text: "REC" });
    await chrome.action.setBadgeBackgroundColor({ color: "#EF4444" });
  } else if (state.status === "paused") {
    await chrome.action.setBadgeText({ text: "PAU" });
    await chrome.action.setBadgeBackgroundColor({ color: "#F59E0B" });
  } else if (state.status === "completed" && !state.submittedRecordingId) {
    await chrome.action.setBadgeText({ text: "REV" });
    await chrome.action.setBadgeBackgroundColor({ color: "#7C3AED" });
  } else {
    await chrome.action.setBadgeText({ text: "" });
  }
}

async function sendStateToTab(
  tabId: number,
  state: RecordingSessionState,
  tabAuthorized: boolean
): Promise<boolean> {
  const payload: ExtensionMessage = {
    type: "STATE_UPDATED",
    state,
    tabAuthorized,
  };

  try {
    await chrome.tabs.sendMessage(tabId, payload);
    return true;
  } catch {
    // Tab may have been open before extension install/reload or lacked content.js.
    try {
      const tab = await chrome.tabs.get(tabId);
      if (
        !isAuthorizedOrigin(tab.url, undefined, { incognito: tab.incognito })
      ) {
        return false;
      }
      await chrome.scripting.executeScript({
        target: { tabId },
        files: ["content.js"],
      });
      await chrome.tabs.sendMessage(tabId, payload);
      return true;
    } catch {
      return false;
    }
  }
}

async function broadcastState(state: RecordingSessionState): Promise<boolean> {
  await updateActionBadge(state);
  let deliveredToTab = false;
  if (state.authorizedTabId !== null) {
    deliveredToTab = await sendStateToTab(state.authorizedTabId, state, true);
  }

  try {
    await chrome.runtime.sendMessage({
      type: "STATE_UPDATED",
      state,
    } satisfies ExtensionMessage);
  } catch {
    // Popup may be closed.
  }

  return deliveredToTab;
}

async function openFallbackReviewWindow(): Promise<void> {
  try {
    await chrome.windows.create({
      url: chrome.runtime.getURL("popup.html"),
      type: "popup",
      width: 420,
      height: 580,
      focused: true,
    });
  } catch {
    // Ignore if browser cannot create popup window.
  }
}

async function injectContentScriptIntoOpenAuthorizedTabs(): Promise<void> {
  try {
    const tabs = await chrome.tabs.query({
      url: ["http://localhost/*", "http://127.0.0.1/*", "https://huggingface.co/*", "https://news.ycombinator.com/*", "https://finance.yahoo.com/*"],
    });
    for (const tab of tabs) {
      if (tab.id !== undefined && isAuthorizedOrigin(tab.url, undefined, { incognito: tab.incognito })) {
        try {
          await chrome.scripting.executeScript({
            target: { tabId: tab.id },
            files: ["content.js"],
          });
        } catch {
          // Ignore tabs that restrict scripting.
        }
      }
    }
  } catch {
    // Ignore query failures.
  }
}

async function handleMessage(
  message: ExtensionMessage,
  sender: chrome.runtime.MessageSender
): Promise<RecordingSessionState | { error: string }> {
  try {
    switch (message.type) {
      case "GET_STATE": {
        const state = await manager.getState();
        if (sender.tab?.id !== undefined) {
          const isAuth =
            state.authorizedTabId === sender.tab.id &&
            isAuthorizedOrigin(sender.tab.url, undefined, {
              incognito: sender.tab.incognito,
            });
          return {
            ...state,
            // Signal to unrelated tabs that they are not the active recording tab
            authorizedTabId: isAuth ? state.authorizedTabId : null,
          };
        }
        return state;
      }

      case "START_RECORDING": {
        let targetTabId = message.tabId;
        let targetUrl = message.url;
        let incognito = false;

        if (targetTabId === undefined || !targetUrl) {
          const [activeTab] = await chrome.tabs.query({
            active: true,
            currentWindow: true,
          });
          if (!activeTab?.id || !activeTab.url) {
            return { error: "No active browser tab found." };
          }
          targetTabId = activeTab.id;
          targetUrl = activeTab.url;
          incognito = activeTab.incognito;
        }

        const next = await manager.startRecording({
          tabId: targetTabId,
          url: targetUrl,
          incognito,
          name: message.name,
        });
        await broadcastState(next);
        return next;
      }

      case "PAUSE_RECORDING": {
        const next = await manager.pauseRecording();
        await broadcastState(next);
        return next;
      }

      case "RESUME_RECORDING": {
        const next = await manager.resumeRecording();
        await broadcastState(next);
        return next;
      }

      case "STOP_RECORDING": {
        const next = await manager.stopRecording();
        const delivered = await broadcastState(next);
        if (!delivered) {
          await openFallbackReviewWindow();
        } else if (next.authorizedTabId !== null) {
          try {
            await chrome.tabs.update(next.authorizedTabId, { active: true });
          } catch {
            // Tab may already be active.
          }
        }
        return next;
      }

      case "CANCEL_RECORDING": {
        const prev = await manager.getState();
        const next = await manager.cancelRecording();
        await updateActionBadge(next);
        if (prev.authorizedTabId !== null) {
          await sendStateToTab(prev.authorizedTabId, next, false);
        }
        return next;
      }

      case "CLEAR_RECORDING": {
        const prev = await manager.getState();
        const next = await manager.clearRecording();
        await broadcastState(next);
        if (prev.authorizedTabId !== null) {
          await sendStateToTab(prev.authorizedTabId, next, false);
        }
        return next;
      }

      case "RENAME_RECORDING": {
        const next = await manager.renameRecording(message.name);
        await broadcastState(next);
        return next;
      }

      case "RECORD_EVENT": {
        if (sender.tab?.incognito) {
          return await manager.getState();
        }
        const next = await manager.recordEvent(sender.tab?.id, message.event);
        await broadcastState(next);
        return next;
      }

      case "SUBMIT_RECORDING": {
        const next = await manager.submitRecording({
          name: message.name,
          description: message.description,
          userConfirmed: message.userConfirmed,
        });
        await broadcastState(next);
        return next;
      }

      default:
        return await manager.getState();
    }
  } catch (err) {
    return {
      error: err instanceof Error ? err.message : "Unexpected extension error.",
    };
  }
}

chrome.runtime.onInstalled.addListener(async () => {
  const state = await manager.getState();
  await updateActionBadge(state);
  await injectContentScriptIntoOpenAuthorizedTabs();
});

chrome.runtime.onStartup.addListener(async () => {
  const state = await manager.getState();
  await updateActionBadge(state);
});

chrome.tabs.onUpdated.addListener(async (tabId, changeInfo, tab) => {
  if (changeInfo.url || changeInfo.status === "complete") {
    const updated = await manager.handleTabNavigation(tabId, tab.url, tab.title);
    if (updated) {
      await broadcastState(updated);
    }
  }
});

chrome.runtime.onMessage.addListener((message: ExtensionMessage, sender, sendResponse) => {
  handleMessage(message, sender).then(sendResponse);
  return true;
});
