// =====================================================================
// J.A.R.V.I.S. FRONTEND CONTROLLER & ARC REACTOR ENGINE
// =====================================================================

const state = {
  settings: {},
  tasks: [],
  memories: [],
  messages: [],
  reactorState: "STANDBY", // STANDBY, LISTENING, THINKING, SPEAKING
  isListening: false,
  handsFree: false,
  sttLang: "th-TH",
  recognition: null,
  audioCtx: null,
  analyser: null,
  micDataArray: null,
};

// Sci-Fi HUD Sound Effects Synthesizer (Web Audio API)
function playHudSound(type = "beep") {
  try {
    if (!state.audioCtx) {
      state.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    const ctx = state.audioCtx;
    if (ctx.state === "suspended") ctx.resume();

    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);

    if (type === "listen") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(880, now + 0.14);
      gain.gain.setValueAtTime(0.12, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.16);
      osc.start(now);
      osc.stop(now + 0.16);
    } else if (type === "process") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(660, now);
      osc.frequency.setValueAtTime(990, now + 0.07);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
      osc.start(now);
      osc.stop(now + 0.18);
    } else if (type === "boot") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(220, now);
      osc.frequency.exponentialRampToValueAtTime(880, now + 0.35);
      gain.gain.setValueAtTime(0.15, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.4);
      osc.start(now);
      osc.stop(now + 0.4);
    }
  } catch (e) {}
}

async function initMicVisualizer() {
  if (state.analyser) return;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (!state.audioCtx) {
      state.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    const source = state.audioCtx.createMediaStreamSource(stream);
    state.analyser = state.audioCtx.createAnalyser();
    state.analyser.fftSize = 128;
    source.connect(state.analyser);
    state.micDataArray = new Uint8Array(state.analyser.frequencyBinCount);
  } catch (e) {}
}

// DOM Elements
const els = {
  hudClock: document.getElementById("hudClock"),
  providerDisplay: document.getElementById("providerDisplay"),
  apiKeyDot: document.getElementById("apiKeyDot"),
  apiKeyStatusText: document.getElementById("apiKeyStatusText"),
  voiceModeLabel: document.getElementById("voiceModeLabel"),
  voiceMuteBtn: document.getElementById("voiceMuteBtn"),
  openSettingsBtn: document.getElementById("openSettingsBtn"),
  closeSettingsBtn: document.getElementById("closeSettingsBtn"),
  cancelSettingsBtn: document.getElementById("cancelSettingsBtn"),
  settingsModal: document.getElementById("settingsModal"),
  settingsForm: document.getElementById("settingsForm"),

  // Telemetry
  hostTag: document.getElementById("hostTag"),
  cpuVal: document.getElementById("cpuVal"),
  cpuBar: document.getElementById("cpuBar"),
  ramVal: document.getElementById("ramVal"),
  ramBar: document.getElementById("ramBar"),
  diskVal: document.getElementById("diskVal"),
  diskBar: document.getElementById("diskBar"),
  battVal: document.getElementById("battVal"),
  battBar: document.getElementById("battBar"),
  toolLogList: document.getElementById("toolLogList"),

  // Center Reactor & Chat
  reactorWrapper: document.getElementById("reactorWrapper"),
  reactorCanvas: document.getElementById("reactorCanvas"),
  reactorStateLabel: document.getElementById("reactorStateLabel"),
  reactorSubstatus: document.getElementById("reactorSubstatus"),
  chatStream: document.getElementById("chatStream"),
  chatInput: document.getElementById("chatInput"),
  sendBtn: document.getElementById("sendBtn"),
  clearChatBtn: document.getElementById("clearChatBtn"),
  micBtn: document.getElementById("micBtn"),
  sttLangBtn: document.getElementById("sttLangBtn"),

  // Right Panel: Tasks & Memories
  taskCountTag: document.getElementById("taskCountTag"),
  addTaskForm: document.getElementById("addTaskForm"),
  newTaskTitle: document.getElementById("newTaskTitle"),
  newTaskPriority: document.getElementById("newTaskPriority"),
  taskList: document.getElementById("taskList"),

  memoryCountTag: document.getElementById("memoryCountTag"),
  addMemoryForm: document.getElementById("addMemoryForm"),
  newMemoryContent: document.getElementById("newMemoryContent"),
  newMemoryCategory: document.getElementById("newMemoryCategory"),
  memoryList: document.getElementById("memoryList"),

  // Settings Inputs
  cfgProvider: document.getElementById("cfgProvider"),
  cfgOpenaiKey: document.getElementById("cfgOpenaiKey"),
  cfgOpenaiModel: document.getElementById("cfgOpenaiModel"),
  cfgAnthropicKey: document.getElementById("cfgAnthropicKey"),
  cfgAnthropicModel: document.getElementById("cfgAnthropicModel"),
  cfgUserTitle: document.getElementById("cfgUserTitle"),
  cfgCity: document.getElementById("cfgCity"),
  cfgVoiceMode: document.getElementById("cfgVoiceMode"),
  cfgOpenaiVoice: document.getElementById("cfgOpenaiVoice"),
};

