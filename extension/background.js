const DEFAULT_PORT = 8765;
const DEFAULT_MODE = "BALANCED";

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "zeroleak-mask",
    title: "ZeroLeak: Mask selection",
    contexts: ["selection", "editable"]
  });
  chrome.contextMenus.create({
    id: "zeroleak-restore",
    title: "ZeroLeak: Restore selection",
    contexts: ["selection", "editable"]
  });
});

async function getConfig() {
  const cfg = await chrome.storage.local.get({ port: DEFAULT_PORT, mode: DEFAULT_MODE, token: "" });
  return cfg;
}

async function callLocal(path, body, cfg) {
  const res = await fetch(`http://127.0.0.1:${cfg.port}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${cfg.token}`
    },
    body: JSON.stringify(body)
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

async function sendBanner(tabId, level, message) {
  await chrome.scripting.executeScript({
    target: { tabId },
    files: ["content.js"]
  });
  await chrome.tabs.sendMessage(tabId, { type: "zl_toast", level, message });
}

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (!tab || !tab.id) return;
  const cfg = await getConfig();
  if (!cfg.token) {
    await sendBanner(tab.id, "warn", "ZeroLeak: Open the extension popup and paste your local service token first.");
    return;
  }
  const sessionId = `tab-${tab.id}`;
  const selected = info.selectionText || "";
  if (!selected.trim()) {
    await sendBanner(tab.id, "warn", "ZeroLeak: Select some text first.");
    return;
  }

  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
    if (info.menuItemId === "zeroleak-mask") {
      const resp = await callLocal("/v1/protect", {
        text: selected,
        mode: cfg.mode,
        session_id: sessionId,
        surface: "extension"
      }, cfg);
      const isFull = resp.protection_level === "full";
      chrome.action.setBadgeText({ tabId: tab.id, text: isFull ? "OK" : "!" });
      chrome.action.setBadgeBackgroundColor({ tabId: tab.id, color: isFull ? "#0f766e" : "#d97706" });
      await chrome.tabs.sendMessage(tab.id, {
        type: "zl_replace_or_copy",
        text: resp.masked,
        level: isFull ? "full" : "warn",
        message: isFull
          ? `ZeroLeak: Masked ${resp.report.masked} item(s) [FULL: AI + Rules].`
          : `ZeroLeak: Masked ${resp.report.masked} item(s) [REDUCED: Rules only — names may be missed].`
      });
    } else if (info.menuItemId === "zeroleak-restore") {
      const resp = await callLocal("/v1/restore", {
        text: selected,
        session_id: sessionId
      }, cfg);
      await chrome.tabs.sendMessage(tab.id, {
        type: "zl_replace_or_copy",
        text: resp.restored_text,
        level: "full",
        message: `ZeroLeak: Restored ${resp.restored} token(s) (unknown: ${resp.unknown_tokens.length}, missing: ${resp.missing_tokens.length}).`
      });
    }
  } catch (err) {
    chrome.action.setBadgeText({ tabId: tab.id, text: "ERR" });
    chrome.action.setBadgeBackgroundColor({ tabId: tab.id, color: "#b91c1c" });
    await sendBanner(tab.id, "warn", `ZeroLeak unreachable (${err.message}). Raw text was NOT sent.`);
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "zl_health") {
    getConfig().then(async (cfg) => {
      try {
        const res = await fetch(`http://127.0.0.1:${cfg.port}/v1/health`);
        sendResponse({ ok: res.ok, data: await res.json() });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    });
    return true;
  }
  if (msg.type === "zl_shred_tab") {
    getConfig().then(async (cfg) => {
      try {
        const data = await callLocal("/v1/shred", { session_id: `tab-${msg.tabId}` }, cfg);
        sendResponse({ ok: true, data });
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    });
    return true;
  }
});
