(() => {
  if (window.__zeroleakLoaded) return;
  window.__zeroleakLoaded = true;

  function showToast(level, message) {
    const existing = document.getElementById("zeroleak-toast");
    if (existing) existing.remove();
    const el = document.createElement("div");
    el.id = "zeroleak-toast";
    el.setAttribute("role", "status");
    el.textContent = message;
    Object.assign(el.style, {
      position: "fixed",
      bottom: "18px",
      right: "18px",
      zIndex: "2147483647",
      maxWidth: "380px",
      padding: "10px 14px",
      borderRadius: "8px",
      fontFamily: "system-ui, sans-serif",
      fontSize: "13px",
      fontWeight: "600",
      boxShadow: "0 6px 20px rgba(0,0,0,0.22)",
      background: level === "full" ? "#065f46" : "#92400e",
      color: "#ffffff"
    });
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 5500);
  }

  function replaceActiveSelection(newText) {
    const active = document.activeElement;
    if (active && (active.tagName === "TEXTAREA" || (active.tagName === "INPUT" && active.type === "text"))) {
      const start = active.selectionStart;
      const end = active.selectionEnd;
      if (typeof start === "number" && typeof end === "number" && end > start) {
        active.setRangeText(newText, start, end, "end");
        active.dispatchEvent(new Event("input", { bubbles: true }));
        return true;
      }
    }
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && active && active.isContentEditable) {
      document.execCommand("insertText", false, newText);
      return true;
    }
    return false;
  }

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.type === "zl_toast") {
      showToast(msg.level, msg.message);
    } else if (msg.type === "zl_replace_or_copy") {
      const replaced = replaceActiveSelection(msg.text);
      if (replaced) {
        showToast(msg.level, msg.message + " (replaced in place)");
      } else if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(msg.text).then(
          () => showToast(msg.level, msg.message + " (copied to clipboard)"),
          () => showToast("warn", msg.message + " (could not copy automatically)")
        );
      } else {
        showToast(msg.level, msg.message);
      }
    }
  });
})();