// =====================================================================
// 1. CLOCK & ARC REACTOR CANVAS VISUALIZER
// =====================================================================

function updateClock() {
  const now = new Date();
  els.hudClock.textContent = now.toTimeString().split(" ")[0];
}
setInterval(updateClock, 1000);
updateClock();

const ctx = els.reactorCanvas.getContext("2d");
let phase = 0;

function animateReactor() {
  const w = els.reactorCanvas.width;
  const h = els.reactorCanvas.height;
  const cx = w / 2;
  const cy = h / 2;

  ctx.clearRect(0, 0, w, h);

  let baseColor = "0, 240, 255";
  let speed = 0.04;
  let amp = 4;

  if (state.reactorState === "LISTENING") {
    baseColor = "0, 255, 157";
    speed = 0.12;
    amp = 14;
    if (state.analyser && state.micDataArray) {
      state.analyser.getByteFrequencyData(state.micDataArray);
      const avg = state.micDataArray.reduce((a, b) => a + b, 0) / state.micDataArray.length;
      amp = Math.max(8, (avg / 255) * 42);
    }
  } else if (state.reactorState === "THINKING") {
    baseColor = "255, 179, 0";
    speed = 0.16;
    amp = 10;
  } else if (state.reactorState === "SPEAKING") {
    baseColor = "0, 200, 255";
    speed = 0.14;
    amp = 16;
  }

  phase += speed;

  // Glowing Core Gradient
  const grad = ctx.createRadialGradient(cx, cy, 8, cx, cy, 75);
  grad.addColorStop(0, `rgba(${baseColor}, 0.55)`);
  grad.addColorStop(0.5, `rgba(${baseColor}, 0.18)`);
  grad.addColorStop(1, "rgba(0, 0, 0, 0)");
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.arc(cx, cy, 75, 0, Math.PI * 2);
  ctx.fill();

  // Dynamic Waveform Ring
  ctx.strokeStyle = `rgba(${baseColor}, 0.9)`;
  ctx.lineWidth = 2;
  ctx.beginPath();
  const points = 64;
  for (let i = 0; i <= points; i++) {
    const angle = (i / points) * Math.PI * 2;
    const wave =
      Math.sin(angle * 6 + phase) * (amp * 0.6) +
      Math.cos(angle * 4 - phase * 1.3) * (amp * 0.4);
    const r = 48 + wave;
    const x = cx + Math.cos(angle) * r;
    const y = cy + Math.sin(angle) * r;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.closePath();
  ctx.stroke();

  // Inner ReactorSegments
  ctx.strokeStyle = `rgba(${baseColor}, 0.45)`;
  ctx.lineWidth = 3;
  for (let i = 0; i < 8; i++) {
    const start = (i * Math.PI) / 4 + phase * 0.25;
    ctx.beginPath();
    ctx.arc(cx, cy, 34, start, start + 0.22);
    ctx.stroke();
  }

  requestAnimationFrame(animateReactor);
}
animateReactor();

function setReactorMode(mode, subtext) {
  state.reactorState = mode;
  els.reactorStateLabel.textContent = mode;
  els.reactorWrapper.classList.remove("listening", "thinking");
  if (mode === "LISTENING") els.reactorWrapper.classList.add("listening");
  if (mode === "THINKING") els.reactorWrapper.classList.add("thinking");
  if (subtext) els.reactorSubstatus.textContent = subtext;
}

// =====================================================================
// 2. STATE LOADING & UI RENDERING
// =====================================================================

async function loadInitialState() {
  try {
    const res = await fetch("/api/state");
    const data = await res.json();
    state.settings = data.settings || {};
    state.tasks = data.tasks || [];
    state.memories = data.memories || [];
    state.messages = data.messages || [];

    renderHeaderSettings();
    renderTelemetry(data.telemetry);
    renderTasks();
    renderMemories();
    renderMessages();

    // Welcome greeting if chat is empty
    if (state.messages.length === 0) {
      const title = state.settings.user_title || "Sir";
      appendMessageUI(
        "assistant",
        `สวัสดีครับ ${title} ระบบ J.A.R.V.I.S. ออนไลน์และพร้อมปฏิบัติงานแล้วครับ\n\nคุณสามารถกดปุ่ม **⚙️ CONFIG / API KEY** ด้านบนเพื่อใส่ OpenAI หรือ Claude API Key จากนั้นสั่งให้ผมเช็คสถานะเครื่อง, จัดตารางงาน, จดจำข้อมูลสำคัญ หรือค้นหาข้อมูลเว็บด้วยเสียงหรือข้อความได้เลยครับ`,
        []
      );
    }
  } catch (err) {
    console.error("Failed to load state:", err);
  }
}

function renderHeaderSettings() {
  const s = state.settings;
  const provider = s.provider || "openai";
  const model = provider === "anthropic" ? s.anthropic_model : s.openai_model;
  els.providerDisplay.textContent = `${provider.toUpperCase()} // ${(model || "").toUpperCase()}`;

  const hasKey =
    (provider === "openai" && s.openai_api_key && s.openai_api_key.trim().length > 5) ||
    (provider === "anthropic" && s.anthropic_api_key && s.anthropic_api_key.trim().length > 5);

  if (hasKey) {
    els.apiKeyDot.className = "dot online";
    els.apiKeyStatusText.textContent = "NEURAL LINK ACTIVE";
  } else {
    els.apiKeyDot.className = "dot warn";
    els.apiKeyStatusText.textContent = "API KEY REQUIRED";
  }

  const vMode = (s.voice_mode || "browser").toUpperCase();
  els.voiceModeLabel.textContent = vMode;

  state.sttLang = s.stt_lang || "th-TH";
  els.sttLangBtn.textContent = state.sttLang.startsWith("th") ? "TH" : "EN";
}

function renderTelemetry(t) {
  if (!t) return;
  els.hostTag.textContent = `${t.os} // ${t.arch.toUpperCase()}`;
  els.cpuVal.textContent = `${t.cpu_usage}%`;
  els.cpuBar.style.width = `${Math.min(100, t.cpu_usage)}%`;

  els.ramVal.textContent = `${t.ram_used_gb} / ${t.ram_total_gb} GB (${t.ram_percent}%)`;
  els.ramBar.style.width = `${t.ram_percent}%`;

  els.diskVal.textContent = `${t.disk_used_gb} / ${t.disk_total_gb} GB (${t.disk_percent}%)`;
  els.diskBar.style.width = `${t.disk_percent}%`;

  const battIcon = t.battery_charging ? "⚡" : "🔋";
  els.battVal.textContent = `${battIcon} ${t.battery_percent}% (${t.battery_status})`;
  els.battBar.style.width = `${t.battery_percent}%`;
}

// Poll telemetry every 8 seconds
setInterval(async () => {
  try {
    const res = await fetch("/api/telemetry");
    const t = await res.json();
    renderTelemetry(t);
  } catch (e) {}
}, 8000);

function renderTasks() {
  const pendingCount = state.tasks.filter((t) => t.status === "pending").length;
  els.taskCountTag.textContent = `${pendingCount} PENDING`;

  if (state.tasks.length === 0) {
    els.taskList.innerHTML = `<div class="empty-hint">ไม่มีรายการงานค้าง</div>`;
    return;
  }

  els.taskList.innerHTML = state.tasks
    .map(
      (t) => `
    <div class="hud-card-item ${t.status === "completed" ? "completed" : ""}">
      <div class="item-left">
        <input
          type="checkbox"
          class="item-check"
          ${t.status === "completed" ? "checked" : ""}
          onchange="toggleTaskComplete(${t.id}, '${t.status}')"
        />
        <div>
          <div>
            <span class="priority-tag ${t.priority || "normal"}">${t.priority || "normal"}</span>
            <span>${escapeHtml(t.title)}</span>
          </div>
          ${t.due_time ? `<div class="mono-tag">🕒 ${escapeHtml(t.due_time)}</div>` : ""}
        </div>
      </div>
      <button class="del-item-btn" onclick="deleteTask(${t.id})" title="ลบงาน">✕</button>
    </div>
  `
    )
    .join("");
}

function renderMemories() {
  els.memoryCountTag.textContent = `${state.memories.length} RECORDS`;

  if (state.memories.length === 0) {
    els.memoryList.innerHTML = `<div class="empty-hint">ยังไม่มีข้อมูลในคลังความทรงจำ</div>`;
    return;
  }

  els.memoryList.innerHTML = state.memories
    .map(
      (m) => `
    <div class="hud-card-item">
      <div class="item-left">
        <div>
          <span class="cat-tag">${escapeHtml(m.category || "general")}</span>
          <span>${escapeHtml(m.content)}</span>
        </div>
      </div>
      <button class="del-item-btn" onclick="deleteMemory(${m.id})" title="ลบความจำ">✕</button>
    </div>
  `
    )
    .join("");
}

function renderMessages() {
  els.chatStream.innerHTML = "";
  state.messages.forEach((m) => {
    let tools = [];
    try {
      tools = JSON.parse(m.tools_used || "[]");
    } catch (e) {}
    appendMessageUI(m.role, m.content, tools, false);
  });
  els.chatStream.scrollTop = els.chatStream.scrollHeight;
}

function appendMessageUI(role, content, toolsUsed = [], animate = true) {
  const row = document.createElement("div");
  row.className = `msg-row ${role}`;

  const sender = document.createElement("div");
  sender.className = "msg-sender";
  sender.textContent = role === "user" ? (state.settings.user_title || "COMMANDER").toUpperCase() : "J.A.R.V.I.S. // AI CORE";
  row.appendChild(sender);

  if (toolsUsed && toolsUsed.length > 0) {
    const toolsWrap = document.createElement("div");
    toolsWrap.className = "msg-tools";
    toolsUsed.forEach((t) => {
      const badge = document.createElement("span");
      badge.className = "tool-badge";
      badge.textContent = `⚡ ${t.name}`;
      toolsWrap.appendChild(badge);
      logToolExecution(t);
    });
    row.appendChild(toolsWrap);
  }

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.innerHTML = formatSimpleMarkdown(content);
  row.appendChild(bubble);

  els.chatStream.appendChild(row);
  els.chatStream.scrollTop = els.chatStream.scrollHeight;
}

function logToolExecution(t) {
  const empty = els.toolLogList.querySelector(".empty-hint");
  if (empty) empty.remove();

  const item = document.createElement("div");
  item.className = "tool-log-entry";
  const timeStr = new Date().toTimeString().split(" ")[0];
  item.innerHTML = `<span class="mono-tag">[${timeStr}]</span> <span class="tool-name">${escapeHtml(
    t.name
  )}</span>(${escapeHtml(JSON.stringify(t.args || {}))})`;
  els.toolLogList.prepend(item);
}

// =====================================================================
// 3. CHAT SUBMISSION & VOICE OUTPUT (TTS)
// =====================================================================

async function sendChatMessage(textOverride) {
  const msg = (textOverride !== undefined ? textOverride : els.chatInput.value).trim();
  if (!msg) return;

  els.chatInput.value = "";
  appendMessageUI("user", msg, []);
  setReactorMode("THINKING", "J.A.R.V.I.S. กำลังประมวลผลและเชื่อมต่อ Tools...");

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: msg }),
    });
    const data = await res.json();

    if (data.tasks) {
      state.tasks = data.tasks;
      renderTasks();
    }
    if (data.memories) {
      state.memories = data.memories;
      renderMemories();
    }
    if (data.telemetry) {
      renderTelemetry(data.telemetry);
    }

    const reply = data.reply || "ดำเนินการเรียบร้อยครับ";
    appendMessageUI("assistant", reply, data.tools_used || []);
    speakResponse(reply);
  } catch (err) {
    appendMessageUI("assistant", `⚠️ เกิดข้อผิดพลาดในการเชื่อมต่อ: ${err.message}`, []);
    setReactorMode("STANDBY", "พร้อมรับคำสั่ง");
  }
}

