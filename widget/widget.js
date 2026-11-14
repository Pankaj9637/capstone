/**
 * College RAG Chatbot - Embeddable Visitor Widget
 * Production-ready Vanilla JavaScript with Shadow DOM isolation.
 * 
 * Embed syntax:
 * <script src="http://localhost:8000/widget.js" data-chatbot-url="http://localhost:8000" defer></script>
 */

(function () {
  "use strict";

  // Check if already initialized
  if (window.__COLLEGE_CHATBOT_LOADED__) return;
  window.__COLLEGE_CHATBOT_LOADED__ = true;

  // Capture script element immediately during evaluation
  const scriptElement = document.currentScript || (function() {
    const scripts = document.getElementsByTagName("script");
    for (let i = scripts.length - 1; i >= 0; i--) {
      if (scripts[i].src && (scripts[i].src.includes("widget.js") || scripts[i].hasAttribute("data-chatbot-url"))) {
        return scripts[i];
      }
    }
    return scripts[scripts.length - 1];
  })();

  function initWidget() {
    if (document.getElementById("college-rag-widget-host")) return;

    // Retrieve script configuration
    const rawApiUrl = (scriptElement && scriptElement.getAttribute("data-chatbot-url")) || "";
    let API_BASE = rawApiUrl;
    if (!API_BASE) {
      if (scriptElement && scriptElement.src && scriptElement.src.startsWith("http")) {
        try {
          const parsed = new URL(scriptElement.src);
          API_BASE = parsed.origin;
        } catch (_) {}
      }
      if (!API_BASE) {
        API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:8000" : window.location.origin;
      }
    }
    API_BASE = API_BASE.replace(/\/+$/, "");

    const BOT_TITLE = (scriptElement && scriptElement.getAttribute("data-title")) || "RT-MSSU Campus Assistant";
    const PRIMARY_COLOR = (scriptElement && scriptElement.getAttribute("data-primary-color")) || "#0f2b5c"; // RT-MSSU Navy
    const ACCENT_COLOR = (scriptElement && scriptElement.getAttribute("data-accent-color")) || "#2563eb";

    const STORAGE_KEYS = {
      VISITOR_ID: "college_rag_visitor_id",
      CONV_ID: "college_rag_conv_id"
    };

    // Helper: Simple Markdown Sanitizer and Renderer
    function renderMarkdown(text) {
      if (!text) return "";

      // 1. Escape HTML
      let html = text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");

      // 2. Code blocks (```lang\n...\n```)
      html = html.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, function (_, lang, code) {
        return `<pre class="chat-code-block"><code>${code.trim()}</code></pre>`;
      });

      // 3. Inline code
      html = html.replace(/`([^`]+)`/g, '<code class="chat-inline-code">$1</code>');

      // 4. Tables (| h1 | h2 |\n|---|---|\n| c1 | c2 |)
      const tableRegex = /((?:\|[^\n]+\|\r?\n)+)/g;
      html = html.replace(tableRegex, function (match) {
        const lines = match.trim().split("\n");
        if (lines.length < 2) return match;

        let tableHtml = '<div class="chat-table-wrapper"><table class="chat-table">';
        let isHeader = true;

        for (let i = 0; i < lines.length; i++) {
          const line = lines[i].trim();
          if (/^\|[-:\s|]+\|$/.test(line)) {
            isHeader = false;
            continue;
          }

          const cells = line.split("|").filter((_, idx, arr) => idx > 0 && idx < arr.length - 1);
          const tag = isHeader ? "th" : "td";

          tableHtml += "<tr>";
          for (const cell of cells) {
            tableHtml += `<${tag}>${cell.trim()}</${tag}>`;
          }
          tableHtml += "</tr>";
        }

        tableHtml += "</table></div>";
        return tableHtml;
      });

      // 5. Headings (###, ##, #)
      html = html.replace(/^### (.*$)/gim, '<h4 class="chat-h3">$1</h4>');
      html = html.replace(/^## (.*$)/gim, '<h3 class="chat-h2">$1</h3>');
      html = html.replace(/^# (.*$)/gim, '<h2 class="chat-h1">$1</h2>');

      // 6. Bold & Italics
      html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
      html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");

      // 7. Unordered lists (grouped cleanly without greedy capture across paragraphs)
      html = html.replace(/^\s*[-*]\s+(.*)$/gim, '<li class="chat-bullet">$1</li>');
      html = html.replace(/((?:<li class="chat-bullet">.*?<\/li>(?:\r?\n)?)+)/g, '<ul class="chat-ul">$1</ul>');

      // 8. Citations: Strip inline citation markers, Sources/References sections, and trailing document lists for clean visitor reading
      html = html.replace(/(?:\r?\n|<br\/>|\n)+\s*(?:sources|references|citations|bibliography)\s*:?[\s\S]*$/gi, '');
      html = html.replace(/(?:^|<br\/>|\n)\s*\[\d+\]\s+.*?$/gm, '');
      html = html.replace(/\[\^?[0-9,\s\^]+\]/g, '');
      html = html.replace(/\^[0-9]+/g, '');
      html = html.replace(/[ \t]{2,}/g, ' ');

      // 9. Safe Links [text](url)
      html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer" class="chat-link">$1</a>');

      // 10. Paragraph and newline preservation
      html = html.replace(/\r\n|\r|\n/g, '<br/>');
      html = html.replace(/<\/li><br\/>/g, '</li>');
      html = html.replace(/<\/ul><br\/>/g, '</ul>');
      html = html.replace(/<\/tr><br\/>/g, '</tr>');
      html = html.replace(/<\/table><\/div><br\/>/g, '</table></div>');
      html = html.replace(/<\/h[1-4]><br\/>/g, function (m) { return m.replace('<br/>', ''); });

      return html;
    }

    // Create Container & Attach Shadow DOM
    const host = document.createElement("div");
    host.id = "college-rag-widget-host";
    (document.body || document.documentElement).appendChild(host);
    const shadow = host.attachShadow({ mode: "open" });

    // Component Styles
    const style = document.createElement("style");
    style.textContent = `
      :host {
        --rag-primary: ${PRIMARY_COLOR};
        --rag-accent: ${ACCENT_COLOR};
      }

      * {
        box-sizing: border-box;
        margin: 0;
        padding: 0;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      }

      .widget-launcher {
        position: fixed;
        bottom: 24px;
        right: 24px;
        width: 62px;
        height: 62px;
        border-radius: 50%;
        background: var(--rag-primary, ${PRIMARY_COLOR});
        color: #ffffff;
        border: 2px solid rgba(255, 255, 255, 0.25);
        box-shadow: 0 4px 18px rgba(15, 43, 92, 0.45);
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        z-index: 2147483647;
        outline: none;
        animation: ragLauncherPulse 3s infinite;
      }

      @keyframes ragLauncherPulse {
        0% { box-shadow: 0 4px 18px rgba(15, 43, 92, 0.45), 0 0 0 0 rgba(37, 99, 235, 0.5); }
        70% { box-shadow: 0 4px 18px rgba(15, 43, 92, 0.45), 0 0 0 14px rgba(37, 99, 235, 0); }
        100% { box-shadow: 0 4px 18px rgba(15, 43, 92, 0.45), 0 0 0 0 rgba(37, 99, 235, 0); }
      }

      .widget-launcher:hover {
        transform: scale(1.08);
        box-shadow: 0 8px 24px rgba(15, 43, 92, 0.55);
      }

      .widget-launcher:focus-visible {
        box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.6);
      }

      .widget-callout-pill {
        position: fixed;
        bottom: 33px;
        right: 98px;
        background: #ffffff;
        color: #0f2b5c;
        padding: 9px 18px;
        border-radius: 9999px;
        font-size: 13px;
        font-weight: 700;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.14);
        border: 1.5px solid #cbd5e1;
        cursor: pointer;
        z-index: 2147483646;
        display: flex;
        align-items: center;
        gap: 8px;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        white-space: nowrap;
        user-select: none;
      }

      .widget-callout-pill:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 24px rgba(0, 0, 0, 0.2);
        border-color: #2563eb;
        color: #2563eb;
      }

      .widget-callout-pill.hidden {
        opacity: 0;
        pointer-events: none;
        transform: scale(0.9) translateX(10px);
      }

      .widget-panel {
        position: fixed;
        bottom: 96px;
        right: 24px;
        width: 400px;
        height: 620px;
        max-width: calc(100vw - 32px);
        max-height: calc(100vh - 120px);
        background: #ffffff;
        border-radius: 16px;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2), 0 1px 3px rgba(0, 0, 0, 0.1);
        display: flex;
        flex-direction: column;
        overflow: hidden;
        z-index: 2147483647;
        opacity: 0;
        transform: translateY(20px) scale(0.96);
        pointer-events: none;
        transition: opacity 0.2s ease, transform 0.2s ease;
        border: 1px solid #e5e7eb;
      }

      .widget-panel.open {
        opacity: 1;
        transform: translateY(0) scale(1);
        pointer-events: auto;
      }

      /* Header */
      .widget-header {
        background: var(--rag-primary, ${PRIMARY_COLOR});
        color: #ffffff;
        padding: 16px 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
      }

      .header-info {
        display: flex;
        align-items: center;
        gap: 12px;
      }

      .bot-avatar {
        width: 36px;
        height: 36px;
        border-radius: 50%;
        background: rgba(255, 255, 255, 0.2);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 18px;
      }

      .header-title {
        font-size: 16px;
        font-weight: 600;
        line-height: 1.2;
      }

      .header-status {
        font-size: 12px;
        color: #d1fae5;
        display: flex;
        align-items: center;
        gap: 6px;
        margin-top: 2px;
      }

      .status-dot {
        width: 8px;
        height: 8px;
        background: #10b981;
        border-radius: 50%;
        display: inline-block;
      }

      .header-actions {
        display: flex;
        align-items: center;
        gap: 8px;
      }

      .header-btn {
        background: transparent;
        border: none;
        color: rgba(255, 255, 255, 0.8);
        cursor: pointer;
        width: 28px;
        height: 28px;
        border-radius: 6px;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: background 0.15s ease, color 0.15s ease;
      }

      .header-btn:hover {
        background: rgba(255, 255, 255, 0.2);
        color: #ffffff;
      }

      /* Message list */
      .chat-messages {
        flex: 1;
        padding: 16px;
        overflow-y: auto;
        display: flex;
        flex-direction: column;
        gap: 14px;
        background: #f9fafb;
      }

      .chat-bubble {
        max-width: 85%;
        padding: 12px 16px;
        border-radius: 14px;
        font-size: 14px;
        line-height: 1.6;
        word-break: break-word;
        position: relative;
      }

      .bubble-user {
        align-self: flex-end;
        background: var(--rag-primary, ${PRIMARY_COLOR});
        color: #ffffff;
        border-bottom-right-radius: 4px;
      }

      .bubble-bot {
        align-self: flex-start;
        background: #ffffff;
        color: #1f2937;
        border: 1px solid #e5e7eb;
        border-bottom-left-radius: 4px;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
      }

      .bubble-bot-abstain {
        border-left: 4px solid #f59e0b;
      }

      /* Citations Badges in Message Body */
      .chat-cite-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        vertical-align: super;
        font-size: 10px;
        font-weight: 700;
        line-height: 1;
        padding: 2px 5px;
        margin: 0 2px;
        border-radius: 9999px;
        background: #e0e7ff;
        color: #1e40af;
        border: 1px solid #c7d2fe;
        cursor: pointer;
        transition: all 0.15s ease;
        user-select: none;
      }

      .chat-cite-badge:hover {
        background: #2563eb;
        color: #ffffff;
        border-color: #1d4ed8;
        transform: scale(1.15);
        box-shadow: 0 2px 4px rgba(37, 99, 235, 0.3);
      }

      /* Citations: Hidden for end-user visitors (provenance retained in Admin Panel only) */
      .citation-container,
      .citation-pill,
      .chat-cite-badge {
        display: none !important;
        visibility: hidden !important;
        height: 0 !important;
        width: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        border: none !important;
      }

      /* Bot message actions: Feedback & Copy */
      .bot-actions {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 8px;
        font-size: 12px;
        color: #9ca3af;
      }

      .action-icon-btn {
        background: transparent;
        border: none;
        color: #9ca3af;
        cursor: pointer;
        padding: 2px 4px;
        border-radius: 4px;
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-size: 12px;
        transition: color 0.15s;
      }

      .action-icon-btn:hover {
        color: #4b5563;
      }

      .action-icon-btn.active {
        color: ${PRIMARY_COLOR};
        font-weight: bold;
      }

      /* Markdown inside bubbles */
      .chat-bubble p {
        margin-bottom: 8px;
      }
      .chat-bubble p:last-child {
        margin-bottom: 0;
      }
      .chat-bubble .chat-link {
        color: #2563eb;
        text-decoration: underline;
      }
      .chat-bubble .chat-code-block {
        background: #1f2937;
        color: #f3f4f6;
        padding: 8px 12px;
        border-radius: 6px;
        overflow-x: auto;
        font-family: monospace;
        font-size: 12px;
        margin: 6px 0;
      }
      .chat-bubble .chat-inline-code {
        background: rgba(0, 0, 0, 0.08);
        padding: 2px 4px;
        border-radius: 4px;
        font-family: monospace;
        font-size: 12px;
      }
      .chat-bubble .chat-table-wrapper {
        overflow-x: auto;
        margin: 8px 0;
      }
      .chat-bubble .chat-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 12px;
      }
      .chat-bubble .chat-table th, .chat-bubble .chat-table td {
        border: 1px solid #d1d5db;
        padding: 6px 8px;
        text-align: left;
      }
      .chat-bubble .chat-table th {
        background: #f3f4f6;
        font-weight: 600;
      }

      /* Markdown Headings & Lists */
      .chat-bubble .chat-h1 {
        font-size: 15px;
        font-weight: 700;
        margin: 10px 0 6px 0;
        color: #0f2b5c;
      }

      .chat-bubble .chat-h2 {
        font-size: 14.5px;
        font-weight: 700;
        margin: 8px 0 4px 0;
        color: #0f2b5c;
      }

      .chat-bubble .chat-h3 {
        font-size: 13.5px;
        font-weight: 700;
        margin: 6px 0 4px 0;
        color: #1e40af;
      }

      .chat-bubble .chat-ul {
        margin: 8px 0;
        padding-left: 20px;
        list-style-type: disc;
        display: flex;
        flex-direction: column;
        gap: 6px;
      }

      .chat-bubble .chat-bullet {
        line-height: 1.6;
        color: #1f2937;
      }

      /* Typing indicator */
      .typing-indicator {
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 10px 14px;
        background: #ffffff;
        border-radius: 14px;
        border: 1px solid #e5e7eb;
        width: fit-content;
      }

      .typing-dot {
        width: 6px;
        height: 6px;
        background: #9ca3af;
        border-radius: 50%;
        animation: pulse 1.4s infinite ease-in-out both;
      }
      .typing-dot:nth-child(1) { animation-delay: -0.32s; }
      .typing-dot:nth-child(2) { animation-delay: -0.16s; }
      @keyframes pulse {
        0%, 80%, 100% { transform: scale(0); }
        40% { transform: scale(1); }
      }

      /* Input area */
      .widget-footer {
        padding: 12px 16px;
        background: #ffffff;
        border-top: 1px solid #e5e7eb;
        display: flex;
        align-items: flex-end;
        gap: 8px;
      }

      .chat-input {
        flex: 1;
        resize: none;
        border: 1px solid #d1d5db;
        border-radius: 8px;
        padding: 10px 12px;
        font-size: 14px;
        line-height: 1.4;
        max-height: 100px;
        min-height: 40px;
        outline: none;
        transition: border-color 0.15s;
      }

      .chat-input:focus {
        border-color: var(--rag-accent, ${ACCENT_COLOR});
        box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2);
      }

      .send-btn {
        background: var(--rag-primary, ${PRIMARY_COLOR});
        color: #ffffff;
        border: none;
        border-radius: 8px;
        width: 40px;
        height: 40px;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        transition: background 0.15s ease, opacity 0.15s ease;
        flex-shrink: 0;
      }

      .send-btn:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }

      .send-btn:not(:disabled):hover {
        background: var(--rag-accent, ${ACCENT_COLOR});
      }

      .disclaimer {
        font-size: 10px;
        color: #9ca3af;
        text-align: center;
        padding: 4px 16px 8px 16px;
        background: #ffffff;
      }

      /* Mobile Responsive */
      @media (max-width: 480px) {
        .widget-panel {
          bottom: 0;
          right: 0;
          width: 100vw;
          height: 100vh;
          max-width: 100vw;
          max-height: 100vh;
          border-radius: 0;
        }
        .widget-launcher {
          bottom: 16px;
          right: 16px;
        }
      }
    `;

    shadow.appendChild(style);

    // Widget HTML structure
    const root = document.createElement("div");
    root.innerHTML = `
      <!-- Floating Callout Pill -->
      <div class="widget-callout-pill" id="widget-callout" role="button" aria-label="Open campus assistant chat">
        <span style="display:inline-block; width:8px; height:8px; border-radius:50%; background:#10b981;"></span>
        <span>Ask RT-MSSU AI</span>
        <span style="font-size: 15px;">💬</span>
      </div>

      <!-- Launcher Button -->
      <button class="widget-launcher" id="launcher-btn" aria-label="Open campus assistant chat" aria-expanded="false">
        <svg id="launcher-icon-chat" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
        </svg>
        <svg id="launcher-icon-close" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display: none;">
          <line x1="18" y1="6" x2="6" y2="18"></line>
          <line x1="6" y1="6" x2="18" y2="18"></line>
        </svg>
      </button>

      <!-- Main Chat Panel -->
      <div class="widget-panel" id="chat-panel" role="region" aria-label="Campus Chat Assistant">
        <!-- Header -->
        <header class="widget-header">
          <div class="header-info">
            <div class="bot-avatar">🎓</div>
            <div>
              <div class="header-title">${BOT_TITLE}</div>
              <div class="header-status">
                <span class="status-dot"></span> Official Knowledge Verified
              </div>
            </div>
          </div>
          <div class="header-actions">
            <button class="header-btn" id="btn-reset" title="New Conversation" aria-label="New Conversation">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"></path>
                <path d="M21 3v5h-5"></path>
                <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"></path>
                <path d="M8 16H3v5"></path>
              </svg>
            </button>
            <button class="header-btn" id="btn-close" title="Close Chat" aria-label="Close Chat">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="18" y1="6" x2="6" y2="18"></line>
                <line x1="6" y1="6" x2="18" y2="18"></line>
              </svg>
            </button>
          </div>
        </header>

        <!-- Message History -->
        <main class="chat-messages" id="messages-container" role="log" aria-live="polite">
          <div class="chat-bubble bubble-bot">
            <p>Hello! Welcome to our college portal. How can I assist you today with admissions, courses, tuition, campus life, or deadlines?</p>
          </div>
        </main>

        <!-- Footer & Input -->
        <footer class="widget-footer">
          <textarea
            class="chat-input"
            id="chat-textarea"
            placeholder="Ask a question..."
            rows="1"
            aria-label="Message input"
          ></textarea>
          <button class="send-btn" id="btn-send" title="Send message" aria-label="Send message">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </footer>
        <div class="disclaimer">Official college answers are grounded in verified documents.</div>
      </div>
    `;

    shadow.appendChild(root);

    // Elements
    const launcherBtn = shadow.querySelector("#launcher-btn");
    const widgetCallout = shadow.querySelector("#widget-callout");
    const launcherChatIcon = shadow.querySelector("#launcher-icon-chat");
    const launcherCloseIcon = shadow.querySelector("#launcher-icon-close");
    const chatPanel = shadow.querySelector("#chat-panel");
    const btnClose = shadow.querySelector("#btn-close");
    const btnReset = shadow.querySelector("#btn-reset");
    const messagesContainer = shadow.querySelector("#messages-container");
    const chatInput = shadow.querySelector("#chat-textarea");
    const btnSend = shadow.querySelector("#btn-send");

    let isOpen = false;
    let isSending = false;
    let conversationId = localStorage.getItem(STORAGE_KEYS.CONV_ID) || null;
    let visitorId = localStorage.getItem(STORAGE_KEYS.VISITOR_ID) || null;

    function togglePanel(open) {
      isOpen = open !== undefined ? open : !isOpen;
      launcherBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");

      if (isOpen) {
        chatPanel.classList.add("open");
        if (widgetCallout) widgetCallout.classList.add("hidden");
        launcherChatIcon.style.display = "none";
        launcherCloseIcon.style.display = "block";
        chatInput.focus();
        scrollToBottom();
      } else {
        chatPanel.classList.remove("open");
        if (widgetCallout) widgetCallout.classList.remove("hidden");
        launcherChatIcon.style.display = "block";
        launcherCloseIcon.style.display = "none";
      }
    }

    launcherBtn.addEventListener("click", () => togglePanel());
    if (widgetCallout) {
      widgetCallout.addEventListener("click", () => togglePanel(true));
    }
    btnClose.addEventListener("click", () => togglePanel(false));

    btnReset.addEventListener("click", () => {
      if (confirm("Start a new conversation? Current chat history will be cleared.")) {
        conversationId = null;
        localStorage.removeItem(STORAGE_KEYS.CONV_ID);
        messagesContainer.innerHTML = `
          <div class="chat-bubble bubble-bot">
            <p>Hello! Welcome to our college portal. How can I assist you today with admissions, courses, tuition, campus life, or deadlines?</p>
          </div>
        `;
      }
    });

    chatInput.addEventListener("input", () => {
      chatInput.style.height = "auto";
      chatInput.style.height = Math.min(chatInput.scrollHeight, 100) + "px";
    });

    chatInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      } else if (e.key === "Escape" && isOpen) {
        togglePanel(false);
      }
    });

    btnSend.addEventListener("click", () => sendMessage());

    function scrollToBottom() {
      messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    function appendUserBubble(text) {
      const bubble = document.createElement("div");
      bubble.className = "chat-bubble bubble-user";
      bubble.textContent = text;
      messagesContainer.appendChild(bubble);
      scrollToBottom();
    }

    function showTypingIndicator() {
      const indicator = document.createElement("div");
      indicator.className = "typing-indicator";
      indicator.id = "typing-dots";
      indicator.innerHTML = `
        <div class="typing-dot"></div>
        <div class="typing-dot"></div>
        <div class="typing-dot"></div>
      `;
      messagesContainer.appendChild(indicator);
      scrollToBottom();
    }

    function hideTypingIndicator() {
      const indicator = shadow.getElementById("typing-dots");
      if (indicator) indicator.remove();
    }

    function appendBotBubble(botMessage) {
      const bubble = document.createElement("div");
      bubble.className = "chat-bubble bubble-bot";

      if (botMessage.is_abstention) {
        bubble.classList.add("bubble-bot-abstain");
      }

      const contentDiv = document.createElement("div");
      contentDiv.innerHTML = renderMarkdown(botMessage.content);
      bubble.appendChild(contentDiv);

      const actions = document.createElement("div");
      actions.className = "bot-actions";

      const copyBtn = document.createElement("button");
      copyBtn.className = "action-icon-btn";
      copyBtn.innerHTML = `📋 Copy`;
      copyBtn.title = "Copy answer";
      copyBtn.addEventListener("click", () => {
        navigator.clipboard.writeText(botMessage.content).then(() => {
          copyBtn.innerHTML = "✓ Copied";
          setTimeout(() => { copyBtn.innerHTML = "📋 Copy"; }, 2000);
        });
      });
      actions.appendChild(copyBtn);

      const thumbUpBtn = document.createElement("button");
      thumbUpBtn.className = "action-icon-btn";
      thumbUpBtn.innerHTML = `👍`;
      thumbUpBtn.title = "Helpful answer";

      const thumbDownBtn = document.createElement("button");
      thumbDownBtn.className = "action-icon-btn";
      thumbDownBtn.innerHTML = `👎`;
      thumbDownBtn.title = "Not helpful";

      thumbUpBtn.addEventListener("click", () => {
        sendFeedback(botMessage.id, "thumbs_up");
        thumbUpBtn.classList.add("active");
        thumbDownBtn.classList.remove("active");
      });

      thumbDownBtn.addEventListener("click", () => {
        sendFeedback(botMessage.id, "thumbs_down");
        thumbDownBtn.classList.add("active");
        thumbUpBtn.classList.remove("active");
      });

      actions.appendChild(thumbUpBtn);
      actions.appendChild(thumbDownBtn);

      bubble.appendChild(actions);
      messagesContainer.appendChild(bubble);
      scrollToBottom();
    }

    async function sendFeedback(messageId, rating) {
      if (!messageId) return;
      try {
        await fetch(`${API_BASE}/api/v1/chat/feedback`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message_id: messageId, rating: rating })
        });
      } catch (e) {
        console.warn("Failed to record feedback:", e);
      }
    }

    async function sendMessage() {
      const text = chatInput.value.trim();
      if (!text || isSending) return;

      appendUserBubble(text);
      chatInput.value = "";
      chatInput.style.height = "auto";

      isSending = true;
      btnSend.disabled = true;
      showTypingIndicator();

      try {
        const response = await fetch(`${API_BASE}/api/v1/chat/message`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: text,
            conversation_id: conversationId,
            session_id: visitorId,
            user_agent: navigator.userAgent
          })
        });

        hideTypingIndicator();

        if (!response.ok) {
          throw new Error(`Server returned ${response.status}`);
        }

        const data = await response.json();

        if (data.conversation_id) {
          conversationId = data.conversation_id;
          localStorage.setItem(STORAGE_KEYS.CONV_ID, conversationId);
        }
        if (data.session_id) {
          visitorId = data.session_id;
          localStorage.setItem(STORAGE_KEYS.VISITOR_ID, visitorId);
        }

        const answerContent = data.answer || (data.bot_message && data.bot_message.content) || "";
        const msgId = data.message_id || (data.bot_message && data.bot_message.id) || "";
        const rawCitations = data.citations || (data.bot_message && data.bot_message.citations) || [];
        const isAbstain = data.is_abstained ?? data.is_abstention ?? false;

        appendBotBubble({
          id: msgId,
          content: answerContent,
          citations: [],
          is_abstention: isAbstain
        });

      } catch (err) {
        hideTypingIndicator();
        const errorBubble = document.createElement("div");
        errorBubble.className = "chat-bubble bubble-bot";
        errorBubble.style.borderColor = "#ef4444";
        errorBubble.innerHTML = `<span style="color: #b91c1c;">⚠️ Unable to connect to the campus knowledge assistant. Please try again or refresh the page.</span>`;
        messagesContainer.appendChild(errorBubble);
        scrollToBottom();
        console.error("Chat error:", err);
      } finally {
        isSending = false;
        btnSend.disabled = false;
        chatInput.focus();
      }
    }

    async function resumeConversation() {
      if (!conversationId) return;

      try {
        const resp = await fetch(`${API_BASE}/api/v1/chat/conversations/${conversationId}`);
        if (!resp.ok) return;

        const data = await resp.json();
        const messageList = Array.isArray(data) ? data : (data.messages || []);
        if (messageList.length > 0) {
          messagesContainer.innerHTML = "";
          messageList.forEach((msg) => {
            const isUser = msg.sender === "user" || msg.role === "visitor";
            if (isUser) {
              appendUserBubble(msg.content);
            } else {
              appendBotBubble({
                id: msg.id,
                content: msg.content,
                citations: [],
                is_abstention: msg.is_abstained ?? msg.is_abstention ?? false
              });
            }
          });
        }
      } catch (e) {
        console.warn("Could not resume previous session:", e);
      }
    }

    async function loadRemoteSettings() {
      try {
        const resp = await fetch(`${API_BASE}/api/v1/settings/widget`, {
          cache: "no-store",
          headers: { "Pragma": "no-cache" }
        });
        if (!resp.ok) return;
        const cfg = await resp.json();
        if (!cfg) return;

        if (cfg.primary_color) {
          host.style.setProperty("--rag-primary", cfg.primary_color);
        }
        if (cfg.accent_color) {
          host.style.setProperty("--rag-accent", cfg.accent_color);
        }
        if (cfg.bot_title) {
          const tEl = shadow.querySelector(".header-title");
          if (tEl) tEl.textContent = cfg.bot_title;
        }
        if (cfg.bot_subtitle) {
          const sEl = shadow.querySelector(".header-status");
          if (sEl) sEl.innerHTML = `<span class="status-dot"></span> ${cfg.bot_subtitle}`;
        }
        if (cfg.bot_avatar_url) {
          const avEl = shadow.querySelector(".bot-avatar");
          if (avEl) {
            avEl.innerHTML = `<img src="${cfg.bot_avatar_url}" alt="Avatar" style="width:100%;height:100%;border-radius:50%;object-fit:cover;display:block;">`;
          }
        }
        if (cfg.placeholder_text) {
          const inEl = shadow.querySelector("#chat-textarea");
          if (inEl) inEl.placeholder = cfg.placeholder_text;
        }
        if (cfg.welcome_message) {
          const firstBubble = shadow.querySelector(".chat-messages .bubble-bot p");
          if (firstBubble && !shadow.querySelector(".chat-messages .bubble-user")) {
            firstBubble.textContent = cfg.welcome_message;
          }
        }
        if (cfg.position === "bottom-left") {
          launcherBtn.style.left = "24px";
          launcherBtn.style.right = "auto";
          widgetCallout.style.left = "98px";
          widgetCallout.style.right = "auto";
          chatPanel.style.left = "24px";
          chatPanel.style.right = "auto";
        } else if (cfg.position === "bottom-right") {
          launcherBtn.style.left = "auto";
          launcherBtn.style.right = "24px";
          widgetCallout.style.left = "auto";
          widgetCallout.style.right = "98px";
          chatPanel.style.left = "auto";
          chatPanel.style.right = "24px";
        }
      } catch (err) {
        // Fallback to script tag defaults silently
      }
    }

    loadRemoteSettings();
    resumeConversation();
    console.log("[College RAG] Visitor widget initialized successfully.");
  }

  // Ensure DOM is ready before mounting
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initWidget);
  } else {
    initWidget();
  }

})();
