"""Dark-glass Chat & Activity Dashboard HTML/CSS/JS UI with history deletion and direct chat."""

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; -webkit-font-smoothing: antialiased; }
  html, body {
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100%;
    background: transparent;
    font-family: "Segoe UI Variable", "Segoe UI", -apple-system, sans-serif;
    color: #F8FAFC;
    overflow: hidden;
  }

  .shell {
    width: 100%;
    height: 100%;
    border-radius: 22px;
    background: linear-gradient(180deg, rgba(14, 18, 30, 0.98) 0%, rgba(8, 10, 18, 0.99) 100%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  .header {
    padding: 14px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    cursor: grab;
  }
  .header:active { cursor: grabbing; }

  .brand { display: flex; align-items: center; gap: 10px; }
  .orb {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: conic-gradient(from 0deg, #38BDF8, #A855F7, #F472B6, #FBBF24, #38BDF8);
  }
  h1 { margin: 0; font-size: 16px; font-weight: 600; letter-spacing: -0.015em; }

  .toolbar {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .search {
    width: 195px;
    height: 32px;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,0.14);
    background: rgba(255,255,255,0.06);
    color: #F8FAFC;
    font-family: inherit;
    font-size: 12.5px;
    padding: 0 10px;
    outline: none;
  }
  .search:focus { border-color: #38BDF8; }

  .btn {
    height: 32px;
    padding: 0 12px;
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,0.14);
    background: rgba(255,255,255,0.06);
    color: #E2E8F0;
    font-family: inherit;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .btn:hover { background: rgba(255,255,255,0.14); }
  .btn-accent {
    background: rgba(56, 189, 248, 0.16);
    border-color: rgba(56, 189, 248, 0.42);
    color: #BAE6FD;
  }
  .btn-accent:hover { background: rgba(56, 189, 248, 0.28); }
  .btn-danger { color: #FCA5A5; border-color: rgba(248, 113, 113, 0.34); }
  .btn-danger:hover { background: rgba(239, 68, 68, 0.22); }

  .close-x {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    border: 1px solid rgba(255,255,255,0.12);
    background: rgba(255,255,255,0.06);
    color: #CBD5E1;
    cursor: pointer;
    font-size: 15px;
  }
  .close-x:hover { background: rgba(255,255,255,0.16); color: #fff; }

  .timeline {
    flex: 1;
    overflow-y: auto;
    padding: 16px 20px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .timeline::-webkit-scrollbar { width: 6px; }
  .timeline::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.16); border-radius: 6px; }

  .empty {
    margin: auto;
    text-align: center;
    color: #64748B;
    font-size: 14px;
    line-height: 1.5;
  }

  .entry {
    background: rgba(255, 255, 255, 0.045);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 18px;
    padding: 14px 16px;
    display: flex;
    gap: 16px;
    align-items: flex-start;
  }

  .entry-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 8px; }

  .meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 11.5px;
    color: #94A3B8;
  }
  .meta-left {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .del-btn {
    padding: 2px 8px;
    border-radius: 8px;
    border: 1px solid rgba(248, 113, 113, 0.25);
    background: rgba(239, 68, 68, 0.09);
    color: #FCA5A5;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    opacity: 0.78;
    transition: opacity 120ms ease, background 120ms ease;
  }
  .del-btn:hover { opacity: 1; background: rgba(239, 68, 68, 0.26); }

  .badge {
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(56, 189, 248, 0.16);
    border: 1px solid rgba(56, 189, 248, 0.35);
    color: #7DD3FC;
    font-weight: 600;
    font-size: 11px;
  }
  .badge.meeting {
    background: rgba(129, 140, 248, 0.2);
    border-color: rgba(129, 140, 248, 0.4);
    color: #C7D2FE;
  }
  .badge.provider {
    background: rgba(52, 211, 153, 0.14);
    border-color: rgba(52, 211, 153, 0.32);
    color: #6EE7B7;
  }

  .prompt-text {
    font-size: 13.5px;
    font-weight: 600;
    color: #F8FAFC;
    user-select: text;
  }
  .reply-text {
    font-size: 13px;
    line-height: 1.45;
    color: #CBD5E1;
    user-select: text;
    white-space: pre-wrap;
  }

  .actions-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .act-chip {
    padding: 2px 8px;
    border-radius: 8px;
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.1);
    font-size: 11px;
    color: #94A3B8;
    font-family: Consolas, monospace;
  }

  .thumb-wrap {
    width: 196px;
    flex-shrink: 0;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid rgba(255,255,255,0.14);
    background: #020617;
    cursor: zoom-in;
    transition: transform 150ms ease, border-color 150ms ease;
  }
  .thumb-wrap:hover { transform: scale(1.02); border-color: #38BDF8; }
  .thumb-wrap img { width: 100%; display: block; object-fit: cover; }

  /* Chat composer footer */
  .composer-wrap {
    padding: 12px 18px 15px;
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    background: rgba(10, 14, 24, 0.92);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .composer-status {
    display: none;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    color: #7DD3FC;
    padding-left: 4px;
  }
  .status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #38BDF8;
    box-shadow: 0 0 8px rgba(56, 189, 248, 0.9);
  }
  .composer {
    display: flex;
    align-items: center;
    gap: 10px;
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 14px;
    padding: 5px 7px 5px 14px;
  }
  .composer:focus-within {
    border-color: rgba(56, 189, 248, 0.75);
    background: rgba(255, 255, 255, 0.09);
  }
  #chatInput {
    flex: 1;
    border: none;
    outline: none;
    background: transparent;
    color: #F8FAFC;
    font-family: inherit;
    font-size: 13.5px;
    height: 32px;
  }
  #chatInput::placeholder { color: #64748B; }
  .send-btn {
    height: 32px;
    padding: 0 16px;
    border-radius: 10px;
    border: none;
    background: linear-gradient(135deg, #38BDF8 0%, #818CF8 100%);
    color: #06101F;
    font-family: inherit;
    font-size: 12.5px;
    font-weight: 700;
    cursor: pointer;
  }
  .send-btn:hover { filter: brightness(1.08); }
  .send-btn:disabled { opacity: 0.5; cursor: not-allowed; }

  /* Lightbox modal for inspecting full screenshot */
  .lightbox {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(3, 6, 14, 0.9);
    align-items: center;
    justify-content: center;
    padding: 24px;
    z-index: 99;
    cursor: zoom-out;
  }
  .lightbox img {
    max-width: 100%;
    max-height: 100%;
    border-radius: 14px;
    border: 1px solid rgba(255,255,255,0.22);
    box-shadow: 0 24px 60px rgba(0,0,0,0.8);
  }
</style>
</head>
<body>
<div class="shell">
  <div class="header" id="dragHeader">
    <div class="brand">
      <div class="orb"></div>
      <h1 id="dashTitle">Veil Chat &amp; Activity</h1>
    </div>
    <div class="toolbar">
      <input class="search" id="searchBox" type="text" placeholder="Filter history…" />
      <button class="btn btn-accent" id="btnNewChat" title="Reset session memory & start a fresh chat">New Chat</button>
      <button class="btn" id="btnRefresh">Refresh</button>
      <button class="btn btn-danger" id="btnClear" title="Delete all saved history">Clear All</button>
      <button class="close-x" id="btnClose">×</button>
    </div>
  </div>
  <div class="timeline" id="timeline"></div>
  <div class="composer-wrap">
    <div class="composer-status" id="composerStatus">
      <span class="status-dot"></span>
      <span id="composerStatusText">Working on it…</span>
    </div>
    <div class="composer">
      <input id="chatInput" type="text" placeholder="Start a new communication or give a task…" />
      <button class="send-btn" id="btnSend">Send</button>
    </div>
  </div>
</div>

<div class="lightbox" id="lightbox"><img id="lightboxImg" alt="Captured screen" /></div>

<script src="qrc:///qtwebchannel/qwebchannel.js"></script>
<script>
let bridge = null;
let allEntries = [];
let agentName = "Veil";

function esc(s) {
  return (s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function setAgentName(name) {
  agentName = (name || "Veil").trim() || "Veil";
  document.getElementById("dashTitle").textContent = `${agentName} Chat & Activity`;
  document.getElementById("chatInput").placeholder = `Chat with ${agentName} or assign a desktop task…`;
}

function setBusy(busy, statusText) {
  const st = document.getElementById("composerStatus");
  const txt = document.getElementById("composerStatusText");
  const btn = document.getElementById("btnSend");
  st.style.display = busy ? "flex" : "none";
  if (statusText) txt.textContent = statusText;
  btn.disabled = !!busy;
}

function focusComposer() {
  document.getElementById("chatInput").focus();
}

function render(entries) {
  allEntries = entries || [];
  const q = document.getElementById("searchBox").value.trim().toLowerCase();
  const filtered = q
    ? allEntries.filter(e =>
        (e.prompt || "").toLowerCase().includes(q) ||
        (e.reply || "").toLowerCase().includes(q) ||
        (e.provider || "").toLowerCase().includes(q))
    : allEntries;

  const box = document.getElementById("timeline");
  box.innerHTML = "";
  if (!filtered.length) {
    box.innerHTML = `<div class="empty">No history yet.<br/>Type below to start a new chat or delete/reset anytime.</div>`;
    return;
  }

  for (const item of filtered) {
    const card = document.createElement("div");
    card.className = "entry";

    const main = document.createElement("div");
    main.className = "entry-main";

    const srcLow = (item.source || "").toLowerCase();
    const srcCls = srcLow.includes("meeting") ? "badge meeting" : "badge";
    const acts = (item.actions || []).map(a => `<span class="act-chip">${esc(a)}</span>`).join("");

    main.innerHTML = `
      <div class="meta">
        <div class="meta-left">
          <span class="${srcCls}">${esc(item.source)}</span>
          <span class="badge provider">${esc(item.provider)}</span>
          <span>${esc(item.timestamp)}</span>
        </div>
        <button class="del-btn" data-id="${esc(item.id)}" title="Delete this item">Delete</button>
      </div>
      <div class="prompt-text">${esc(item.prompt)}</div>
      ${acts ? `<div class="actions-row">${acts}</div>` : ""}
      <div class="reply-text">${esc(item.reply)}</div>
    `;
    main.querySelector(".del-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      if (bridge) bridge.on_delete_entry(item.id);
    });
    card.appendChild(main);

    if (item.screenshot_b64) {
      const tw = document.createElement("div");
      tw.className = "thumb-wrap";
      const img = document.createElement("img");
      img.src = "data:image/jpeg;base64," + item.screenshot_b64;
      tw.appendChild(img);
      tw.addEventListener("click", () => {
        document.getElementById("lightboxImg").src = img.src;
        document.getElementById("lightbox").style.display = "flex";
      });
      card.appendChild(tw);
    }

    box.appendChild(card);
  }
  box.scrollTop = box.scrollHeight;
}

function sendChat() {
  const inp = document.getElementById("chatInput");
  const val = inp.value.trim();
  if (!val || !bridge) return;
  inp.value = "";
  setBusy(true, `Sending to ${agentName}…`);
  bridge.on_send_message(val);
}

document.getElementById("lightbox").addEventListener("click", () => {
  document.getElementById("lightbox").style.display = "none";
});
document.getElementById("searchBox").addEventListener("input", () => render(allEntries));
document.getElementById("btnNewChat").addEventListener("click", () => bridge && bridge.on_new_chat());
document.getElementById("btnRefresh").addEventListener("click", () => bridge && bridge.on_refresh());
document.getElementById("btnClear").addEventListener("click", () => bridge && bridge.on_clear());
document.getElementById("btnClose").addEventListener("click", () => bridge && bridge.on_close());
document.getElementById("btnSend").addEventListener("click", sendChat);
document.getElementById("chatInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendChat();
});

let dragging = false, lx = 0, ly = 0;
document.getElementById("dragHeader").addEventListener("mousedown", (e) => {
  if (e.target.closest("button") || e.target.closest("input")) return;
  dragging = true; lx = e.screenX; ly = e.screenY;
});
window.addEventListener("mousemove", (e) => {
  if (!dragging || !bridge) return;
  const dx = e.screenX - lx, dy = e.screenY - ly;
  lx = e.screenX; ly = e.screenY;
  if (dx || dy) bridge.on_drag(dx, dy);
});
window.addEventListener("mouseup", () => { dragging = false; });

new QWebChannel(qt.webChannelTransport, (channel) => {
  bridge = channel.objects.dashBridge;
  bridge.on_ready();
});
</script>
</body>
</html>
"""