function onSpeechFinished() {
  setReactorMode("STANDBY", state.handsFree ? "🎬 โหมด Hands-Free: กำลังเปิดไมค์รอรับคำสั่งถัดไป..." : "พร้อมรับคำสั่ง (คลิกที่วงแหวน Arc Reactor หรือปุ่ม 🎙️ เพื่อพูด)");
  if (state.handsFree && !state.isListening) {
    setTimeout(() => {
      if (state.handsFree && state.reactorState === "STANDBY" && !state.isListening) {
        startListeningNow();
      }
    }, 600);
  }
}

async function speakResponse(text) {
  const mode = state.settings.voice_mode || "browser";
  if (mode === "muted" || mode === "macos_say") {
    onSpeechFinished();
    return;
  }

  const cleanText = text.replace(/[*#`_~>•]/g, "").slice(0, 500);

  if (mode === "openai_tts") {
    try {
      setReactorMode("SPEAKING", "J.A.R.V.I.S. กำลังพูดตอบกลับ (OpenAI Neural Voice)...");
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: cleanText }),
      });
      if (!res.ok) throw new Error("TTS fallback");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => onSpeechFinished();
      audio.onerror = () => onSpeechFinished();
      await audio.play();
      return;
    } catch (e) {
      // Fallback to browser TTS if OpenAI TTS fails
    }
  }

  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(cleanText);
    const hasThai = /[\u0E00-\u0E7F]/.test(cleanText);
    utter.lang = hasThai ? "th-TH" : "en-GB";
    utter.rate = 1.05;
    utter.onstart = () => setReactorMode("SPEAKING", "J.A.R.V.I.S. กำลังพูดตอบกลับ...");
    utter.onend = () => onSpeechFinished();
    utter.onerror = () => onSpeechFinished();
    window.speechSynthesis.speak(utter);
  } else {
    onSpeechFinished();
  }
}

