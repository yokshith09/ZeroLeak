const statusEl = document.getElementById("status");
const modeEl = document.getElementById("mode");
const portEl = document.getElementById("port");
const tokenEl = document.getElementById("token");

function checkHealth() {
  chrome.runtime.sendMessage({ type: "zl_health" }, (resp) => {
    if (resp && resp.ok) {
      const full = resp.data.model_state === "ready";
      statusEl.className = "status " + (full ? "ok" : "warn");
      statusEl.textContent = full
        ? "FULL: Local AI + Rules ready"
        : `REDUCED: ${resp.data.model_state}`;
    } else {
      statusEl.className = "status warn";
      statusEl.textContent = "Offline: start zeroleak.service";
    }
  });
}

chrome.storage.local.get({ port: 8765, mode: "BALANCED", token: "" }, (cfg) => {
  portEl.value = cfg.port;
  modeEl.value = cfg.mode;
  tokenEl.value = cfg.token;
  checkHealth();
});

document.getElementById("saveBtn").onclick = () => {
  chrome.storage.local.set(
    { port: Number(portEl.value) || 8765, mode: modeEl.value, token: tokenEl.value.trim() },
    () => {
      statusEl.className = "status ok";
      statusEl.textContent = "Saved.";
      setTimeout(checkHealth, 300);
    }
  );
};

document.getElementById("shredBtn").onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab) return;
  chrome.runtime.sendMessage({ type: "zl_shred_tab", tabId: tab.id }, (resp) => {
    statusEl.textContent = resp && resp.ok ? "Tab session shredded." : "Shred failed.";
  });
};

document.getElementById("openUiBtn").onclick = () => {
  const p = Number(portEl.value) || 8765;
  chrome.tabs.create({ url: `http://127.0.0.1:${p}/` });
};
