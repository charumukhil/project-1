/**
 * RetinAI Floating Chatbot Widget
 * Injects a floating chatbot on any page that includes this script.
 */
(function () {
    'use strict';

    // ── Inject Styles ────────────────────
    const cssLink = document.createElement('link');
    cssLink.rel = 'stylesheet';
    cssLink.href = '/static/css/chatbot.css';
    document.head.appendChild(cssLink);

    // Google Fonts (if not already loaded)
    if (!document.querySelector('link[href*="fonts.googleapis"]')) {
        const font = document.createElement('link');
        font.rel = 'stylesheet';
        font.href = 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap';
        document.head.appendChild(font);
    }

    // ── Build HTML ───────────────────────
    const wrapper = document.createElement('div');
    wrapper.id = 'cb-root';
    wrapper.innerHTML = `
    <!-- Floating Bubble -->
    <button id="cb-bubble" aria-label="Chat with RetinAI Assistant" title="Ask RetinAI Assistant">
      <div class="cb-pulse-ring"></div>
      <span class="cb-bubble-icon">🤖</span>
      <div class="cb-notif" id="cb-notif"></div>
    </button>

    <!-- Chat Window -->
    <div id="cb-window" role="dialog" aria-label="RetinAI Chat Assistant">
      <!-- Header -->
      <div class="cb-header">
        <div class="cb-avatar">🤖</div>
        <div class="cb-header-info">
          <div class="cb-header-name">RetinAI Assistant</div>
          <div class="cb-header-status">
            <div class="cb-status-dot"></div>
            <span id="cb-status-txt">Online — Ready to help</span>
          </div>
        </div>
        <div class="cb-header-btns">
          <button class="cb-hbtn" id="cb-clear-btn" title="Clear chat">🗑</button>
          <button class="cb-hbtn" id="cb-close-btn" title="Close">✕</button>
        </div>
      </div>

      <!-- Messages -->
      <div class="cb-messages" id="cb-messages"></div>

      <!-- Typing indicator -->
      <div class="cb-typing" id="cb-typing">
        <div class="cb-msg-av">🤖</div>
        <div class="cb-typing-bubble">
          <div class="cb-typing-dot"></div>
          <div class="cb-typing-dot"></div>
          <div class="cb-typing-dot"></div>
        </div>
      </div>

      <!-- Input bar -->
      <div class="cb-input-bar">
        <div class="cb-suggestions" id="cb-suggestions">
          <button class="cb-sug" onclick="CB.quick('Who is present today?')">📋 Today's attendance</button>
          <button class="cb-sug" onclick="CB.quick('How do I register a user?')">➕ Register user</button>
          <button class="cb-sug" onclick="CB.quick('Show system stats')">📊 System stats</button>
          <button class="cb-sug" onclick="CB.quick('How accurate is the system?')">🎯 Accuracy</button>
          <button class="cb-sug" onclick="CB.quick('How does iris recognition work?')">👁 Iris scan</button>
        </div>
        <div class="cb-input-row">
          <textarea id="cb-input" placeholder="Ask me anything..." rows="1" maxlength="400"></textarea>
          <button id="cb-send" title="Send">➤</button>
        </div>
      </div>
    </div>
  `;
    document.body.appendChild(wrapper);

    // ── State ────────────────────────────
    const CB = window.CB = {
        isOpen: false,
        history: [],

        // Toggle window
        toggle() {
            this.isOpen = !this.isOpen;
            document.getElementById('cb-window').classList.toggle('open', this.isOpen);
            document.getElementById('cb-bubble').classList.toggle('open', this.isOpen);
            document.getElementById('cb-bubble').setAttribute('aria-expanded', this.isOpen);
            if (this.isOpen) {
                document.getElementById('cb-notif').style.display = 'none';
                setTimeout(() => document.getElementById('cb-input').focus(), 300);
            }
        },

        open() { if (!this.isOpen) this.toggle(); },
        close() { if (this.isOpen) this.toggle(); },

        // Quick reply
        quick(msg) {
            document.getElementById('cb-input').value = msg;
            this.send();
        },

        // Append message bubble
        appendMsg(role, text, time) {
            const container = document.getElementById('cb-messages');
            const div = document.createElement('div');
            div.className = 'cb-msg ' + role;

            const avatar = role === 'bot' ? '🤖' : '👤';
            const formatted = this._format(text);
            const timeStr = time || new Date().toLocaleTimeString('en', { hour: '2-digit', minute: '2-digit' });

            div.innerHTML = `
        <div class="cb-msg-av">${avatar}</div>
        <div class="cb-bubble-wrap">
          <div class="cb-msg-text">${formatted}</div>
          <div class="cb-msg-time">${timeStr}</div>
        </div>
      `;
            container.appendChild(div);
            this._scrollBottom();
            this.history.push({ role, text });
        },

        // Append bot welcome with quick replies
        appendWelcome() {
            const container = document.getElementById('cb-messages');
            const div = document.createElement('div');
            div.className = 'cb-msg bot';
            div.innerHTML = `
        <div class="cb-msg-av">🤖</div>
        <div class="cb-bubble-wrap">
          <div class="cb-welcome">
            <span class="cb-welcome-logo">👁️</span>
            <h4>RetinAI Assistant</h4>
            <p>Your smart biometric system helper</p>
          </div>
          <div class="cb-msg-text" style="margin-top:8px">
            👋 Hello! I can help you with:<br>
            • <strong>Attendance</strong> records &amp; reports<br>
            • <strong>Registration</strong> &amp; user management<br>
            • <strong>Biometric</strong> troubleshooting tips<br>
            • <strong>System</strong> stats &amp; security info
          </div>
          <div class="cb-quick-replies">
            <button class="cb-qr" onclick="CB.quick('Who is present today?')">📋 Today</button>
            <button class="cb-qr" onclick="CB.quick('How do I register?')">➕ Register</button>
            <button class="cb-qr" onclick="CB.quick('System stats')">📊 Stats</button>
            <button class="cb-qr" onclick="CB.quick('Tell me a joke')">😄 Joke</button>
          </div>
          <div class="cb-msg-time">${new Date().toLocaleTimeString('en', { hour: '2-digit', minute: '2-digit' })}</div>
        </div>
      `;
            container.appendChild(div);
        },

        // Send message
        async send() {
            const input = document.getElementById('cb-input');
            const msg = input.value.trim();
            if (!msg) return;

            input.value = '';
            input.style.height = 'auto';
            this.appendMsg('user', msg);

            // Show typing
            const typing = document.getElementById('cb-typing');
            const statusTxt = document.getElementById('cb-status-txt');
            typing.classList.add('show');
            statusTxt.textContent = 'Typing...';
            this._scrollBottom();

            try {
                const res = await fetch('/api/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'same-origin',
                    body: JSON.stringify({ message: msg })
                });
                const data = await res.json();
                typing.classList.remove('show');
                statusTxt.textContent = 'Online — Ready to help';
                const reply = data.response || "I'm sorry, I couldn't process that. Please try again!";
                this.appendMsg('bot', reply, data.timestamp);

                // Notify if window closed
                if (!this.isOpen) {
                    document.getElementById('cb-notif').style.display = 'block';
                }
            } catch (e) {
                typing.classList.remove('show');
                statusTxt.textContent = 'Online — Ready to help';
                this.appendMsg('bot', '⚠️ Could not reach the server. Please make sure RetinAI is running.');
            }
        },

        // Clear chat
        clear() {
            document.getElementById('cb-messages').innerHTML = '';
            this.history = [];
            this.appendWelcome();
        },

        // Format markdown-like text
        _format(text) {
            return text
                .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/`(.*?)`/g, '<code>$1</code>')
                .replace(/\n/g, '<br>');
        },

        _scrollBottom() {
            const el = document.getElementById('cb-messages');
            el.scrollTop = el.scrollHeight;
        }
    };

    // ── Event Listeners ──────────────────
    document.getElementById('cb-bubble').addEventListener('click', () => CB.toggle());
    document.getElementById('cb-close-btn').addEventListener('click', () => CB.close());
    document.getElementById('cb-clear-btn').addEventListener('click', () => CB.clear());
    document.getElementById('cb-send').addEventListener('click', () => CB.send());

    document.getElementById('cb-input').addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            CB.send();
        }
    });

    // Auto-resize textarea
    document.getElementById('cb-input').addEventListener('input', function () {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 90) + 'px';
    });

    // Close on outside click
    document.addEventListener('click', (e) => {
        const win = document.getElementById('cb-window');
        const bubble = document.getElementById('cb-bubble');
        if (CB.isOpen && !win.contains(e.target) && !bubble.contains(e.target)) {
            CB.close();
        }
    });

    // ── Init: show welcome after DOM ─────
    window.addEventListener('DOMContentLoaded', () => {
        CB.appendWelcome();
        // Auto-open with a delay on first visit
        setTimeout(() => {
            if (!sessionStorage.getItem('cb_greeted')) {
                sessionStorage.setItem('cb_greeted', '1');
                CB.open();
            }
        }, 2500);
    });

    // If DOM already loaded
    if (document.readyState !== 'loading') {
        CB.appendWelcome();
        setTimeout(() => {
            if (!sessionStorage.getItem('cb_greeted')) {
                sessionStorage.setItem('cb_greeted', '1');
                CB.open();
            }
        }, 2500);
    }

})();