// =====================================================================
// 4. SPEECH-TO-TEXT (MICROPHONE VOICE INPUT & HANDS-FREE)
// =====================================================================

function initSpeechRecognition() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) return null;

  const rec = new SpeechRec();
  rec.continuous = false;
  rec.interimResults = true;

  rec.onstart = () => {
    state.isListening = true;
    els.micBtn.classList.add("active");
    playHudSound("listen");
    setReactorMode("LISTENING", `🎙️ กำลังฟังเสียงของคุณ (${state.sttLang})... พูดสั่งงานได้เลยครับ`);
  };

  rec.onresult = (event) => {
    let transcript = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript;
    }
    els.chatInput.value = transcript;
    if (event.results[event.results.length - 1].isFinal) {
      playHudSound("process");
      sendChatMessage(transcript);
    }
  };

  rec.onerror = () => {
    state.isListening = false;
    els.micBtn.classList.remove("active");
    setReactorMode("STANDBY", "พร้อมรับคำสั่ง");
  };

  rec.onend = () => {
    state.isListening = false;
    els.micBtn.classList.remove("active");
    if (state.reactorState === "LISTENING") {
      setReactorMode("STANDBY", "พร้อมรับคำสั่ง");
    }
  };

  return rec;
}

function startListeningNow() {
  if (!state.recognition) {
    state.recognition = initSpeechRecognition();
  }
  if (!state.recognition) {
    alert("เบราว์เซอร์ของคุณไม่รองรับการสั่งงานด้วยเสียง (แนะนำให้เปิดด้วย Google Chrome ครับ)");
    return;
  }
  initMicVisualizer();
  if (state.isListening) {
    state.recognition.stop();
  } else {
    window.speechSynthesis?.cancel();
    state.recognition.lang = state.sttLang;
    try {
      state.recognition.start();
    } catch (e) {}
  }
}

