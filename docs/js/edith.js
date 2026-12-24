(() => {
  // Empty string uses same-origin (local Flask). On GitHub Pages, set window.EDITH_API_BASE in config.js.
  const API_BASE = (window.EDITH_API_BASE || "").replace(/\/+$/, "");
  const apiUrl = (path) => `${API_BASE}${path}`;
  const apiFetch = (path, options = {}) =>
    fetch(apiUrl(path), { credentials: "include", ...options });

  const pinScreen = document.getElementById("pin-screen");
  const edithApp = document.getElementById("edith-app");
  const pinForm = document.getElementById("pin-form");
  const pinInput = document.getElementById("pin-input");
  const pinError = document.getElementById("pin-error");

  const chatMessages = document.getElementById("chat-messages");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const thinkingBar = document.getElementById("thinking-bar");
  const aiCore = document.getElementById("ai-core");
  const coreStateLabel = document.getElementById("core-state-label");
  const aiStatusText = document.getElementById("ai-status-text");

  const micDot = document.getElementById("mic-dot");
  const micStatus = document.getElementById("mic-status");
  const recognizedText = document.getElementById("recognized-text");
  const btnListenStart = document.getElementById("btn-listen-start");
  const btnListenStop = document.getElementById("btn-listen-stop");

  const liveTime = document.getElementById("live-time");
  const liveDate = document.getElementById("live-date");
  const toastEl = document.getElementById("toast");

  let settings = {
    voice_name: "",
    voice_rate: 1.0,
    speech_lang: "en-IN",
    auto_speak: true,
    auto_lock_minutes: 5,
  };
  let recognition = null;
  let isListening = false;
  let inactivityTimer = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.remove("hidden");
    setTimeout(() => toastEl.classList.add("hidden"), 3000);
  }

  function updateClock() {
    const now = new Date();
    liveTime.textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    liveDate.textContent = now.toLocaleDateString([], { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
  }
  setInterval(updateClock, 1000);
  updateClock();

  function resetInactivityTimer() {
    clearTimeout(inactivityTimer);
    if (edithApp.classList.contains("hidden")) return;
    const ms = Math.max(1, Number(settings.auto_lock_minutes) || 5) * 60 * 1000;
    inactivityTimer = setTimeout(() => {
      lockSession("Auto-locked after inactivity.");
    }, ms);
  }
  ["click", "keydown", "mousemove", "touchstart"].forEach((evt) =>
    document.addEventListener(evt, resetInactivityTimer, { passive: true })
  );

  function showPinScreen(message = "") {
    stopListening();
    edithApp.classList.add("hidden");
    pinScreen.classList.remove("hidden");
    pinInput.value = "";
    pinError.textContent = message;
    pinInput.focus();
  }

  function showApp(config) {
    pinScreen.classList.add("hidden");
    edithApp.classList.remove("hidden");
    if (config) {
      aiStatusText.textContent = config.ai_configured
        ? `Connected: ${config.ai_provider.toUpperCase()} (${config.ai_model})`
        : "Offline / Fallback Mode (add AI_API_KEY in .env)";
    }
    resetInactivityTimer();
    loadSettings();
    loadHistory();
  }

  async function checkAuth() {
    try {
      const res = await apiFetch("/api/auth/status");
      const data = await res.json();
      if (data.authenticated) showApp(data.config);
      else showPinScreen();
    } catch {
      showPinScreen("Backend unreachable. Start the EDITH server.");
    }
  }

  pinForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    pinError.textContent = "";
    const pin = pinInput.value.trim();
    try {
      const res = await apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        showApp(data.config);
        showToast("EDITH unlocked. Welcome back.");
      } else {
        pinError.textContent = data.error || "Incorrect PIN.";
        pinInput.value = "";
        pinInput.focus();
      }
    } catch {
      pinError.textContent = "Unable to connect to authentication backend.";
    }
  });

  async function lockSession(msg = "EDITH locked.") {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {}
    showPinScreen(msg);
  }

  document.getElementById("btn-lock").addEventListener("click", () => lockSession("EDITH locked."));
  document.getElementById("btn-logout").addEventListener("click", () => lockSession("Logged out safely."));

  function appendMessage(role, text, lang = "", actionInfo = "") {
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    div.textContent = text;

    if (actionInfo) {
      const badge = document.createElement("div");
      badge.className = "action-badge";
      badge.textContent = `Action: ${actionInfo}`;
      div.appendChild(badge);
    }

    if (lang) {
      const meta = document.createElement("div");
      meta.className = "msg-meta";
      meta.textContent = `${role === "user" ? "You" : "EDITH"} • ${lang.toUpperCase()}`;
      div.appendChild(meta);
    }

    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  async function loadHistory() {
    const res = await apiFetch("/api/history");
    if (res.status === 401) return showPinScreen("Session expired. Enter PIN.");
    const data = await res.json();
    chatMessages.innerHTML = "";
    if (!data.messages || data.messages.length === 0) {
      appendMessage(
        "assistant",
        "Vanakkam! EDITH online. I understand Tamil, Tanglish, and English.\nTry: \"Edith, enna panra?\", \"Inniku enna date?\", or \"Chrome open pannu.\"",
        "english"
      );
      return;
    }
    data.messages.forEach((m) => appendMessage(m.role, m.content, m.language, m.action_info));
  }

  function speakText(text) {
    if (!settings.auto_speak || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text.replace(/[*`#]/g, ""));
    utter.rate = Number(settings.voice_rate) || 1.0;
    const voices = window.speechSynthesis.getVoices();
    if (settings.voice_name) {
      const chosen = voices.find((v) => v.name === settings.voice_name);
      if (chosen) utter.voice = chosen;
    }
    window.speechSynthesis.speak(utter);
  }

  async function sendMessage(text) {
    const clean = (text || "").trim();
    if (!clean) return;
    appendMessage("user", clean);
    chatInput.value = "";
    thinkingBar.classList.remove("hidden");
    aiCore.classList.add("thinking");
    coreStateLabel.textContent = "THINKING";

    try {
      const res = await apiFetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: clean }),
      });
      if (res.status === 401) {
        return showPinScreen("Session locked. Please enter your PIN.");
      }
      const data = await res.json();
      if (data.ok) {
        appendMessage("assistant", data.reply.content, data.language, data.preview || "");
        speakText(data.reply.content);
        if (data.warning) showToast(data.warning);
      } else {
        appendMessage("assistant", data.error || "Something went wrong.", "english");
      }
    } catch {
      appendMessage("assistant", "Connection error: unable to reach EDITH backend.", "english");
    } finally {
      thinkingBar.classList.add("hidden");
      aiCore.classList.remove("thinking");
      coreStateLabel.textContent = isListening ? "LISTENING" : "ONLINE";
    }
  }

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage(chatInput.value);
  });

  document.querySelectorAll(".qc-btn").forEach((btn) => {
    btn.addEventListener("click", () => sendMessage(btn.dataset.cmd));
  });

  // CLEAR CHAT
  document.getElementById("btn-clear").addEventListener("click", async () => {
    if (!confirm("Clear the entire conversation history?")) return;
    const res = await apiFetch("/api/history/clear", { method: "POST" });
    if (res.ok) {
      loadHistory();
      showToast("Chat cleared.");
    }
  });

  // VOICE RECOGNITION
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  function startListening() {
    if (!SpeechRecognition) {
      showToast("Speech recognition is not supported in this browser. Use Chrome or Edge.");
      return;
    }
    recognition = new SpeechRecognition();
    recognition.lang = settings.speech_lang || "en-IN";
    recognition.interimResults = true;
    recognition.continuous = false;

    recognition.onstart = () => {
      isListening = true;
      micDot.classList.add("active");
      micStatus.textContent = `Listening (${recognition.lang})...`;
      aiCore.classList.add("listening");
      coreStateLabel.textContent = "LISTENING";
      btnListenStart.disabled = true;
      btnListenStop.disabled = false;
    };

    recognition.onresult = (event) => {
      let transcript = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript;
      }
      recognizedText.textContent = transcript;
      if (event.results[event.results.length - 1].isFinal) {
        sendMessage(transcript);
      }
    };

    recognition.onerror = (event) => {
      micStatus.textContent = `Mic Error: ${event.error}`;
      stopListening();
    };

    recognition.onend = () => stopListening();
    recognition.start();
  }

  function stopListening() {
    isListening = false;
    if (recognition) {
      try { recognition.stop(); } catch {}
    }
    micDot.classList.remove("active");
    micStatus.textContent = "Mic Idle";
    aiCore.classList.remove("listening");
    coreStateLabel.textContent = "ONLINE";
    btnListenStart.disabled = false;
    btnListenStop.disabled = true;
  }

  btnListenStart.addEventListener("click", startListening);
  btnListenStop.addEventListener("click", stopListening);

  // SETTINGS
  const voiceSelect = document.getElementById("setting-voice-name");
  const rateInput = document.getElementById("setting-voice-rate");
  const rateLabel = document.getElementById("rate-label");

  function populateVoices() {
    if (!("speechSynthesis" in window)) return;
    const voices = window.speechSynthesis.getVoices();
    voiceSelect.innerHTML = `<option value="">Default System Voice</option>`;
    voices.forEach((v) => {
      const opt = document.createElement("option");
      opt.value = v.name;
      opt.textContent = `${v.name} (${v.lang})`;
      if (v.name === settings.voice_name) opt.selected = true;
      voiceSelect.appendChild(opt);
    });
  }
  if ("speechSynthesis" in window) {
    window.speechSynthesis.onvoiceschanged = populateVoices;
  }

  rateInput.addEventListener("input", () => {
    rateLabel.textContent = `${Number(rateInput.value).toFixed(1)}x`;
  });

  async function loadSettings() {
    const res = await apiFetch("/api/settings");
    if (!res.ok) return;
    const data = await res.json();
    const s = data.settings;
    settings = {
      voice_name: s.voice_name || "",
      voice_rate: Number(s.voice_rate) || 1.0,
      speech_lang: s.speech_lang || "en-IN",
      auto_speak: s.auto_speak !== "false",
      auto_lock_minutes: Number(s.auto_lock_minutes) || data.config.auto_lock_minutes || 5,
    };
    document.getElementById("setting-speech-lang").value = settings.speech_lang;
    rateInput.value = settings.voice_rate;
    rateLabel.textContent = `${settings.voice_rate.toFixed(1)}x`;
    document.getElementById("setting-auto-speak").checked = settings.auto_speak;
    document.getElementById("setting-auto-lock").value = settings.auto_lock_minutes;
    document.getElementById("settings-ai-info").textContent = data.config.ai_configured
      ? `AI Provider: ${data.config.ai_provider} | Model: ${data.config.ai_model} (API Key loaded securely from .env)`
      : `AI API key not configured yet. Add AI_API_KEY in .env to enable live ${data.config.ai_provider} responses.`;
    populateVoices();
  }

  document.getElementById("btn-save-settings").addEventListener("click", async () => {
    const payload = {
      voice_name: voiceSelect.value,
      voice_rate: rateInput.value,
      speech_lang: document.getElementById("setting-speech-lang").value,
      auto_speak: document.getElementById("setting-auto-speak").checked,
      auto_lock_minutes: document.getElementById("setting-auto-lock").value,
    };
    const res = await apiFetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      settings = { ...settings, ...payload };
      resetInactivityTimer();
      document.getElementById("settings-modal").classList.add("hidden");
      showToast("Settings saved.");
    }
  });

  // REMINDERS
  async function loadReminders() {
    const list = document.getElementById("reminders-list");
    const res = await apiFetch("/api/reminders");
    const data = await res.json();
    list.innerHTML = "";
    if (!data.reminders || data.reminders.length === 0) {
      list.innerHTML = "<li>No reminders saved yet. Try: 'Enaku oru reminder create pannu: drink water'</li>";
      return;
    }
    data.reminders.forEach((r) => {
      const li = document.createElement("li");
      li.innerHTML = `<span>${r.text}</span>`;
      const del = document.createElement("button");
      del.className = "icon-btn danger";
      del.textContent = "Delete";
      del.onclick = async () => {
        if (!confirm(`Delete reminder "${r.text}"?`)) return;
        await apiFetch(`/api/reminders/${r.id}`, { method: "DELETE" });
        loadReminders();
      };
      li.appendChild(del);
      list.appendChild(li);
    });
  }

  // MODALS
  document.getElementById("btn-settings").addEventListener("click", () => {
    loadSettings();
    document.getElementById("settings-modal").classList.remove("hidden");
  });
  document.getElementById("btn-help").addEventListener("click", () => {
    document.getElementById("help-modal").classList.remove("hidden");
  });
  document.getElementById("btn-reminders").addEventListener("click", () => {
    loadReminders();
    document.getElementById("reminders-modal").classList.remove("hidden");
  });
  document.querySelectorAll(".modal-close").forEach((btn) => {
    btn.addEventListener("click", () => document.getElementById(btn.dataset.close).classList.add("hidden"));
  });

  checkAuth();
})();