els.micBtn.addEventListener("click", startListeningNow);
els.reactorWrapper.addEventListener("click", startListeningNow);

const handsFreeBtn = document.getElementById("handsFreeBtn");
const handsFreeLabel = document.getElementById("handsFreeLabel");
if (handsFreeBtn) {
  handsFreeBtn.addEventListener("click", () => {
    state.handsFree = !state.handsFree;
    handsFreeBtn.classList.toggle("active", state.handsFree);
    handsFreeLabel.textContent = state.handsFree ? "ON" : "OFF";
    if (state.handsFree) {
      playHudSound("boot");
      const title = state.settings.user_title || "Sir";
      speakResponse(`ระบบ Hands-Free ออนไลน์แล้วครับ ${title} สั่งงานด้วยเสียงได้เลยครับ`);
    } else {
      if (state.isListening && state.recognition) state.recognition.stop();
      setReactorMode("STANDBY", "ปิดโหมด Hands-Free แล้ว");
    }
  });
}

els.sttLangBtn.addEventListener("click", async () => {
  state.sttLang = state.sttLang === "th-TH" ? "en-US" : "th-TH";
  els.sttLangBtn.textContent = state.sttLang.startsWith("th") ? "TH" : "EN";
  await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stt_lang: state.sttLang }),
  });
});

// =====================================================================
// 5. TASKS, MEMORIES & SETTINGS HANDLERS
// =====================================================================

els.sendBtn.addEventListener("click", () => sendChatMessage());
els.chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendChatMessage();
});

els.clearChatBtn.addEventListener("click", async () => {
  await fetch("/api/clear_chat", { method: "POST" });
  state.messages = [];
  els.chatStream.innerHTML = "";
  appendMessageUI("assistant", "ล้างประวัติการสนทนาเรียบร้อยแล้วครับ พร้อมรับคำสั่งใหม่ครับ", []);
});

document.querySelectorAll(".protocol-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const prompt = btn.getAttribute("data-prompt");
    if (prompt) sendChatMessage(prompt);
  });
});

els.addTaskForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = els.newTaskTitle.value.trim();
  const priority = els.newTaskPriority.value;
  if (!title) return;
  els.newTaskTitle.value = "";
  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "add", title, priority }),
  });
  const data = await res.json();
  state.tasks = data.tasks || [];
  renderTasks();
});

window.toggleTaskComplete = async (id, currentStatus) => {
  if (currentStatus === "completed") return;
  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "complete", task_id: id }),
  });
  const data = await res.json();
  state.tasks = data.tasks || [];
  renderTasks();
};

window.deleteTask = async (id) => {
  const res = await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "delete", task_id: id }),
  });
  const data = await res.json();
  state.tasks = data.tasks || [];
  renderTasks();
};

els.addMemoryForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const content = els.newMemoryContent.value.trim();
  const category = els.newMemoryCategory.value;
  if (!content) return;
  els.newMemoryContent.value = "";
  const res = await fetch("/api/memories", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "save", content, category }),
  });
  const data = await res.json();
  state.memories = data.memories || [];
  renderMemories();
});

window.deleteMemory = async (id) => {
  const res = await fetch("/api/memories", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action: "delete", memory_id: id }),
  });
  const data = await res.json();
  state.memories = data.memories || [];
  renderMemories();
};

// Voice mode cycle button
els.voiceMuteBtn.addEventListener("click", async () => {
  const modes = ["browser", "openai_tts", "macos_say", "muted"];
  const cur = state.settings.voice_mode || "browser";
  const next = modes[(modes.indexOf(cur) + 1) % modes.length];
  window.speechSynthesis?.cancel();
  const res = await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ voice_mode: next }),
  });
  const data = await res.json();
  state.settings = data.settings;
  renderHeaderSettings();
});

// Settings Modal
function openSettings() {
  const s = state.settings;
  els.cfgProvider.value = s.provider || "openai";
  els.cfgOpenaiKey.value = s.openai_api_key || "";
  els.cfgOpenaiModel.value = s.openai_model || "gpt-4o";
  els.cfgAnthropicKey.value = s.anthropic_api_key || "";
  els.cfgAnthropicModel.value = s.anthropic_model || "claude-3-7-sonnet-latest";
  els.cfgUserTitle.value = s.user_title || "Sir";
  els.cfgCity.value = s.city || "Bangkok";
  els.cfgVoiceMode.value = s.voice_mode || "browser";
  els.cfgOpenaiVoice.value = s.openai_voice || "onyx";
  els.settingsModal.classList.remove("hidden");
}

function closeSettings() {
  els.settingsModal.classList.add("hidden");
}

els.openSettingsBtn.addEventListener("click", openSettings);
els.closeSettingsBtn.addEventListener("click", closeSettings);
els.cancelSettingsBtn.addEventListener("click", closeSettings);

els.settingsForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    provider: els.cfgProvider.value,
    openai_api_key: els.cfgOpenaiKey.value.trim(),
    openai_model: els.cfgOpenaiModel.value,
    anthropic_api_key: els.cfgAnthropicKey.value.trim(),
    anthropic_model: els.cfgAnthropicModel.value,
    user_title: els.cfgUserTitle.value.trim() || "Sir",
    city: els.cfgCity.value.trim() || "Bangkok",
    voice_mode: els.cfgVoiceMode.value,
    openai_voice: els.cfgOpenaiVoice.value,
  };

  const res = await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  state.settings = data.settings;
  renderHeaderSettings();
  closeSettings();
});

// Utility formatters
function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatSimpleMarkdown(text) {
  let safe = escapeHtml(text);
  safe = safe.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  safe = safe.replace(/`([^`]+)`/g, "<code>$1</code>");
  return safe;
}

// Initialize on page load
loadInitialState();
