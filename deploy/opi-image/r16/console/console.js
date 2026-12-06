"use strict";

const byId = id => document.getElementById(id);
const client = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, "0")).join("");

const MODEL_DEFAULTS = {
  dashscope: "qwen3.8-flash",
  ark: "",
  zhipu: "glm-4.6v-flash",
  deepseek: "deepseek-flash",
  openrouter: "openrouter/free",
  compatible: "",
};
const PROVIDER_LABELS = {
  dashscope: "阿里千问",
  ark: "火山方舟",
  zhipu: "智谱 GLM",
  deepseek: "DeepSeek",
  openrouter: "OpenRouter",
  compatible: "自定义模型",
  brain: "大脑",
  local: "离线快捷",
  small: "小脑",
  vision: "视觉",
  eyes: "看图",
  mission: "Agent 任务",
  clock: "本机时间",
  body_state: "机身状态",
  voice_mode: "语音设置",
};
const TTS_DEFAULTS = {
  edge: ["", "zh-CN-XiaoxiaoNeural"],
  zhipu: ["glm-tts", "female"],
  siliconflow: ["FunAudioLLM/CosyVoice2-0.5B", "FunAudioLLM/CosyVoice2-0.5B:anna"],
  compatible: ["", ""],
};
const LIFE_STATES = {
  OFF: "未上力",
  WAKING: "醒来中",
  IDLE: "待机发呆",
  ATTENDING: "正在倾听",
  PLAYING: "活动中",
  RESTING: "休息中",
  SLEEPING: "深睡中",
  FALLEN: "已跌倒",
  TIRED: "电量偏低",
};
const MISSION_STATES = {
  proposed: "待开始",
  running: "执行中",
  paused: "已暂停",
  done: "已完成",
  failed: "未完成",
  cancelled: "已取消",
};
const STEP_MARKS = { pending: "·", running: "▶", done: "✓", failed: "✗" };
const KEYS = {
  w: "forward", s: "back", a: "left", d: "right", q: "turn-left", e: "turn-right",
  ArrowUp: "forward", ArrowDown: "back", ArrowLeft: "turn-left", ArrowRight: "turn-right",
};

let activeTab = "control";
let servoGroup = "all";
let status = {};
let aiState = {};
let sequence = 0;
let armed = false;
let activeDrive = null; // { mode: "dir"|"stick", dir?, vx?, vy?, vyaw?, input }
let driveTimer = null;
let activeHeadDrive = null; // { neck_pitch, head_pitch, head_yaw, head_roll, input }
let headDriveTimer = null;
let watching = false;
let videoUrl = null;
let photoUrl = null;
let cameraVersion = 0;
let lastDialogKey = "";
let settingsLoaded = false;
let volDragging = false;
let toastTimer = null;
let expressionsRenderedKey = "";
let actionsRenderedKey = "";

function esc(value) {
  return String(value ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function showToast(text, isError = false) {
  const el = byId("toast");
  if (!el) return;
  el.textContent = text;
  el.classList.toggle("error", isError);
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, isError ? 3400 : 2100);
}

function setCommandMessage(text, isError = false) {
  const el = byId("command-result");
  if (!el) return;
  el.textContent = text;
  el.classList.toggle("error", isError);
}

async function apiPost(url, data, keepalive = false) {
  const res = await fetch(url, {
    method: "POST",
    keepalive,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data || {}),
  });
  let payload = {};
  try { payload = await res.json(); } catch {}
  if (!res.ok || payload.ok === false) {
    throw new Error(payload.reason || `请求失败 (${res.status})`);
  }
  return payload;
}

function postConsole(path, data, keepalive = false) {
  return apiPost("/api/console/" + path, data, keepalive);
}

function command(action, extra = {}, keepalive = false) {
  const seq = Number.isInteger(extra.sequence) ? extra.sequence : ++sequence;
  return postConsole("action", { action, client, ...extra, sequence: seq }, keepalive);
}

function formatTime(epoch) {
  if (!Number.isFinite(epoch)) return "";
  return new Date(epoch * 1000).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function formatUptime(seconds) {
  if (!Number.isFinite(seconds)) return "—";
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (d > 0) return `${d} 天 ${h} 小时`;
  if (h > 0) return `${h} 小时 ${m} 分钟`;
  return `${m} 分钟`;
}

function updateDuckNameUI(name) {
  if (!name) return;
  byId("brand-name").textContent = name;
  document.title = `${name} · DuckBuddy 控制台`;
  const chatInput = byId("chat-input");
  if (chatInput) chatInput.placeholder = `对 ${name} 说点什么，或下达任务指令…`;
}

/* ── Tab Switching ─────────────────────────────────────────────────── */
function switchTab(tab, updateHash = true) {
  if (!["control", "ai", "monitor", "settings"].includes(tab)) tab = "control";
  activeTab = tab;
  for (const el of document.querySelectorAll(".tab-view")) {
    const show = el.id === `tab-${tab}`;
    el.hidden = !show;
    el.classList.toggle("active", show);
  }
  for (const btn of document.querySelectorAll("[data-tab]")) {
    const isActive = btn.dataset.tab === tab;
    btn.classList.toggle("active", isActive);
    btn.setAttribute("aria-selected", String(isActive));
  }
  if (updateHash && location.hash !== "#" + tab) {
    history.replaceState(null, "", "#" + tab);
  }
  if (tab === "ai") pollAI(true);
  if (tab === "monitor") pollConsole(true);
  if (tab === "settings" && !settingsLoaded) loadSettings();
}

for (const btn of document.querySelectorAll("[data-tab]")) {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
}
window.addEventListener("hashchange", () => {
  const hash = location.hash.replace(/^#/, "");
  if (["control", "ai", "monitor", "settings"].includes(hash)) switchTab(hash, false);
});

/* ── Sub-tabs (Actions / Expressions) ──────────────────────────────── */
for (const btn of document.querySelectorAll("[data-subtab]")) {
  btn.addEventListener("click", () => {
    const target = btn.dataset.subtab;
    for (const other of document.querySelectorAll("[data-subtab]")) {
      const on = other === btn;
      other.classList.toggle("active", on);
      other.setAttribute("aria-selected", String(on));
    }
    byId("subtab-actions").hidden = target !== "actions";
    byId("subtab-expressions").hidden = target !== "expressions";
  });
}

/* ── Control: Actions & Expressions ────────────────────────────────── */
function renderExpressions(expressions) {
  const list = Array.isArray(expressions) ? expressions : [];
  const key = list.map(x => x.id).join(",");
  const online = Boolean(status.online);
  const host = byId("subtab-expressions");
  if (key !== expressionsRenderedKey) {
    expressionsRenderedKey = key;
    host.replaceChildren();
    for (const item of list) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "action-chip" + (item.kind === "sound" ? " is-sound" : "");
      btn.dataset.expression = item.id;
      const sub = item.kind === "sound" ? "语音叫声" : item.kind === "mouth" ? "嘴部动作" : "头颈表情";
      btn.innerHTML = `<span>${esc(item.label)}</span><small>${sub}</small>`;
      btn.addEventListener("click", () => triggerExpression(item.id, item.label, btn));
      host.appendChild(btn);
    }
  }
  for (const btn of host.querySelectorAll("[data-expression]")) {
    btn.disabled = !online;
  }
}

async function triggerExpression(id, label, btn) {
  btn.classList.add("fired");
  setTimeout(() => btn.classList.remove("fired"), 450);
  try {
    await command("express", { expression: id });
    setCommandMessage(`已触发表情：${label}`);
    showToast(`已触发「${label}」`);
  } catch (error) {
    setCommandMessage(error.message, true);
    showToast(error.message, true);
  }
}

function renderActionsCatalog() {
  const catalog = Array.isArray(status.action_catalog) ? status.action_catalog : [];
  const modes = status.modes || {};
  const currentMode = modes.current || status.mode || "walk";
  const roller = modes.roller || {};
  const isRoller = currentMode === "roller";

  // Update mode bar
  byId("mode-title").textContent = isRoller ? "运动模式：轮滑" : "运动模式：步行";
  byId("mode-hint").textContent = isRoller
    ? "轮滑模式下不加载独立站立策略，叼取槽位自动切换为轮滑下蹲"
    : roller.available
      ? "检测到轮滑模型，可随时切入轮滑模式（切换时会先平稳回中）"
      : (roller.reason || "当前仅启用步行策略，放入 roller.onnx 后自动解锁轮滑模式");

  for (const btn of document.querySelectorAll("[data-mode]")) {
    const m = btn.dataset.mode;
    const isActive = m === currentMode;
    btn.classList.toggle("active", isActive);
    btn.classList.toggle("is-roller", m === "roller");
    if (m === "roller") {
      const canSwitch = Boolean(roller.available && status.ready);
      btn.disabled = !canSwitch && !isActive;
      btn.innerHTML = canSwitch || isActive
        ? "轮滑"
        : `轮滑 <span class="mode-tag">${roller.state === "needs_config" ? "需配置" : "未装模型"}</span>`;
      btn.title = roller.reason || "";
    } else {
      btn.disabled = !status.ready && !isActive;
      btn.textContent = "步行";
    }
  }

  const available = catalog.filter(item => item.available);
  const unavailable = catalog.filter(item => !item.available);
  const extraUnavailable = [];
  if (!roller.available && currentMode !== "roller") {
    extraUnavailable.push({
      label: "轮滑模式",
      model_state: roller.state || "missing",
      reason: roller.reason || "未安装轮滑模型 (roller.onnx)",
    });
  }
  const allUnavailable = [...extraUnavailable, ...unavailable];

  const key = JSON.stringify({
    online: Boolean(status.online),
    ready: Boolean(status.ready),
    mode: currentMode,
    a: available.map(x => [x.id, x.label, x.sub]),
    u: allUnavailable.map(x => [x.label, x.model_state, x.reason]),
  });
  if (key === actionsRenderedKey) return;
  actionsRenderedKey = key;

  const availHost = byId("action-grid-available");
  availHost.replaceChildren();
  if (available.length) {
    byId("action-summary").textContent = `当前已加载 ${available.length} 项可直接执行的动作`;
    for (const item of available) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "action-chip";
      btn.dataset.action = item.id;
      btn.innerHTML = `<span>${esc(item.label)}</span><small>${esc(item.sub)}</small>`;
      btn.addEventListener("click", () => runAction(item.id, item.label));
      availHost.appendChild(btn);
    }
  } else {
    byId("action-summary").textContent = status.online ? "等待动作模型就绪" : "控制服务未运行，连接后将自动列出可用动作";
    availHost.innerHTML = '<p class="empty-inline" style="grid-column:1/-1">暂无可直接触发的动作模型，请确认 robotd 已启动并加载策略。</p>';
  }

  const drawer = byId("action-unavailable-drawer");
  const unavailHost = byId("action-grid-unavailable");
  if (!allUnavailable.length) {
    drawer.hidden = true;
  } else {
    drawer.hidden = false;
    byId("action-unavailable-summary").textContent = `更多扩展能力 · 当前未加载/未启用 (${allUnavailable.length})`;
    const badgeMap = {
      missing: ["未装模型", ""],
      unconfigured: ["未启用", ""],
      needs_config: ["需改配置", "warn"],
      configured: ["待加载", "warn"],
      mode_unavailable: ["当前模式不用", ""],
    };
    unavailHost.innerHTML = allUnavailable.map(item => {
      const [badge, cls] = badgeMap[item.model_state] || ["不可用", ""];
      return `
        <div class="unavailable-item">
          <div class="unavailable-head">
            <span>${esc(item.label)}</span>
            <span class="unavailable-badge ${cls}">${esc(badge)}</span>
          </div>
          <p class="unavailable-reason">${esc(item.reason || "当前未加载对应策略模型")}</p>
        </div>`;
    }).join("");
  }
}

function refreshControlButtons() {
  const canWalk = Boolean(status.actions?.walk);
  const isRoller = (status.modes?.current || status.mode) === "roller";
  byId("drive-heading").textContent = isRoller ? "轮滑遥控" : "行走遥控";
  const walkBtn = byId("walk-toggle");
  walkBtn.disabled = !canWalk;
  walkBtn.classList.toggle("active", armed);
  walkBtn.textContent = armed ? (isRoller ? "关闭轮滑" : "关闭行走") : (isRoller ? "启用轮滑" : "启用行走");

  const zone = byId("joystick-zone");
  zone.classList.toggle("disabled", !(armed && canWalk));
  zone.classList.toggle("active", Boolean(armed && canWalk && activeDrive));

  byId("drive-status").textContent = !canWalk
    ? "控制服务或主步态模型未就绪"
    : armed
      ? `${isRoller ? "轮滑" : "行走"}已启用 · 拖动摇杆移动，松手回中即停`
      : `点右侧「${isRoller ? "启用轮滑" : "启用行走"}」后即可拖动摇杆遥控`;

  for (const btn of document.querySelectorAll(".gamepad-footer [data-action]")) {
    const name = btn.dataset.action;
    const ok = name === "relax" ? Boolean(status.online) : Boolean(status.actions?.[name]);
    btn.disabled = !ok;
    btn.title = ok ? "" : "控制服务或该动作模型未就绪";
  }
  for (const btn of document.querySelectorAll("[data-direction]")) {
    btn.disabled = !(armed && canWalk);
    btn.classList.toggle("pressed", Boolean(activeDrive && activeDrive.dir === btn.dataset.direction));
  }
  const headZone = byId("head-joystick-zone");
  if (headZone) {
    headZone.classList.toggle("disabled", !status.online);
    headZone.classList.toggle("active", Boolean(status.online && activeHeadDrive));
  }
  const headCenter = byId("head-center");
  if (headCenter) headCenter.disabled = !status.online;
  for (const btn of document.querySelectorAll("[data-mouth]")) {
    btn.disabled = !status.online;
  }
  renderActionsCatalog();
  renderExpressions(status.expressions);
}

/* ── Relax Modal ───────────────────────────────────────────────────── */
let pendingRelax = null;
function openRelaxModal() {
  byId("confirm-modal").hidden = false;
  return new Promise(resolve => { pendingRelax = resolve; });
}
function closeRelaxModal(confirmed) {
  byId("confirm-modal").hidden = true;
  if (pendingRelax) {
    const fn = pendingRelax;
    pendingRelax = null;
    fn(confirmed);
  }
}
byId("modal-cancel").addEventListener("click", () => closeRelaxModal(false));
byId("modal-confirm").addEventListener("click", () => closeRelaxModal(true));
byId("confirm-modal").addEventListener("click", e => {
  if (e.target === byId("confirm-modal")) closeRelaxModal(false);
});

async function runAction(actionName, label) {
  if (actionName === "relax") {
    const ok = await openRelaxModal();
    if (!ok) return;
  }
  stopDrive(false);
  try {
    await command(actionName);
    if (actionName === "walk") {
      armed = true;
      status.controls = true;
    } else {
      armed = false;
    }
    setCommandMessage(`已执行：${label}`);
    showToast(`已发送「${label}」`);
    pollConsole(true);
  } catch (error) {
    setCommandMessage(error.message, true);
    showToast(error.message, true);
  } finally {
    refreshControlButtons();
  }
}

for (const btn of document.querySelectorAll(".gamepad-footer [data-action]")) {
  btn.addEventListener("click", () => {
    const label = btn.querySelector("span")?.textContent || btn.textContent.trim();
    runAction(btn.dataset.action, label);
  });
}

for (const btn of document.querySelectorAll("[data-mode]")) {
  btn.addEventListener("click", async () => {
    const target = btn.dataset.mode;
    const current = status.modes?.current || status.mode || "walk";
    if (target === current) return;
    stopDrive(false);
    armed = false;
    try {
      await command("set_mode", { mode: target });
      const label = target === "roller" ? "轮滑模式" : "步行模式";
      setCommandMessage(`已切换至${label}`);
      showToast(`已切换至${label}`);
      pollConsole(true);
    } catch (error) {
      setCommandMessage(error.message, true);
      showToast(error.message, true);
    }
  });
}

byId("walk-toggle").addEventListener("click", () => {
  if (armed) runAction("walk_off", "关闭行走");
  else runAction("walk", "启用行走");
});

for (const btn of document.querySelectorAll("[data-mouth]")) {
  btn.addEventListener("click", async () => {
    try {
      await command("mouth", { open: Number(btn.dataset.mouth) });
      setCommandMessage(`嘴巴：${btn.textContent.trim()}`);
    } catch (error) {
      setCommandMessage(error.message, true);
    }
  });
}

/* ── Continuous Virtual Head Analog Joystick ───────────────────────── */
const headJoystickZone = byId("head-joystick-zone");
const headJoystickKnob = byId("head-joystick-knob");
let headPointerId = null;

function updateHeadStickTelemetry(yaw = 0, pitch = 0) {
  const el = byId("head-stick-vector");
  if (el) el.textContent = `yaw ${yaw.toFixed(2)} · pitch ${pitch.toFixed(2)}`;
}

function resetHeadJoystickVisual() {
  if (headJoystickZone) headJoystickZone.classList.remove("dragging", "active");
  if (headJoystickKnob) headJoystickKnob.style.transform = "translate3d(0, 0, 0)";
  updateHeadStickTelemetry(0, 0);
}

function stopHeadDrive(center = false, { sendHold = true } = {}) {
  const prev = activeHeadDrive;
  clearTimeout(headDriveTimer);
  headDriveTimer = null;
  activeHeadDrive = null;
  headPointerId = null;
  if (headJoystickZone) headJoystickZone.classList.remove("dragging", "active");
  if (center) {
    resetHeadJoystickVisual();
    if (status.online) {
      command("head", { neck_pitch: 0, head_pitch: 0, head_yaw: 0, head_roll: 0, start: true, sequence: ++sequence })
        .then(() => setCommandMessage("头部视角已归中"))
        .catch(err => setCommandMessage(err.message, true));
    }
  } else if (sendHold && prev && prev.sessionEpoch != null && status.online) {
    // Hold exact aimed gaze on finger/mouse release, strictly fenced to pointer-down `session_epoch`!
    command("head", {
      neck_pitch: prev.neck_pitch,
      head_pitch: prev.head_pitch,
      head_yaw: prev.head_yaw,
      head_roll: prev.head_roll,
      session_epoch: prev.sessionEpoch,
      sequence: ++sequence,
    }).catch(() => {});
  }
  refreshControlButtons();
}

function pumpHeadDrive() {
  if (!activeHeadDrive || !status.online) {
    stopHeadDrive(false, { sendHold: false });
    return;
  }
  const current = activeHeadDrive;
  const payload = {
    neck_pitch: current.neck_pitch,
    head_pitch: current.head_pitch,
    head_yaw: current.head_yaw,
    head_roll: current.head_roll,
    sequence: ++sequence,
  };
  if (current.sessionEpoch == null) {
    payload.start = true;
  } else {
    payload.session_epoch = current.sessionEpoch;
  }
  command("head", payload).then(res => {
    if (activeHeadDrive !== current) return;
    if (current.sessionEpoch == null && Number.isInteger(res?.exec_epoch)) {
      current.sessionEpoch = res.exec_epoch;
    }
    headDriveTimer = setTimeout(pumpHeadDrive, 60);
  }).catch(error => {
    if (activeHeadDrive !== current) return;
    // Never send another head RPC after rejection (e.g. voice/web emergency stop)!
    stopHeadDrive(false, { sendHold: false });
    setCommandMessage(error.message, true);
    showToast(error.message, true);
  });
}

function applyHeadStickPosition(clientX, clientY) {
  if (!headJoystickZone || !headJoystickKnob) return;
  const rect = headJoystickZone.getBoundingClientRect();
  const cx = rect.left + rect.width / 2;
  const cy = rect.top + rect.height / 2;
  const maxR = Math.max(20, rect.width / 2 - headJoystickKnob.offsetWidth / 2 - 4);
  let dx = clientX - cx;
  let dy = clientY - cy;
  const dist = Math.hypot(dx, dy);
  if (dist > maxR) {
    dx = (dx / dist) * maxR;
    dy = (dy / dist) * maxR;
  }
  headJoystickKnob.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;

  const normX = dx / maxR; // +right
  const normY = -dy / maxR; // +up
  const mag = Math.hypot(normX, normY);
  const neckPitch = 0; // Pure head rotation only — zero neck coupling!
  let headPitch = 0;
  let headYaw = 0;
  let gazePitch = 0;
  if (mag >= 0.05) {
    // Pure head physical-radian span (aligned with robotd standing direct-head envelope & sitstand):
    // ±1.15 rad (±66°) yaw, ±0.68 rad (±39°) pitch, zero neck coupling. MJCF signs: +yaw = left, -head_pitch = up.
    headYaw = Number((-normX * 1.15).toFixed(3));
    headPitch = Number((-normY * 0.68).toFixed(3));
    gazePitch = Number((normY * 0.68).toFixed(3));
  }
  updateHeadStickTelemetry(headYaw, gazePitch);
  if (activeHeadDrive) {
    activeHeadDrive.neck_pitch = neckPitch;
    activeHeadDrive.head_pitch = headPitch;
    activeHeadDrive.head_yaw = headYaw;
    activeHeadDrive.head_roll = 0;
  }
}

if (headJoystickZone) {
  headJoystickZone.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    if (!status.online) {
      showToast("控制服务未在线，暂无法调节头部视角", true);
      return;
    }
    event.preventDefault();
    headPointerId = event.pointerId;
    headJoystickZone.setPointerCapture(event.pointerId);
    headJoystickZone.classList.add("dragging", "active");
    clearTimeout(headDriveTimer);
    activeHeadDrive = { neck_pitch: 0, head_pitch: 0, head_yaw: 0, head_roll: 0, input: event.pointerId, sessionEpoch: null };
    applyHeadStickPosition(event.clientX, event.clientY);
    refreshControlButtons();
    pumpHeadDrive();
  });

  headJoystickZone.addEventListener("pointermove", event => {
    if (event.pointerId !== headPointerId) return;
    event.preventDefault();
    applyHeadStickPosition(event.clientX, event.clientY);
  });

  for (const evName of ["pointerup", "pointercancel", "lostpointercapture"]) {
    headJoystickZone.addEventListener(evName, event => {
      if (event.pointerId === headPointerId) {
        stopHeadDrive(false);
      }
    });
  }
}

const headCenterBtn = byId("head-center");
if (headCenterBtn) {
  headCenterBtn.addEventListener("click", () => stopHeadDrive(true));
}

/* ── Continuous Virtual Joystick & Turn Drive ──────────────────────── */
function updateStickTelemetry(vx = 0, vy = 0, vyaw = 0) {
  byId("stick-vector").textContent = `vx ${vx.toFixed(2)} · vy ${vy.toFixed(2)} · yaw ${vyaw.toFixed(2)}`;
}

function resetJoystickVisual() {
  const zone = byId("joystick-zone");
  const knob = byId("joystick-knob");
  zone.classList.remove("dragging");
  knob.style.transform = "translate3d(0, 0, 0)";
  updateStickTelemetry(0, 0, 0);
}

function stopDrive(force = false) {
  const wasDriving = activeDrive !== null;
  clearTimeout(driveTimer);
  driveTimer = null;
  activeDrive = null;
  if (force && activeHeadDrive) {
    clearTimeout(headDriveTimer);
    headDriveTimer = null;
    activeHeadDrive = null;
    headPointerId = null;
    if (headJoystickZone) headJoystickZone.classList.remove("dragging", "active");
  }
  resetJoystickVisual();
  refreshControlButtons();
  if (wasDriving || force) {
    command("stop", { sequence: ++sequence, emergency: Boolean(force) }, true).catch(err => setCommandMessage(err.message, true));
    if (force) showToast("已发送急停指令");
  }
}

function pumpDrive() {
  if (!activeDrive || !armed || !status.actions?.walk) {
    stopDrive(false);
    return;
  }
  const current = activeDrive;
  const payload = current.mode === "dir"
    ? { direction: current.dir, sequence: ++sequence }
    : { vx: current.vx, vy: current.vy, vyaw: current.vyaw || 0, sequence: ++sequence };
  command("move", payload).then(() => {
    if (activeDrive === current) {
      driveTimer = setTimeout(pumpDrive, 60);
    }
  }).catch(error => {
    if (activeDrive !== current) return;
    stopDrive(false);
    setCommandMessage(error.message, true);
    showToast(error.message, true);
  });
}

function startDirectionDrive(dir, input) {
  if (!armed || !status.actions?.walk) {
    showToast("请先点「启用行走」", true);
    return;
  }
  clearTimeout(driveTimer);
  activeDrive = { mode: "dir", dir, input };
  const previewVec = {
    forward: [0.26, 0, 0], back: [-0.20, 0, 0], left: [0, 0.28, 0], right: [0, -0.28, 0],
    "turn-left": [0, 0, 1.10], "turn-right": [0, 0, -1.10],
  }[dir] || [0, 0, 0];
  updateStickTelemetry(...previewVec);
  refreshControlButtons();
  pumpDrive();
}

const joystickZone = byId("joystick-zone");
const joystickKnob = byId("joystick-knob");
let stickPointerId = null;

function applyStickPosition(clientX, clientY) {
  const rect = joystickZone.getBoundingClientRect();
  const cx = rect.left + rect.width / 2;
  const cy = rect.top + rect.height / 2;
  const maxR = Math.max(24, rect.width / 2 - joystickKnob.offsetWidth / 2 - 4);
  let dx = clientX - cx;
  let dy = clientY - cy;
  const dist = Math.hypot(dx, dy);
  if (dist > maxR) {
    dx = (dx / dist) * maxR;
    dy = (dy / dist) * maxR;
  }
  joystickKnob.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;

  const normX = dx / maxR; // +right
  const normY = -dy / maxR; // +forward
  const mag = Math.hypot(normX, normY);
  let vx = 0;
  let vy = 0;
  if (mag >= 0.12) {
    // Per-axis deadzone & lateral snap (matching padd): dragging left/right emits pure vy without reverse vx leak!
    let ax = Math.abs(normX) < 0.14 ? 0 : normX;
    let ay = Math.abs(normY) < 0.14 ? 0 : normY;
    if (ax !== 0 && Math.abs(ay) < 0.25 * Math.abs(ax)) ay = 0;
    else if (ay !== 0 && Math.abs(ax) < 0.25 * Math.abs(ay)) ax = 0;
    const amag = Math.hypot(ax, ay);
    if (amag > 0) {
      const scale = Math.min(1.0, (mag - 0.12) / 0.88);
      const ux = ax / amag;
      const uy = ay / amag;
      vx = uy >= 0 ? uy * scale * 0.26 : uy * scale * 0.20;
      vy = -ux * scale * 0.30; // robot frame: +y is left (aligned with padd max_linear=0.30)
    }
  }
  vx = Number(vx.toFixed(3));
  vy = Number(vy.toFixed(3));
  updateStickTelemetry(vx, vy, 0);
  if (activeDrive && activeDrive.mode === "stick") {
    activeDrive.vx = vx;
    activeDrive.vy = vy;
  }
}

joystickZone.addEventListener("pointerdown", event => {
  if (event.button !== 0) return;
  if (!armed || !status.actions?.walk) {
    showToast("请先点右上角「启用行走」", true);
    return;
  }
  event.preventDefault();
  stickPointerId = event.pointerId;
  joystickZone.setPointerCapture(event.pointerId);
  joystickZone.classList.add("dragging");
  clearTimeout(driveTimer);
  activeDrive = { mode: "stick", vx: 0, vy: 0, vyaw: 0, input: event.pointerId };
  applyStickPosition(event.clientX, event.clientY);
  refreshControlButtons();
  pumpDrive();
});

joystickZone.addEventListener("pointermove", event => {
  if (event.pointerId !== stickPointerId) return;
  event.preventDefault();
  applyStickPosition(event.clientX, event.clientY);
});

for (const evName of ["pointerup", "pointercancel", "lostpointercapture"]) {
  joystickZone.addEventListener(evName, event => {
    if (event.pointerId === stickPointerId) {
      stickPointerId = null;
      stopDrive(false);
    }
  });
}

for (const btn of document.querySelectorAll("[data-direction]")) {
  btn.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    event.preventDefault();
    btn.setPointerCapture(event.pointerId);
    startDirectionDrive(btn.dataset.direction, event.pointerId);
  });
  for (const evName of ["pointerup", "pointercancel", "lostpointercapture"]) {
    btn.addEventListener(evName, event => {
      if (activeDrive && activeDrive.input === event.pointerId) stopDrive(false);
    });
  }
}

window.addEventListener("keydown", event => {
  if (activeTab !== "control" || !armed || event.ctrlKey || event.metaKey || event.altKey ||
      /^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName) || event.target.isContentEditable) return;
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
  if (key === " ") {
    if (/^(BUTTON|A)$/.test(event.target.tagName)) return;
    event.preventDefault();
    stopDrive(true);
  } else if (KEYS[key]) {
    event.preventDefault();
    if (!event.repeat) startDirectionDrive(KEYS[key], key);
  }
});
window.addEventListener("keyup", event => {
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
  if (activeDrive && activeDrive.input === key) stopDrive(false);
});
window.addEventListener("blur", () => { stopDrive(false); stopHeadDrive(false, { sendHold: false }); });
window.addEventListener("pagehide", () => { stopDrive(false); stopHeadDrive(false, { sendHold: false }); });
document.addEventListener("visibilitychange", () => { if (document.hidden) { stopDrive(false); stopHeadDrive(false, { sendHold: false }); } });
byId("stop").addEventListener("click", () => stopDrive(true));
byId("refresh-actions").addEventListener("click", () => pollConsole(true));

/* ── Camera Preview & Photo ────────────────────────────────────────── */
function setBlobImage(imgEl, blob, previousUrl) {
  const next = URL.createObjectURL(blob);
  imgEl.src = next;
  if (previousUrl) URL.revokeObjectURL(previousUrl);
  return next;
}

async function cameraFeed(version) {
  if (!watching || version !== cameraVersion) return;
  if (!document.hidden && activeTab === "control") {
    try {
      const response = await fetch("/api/console/preview", { cache: "no-store" });
      if (!response.ok) {
        let reason = "摄像头暂不可用";
        try { reason = (await response.json()).reason || reason; } catch {}
        throw new Error(reason);
      }
      const blob = await response.blob();
      if (watching && version === cameraVersion) {
        videoUrl = setBlobImage(byId("preview"), blob, videoUrl);
        byId("camera-status").querySelector("span:last-child").textContent = "实时预览中";
      }
    } catch (error) {
      if (watching && version === cameraVersion) {
        byId("camera-status").querySelector("span:last-child").textContent = error.message || "等待画面";
      }
    }
  }
  if (watching && version === cameraVersion) setTimeout(() => cameraFeed(version), 550);
}

async function openCamera() {
  const btn = byId("camera-switch");
  btn.disabled = true;
  try {
    await postConsole("camera", {});
    watching = true;
    byId("camera-hero").hidden = true;
    byId("camera-stage").hidden = false;
    byId("camera-status").querySelector("span:last-child").textContent = "连接画面中…";
    cameraFeed(++cameraVersion);
  } catch (error) {
    byId("camera-hero-sub").textContent = error.message;
    showToast(error.message, true);
  } finally {
    btn.disabled = false;
  }
}

function closeCamera() {
  watching = false;
  ++cameraVersion;
  if (videoUrl) URL.revokeObjectURL(videoUrl);
  videoUrl = null;
  byId("camera-stage").hidden = true;
  byId("camera-hero").hidden = false;
  byId("camera-hero-sub").textContent = "开启实时图传或一键抓拍机头画面";
}

async function takePhoto() {
  const btns = [byId("photo"), byId("photo-live")];
  btns.forEach(b => { b.disabled = true; });
  const version = ++cameraVersion;
  try {
    await postConsole("camera", {});
    const response = await fetch("/api/console/photo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    if (!response.ok) {
      let reason = "拍照失败";
      try { reason = (await response.json()).reason || reason; } catch {}
      throw new Error(reason);
    }
    const blob = await response.blob();
    const ext = (blob.type || "").includes("svg") ? "svg" : "jpg";
    photoUrl = setBlobImage(byId("photo-image"), blob, photoUrl);
    const saveLink = byId("save-photo");
    saveLink.href = photoUrl;
    saveLink.download = `DuckBuddy-${new Date().toISOString().replaceAll(":", "-")}.${ext}`;
    byId("photo-caption").textContent = `拍摄于 ${new Date().toLocaleTimeString("zh-CN")}`;
    byId("photo-drawer").hidden = false;
    showToast("照片已拍好");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    btns.forEach(b => { b.disabled = false; });
    if (watching && version === cameraVersion) cameraFeed(version);
  }
}

byId("camera-switch").addEventListener("click", openCamera);
byId("camera-close").addEventListener("click", closeCamera);
byId("photo").addEventListener("click", takePhoto);
byId("photo-live").addEventListener("click", takePhoto);
byId("photo-dismiss").addEventListener("click", () => { byId("photo-drawer").hidden = true; });
byId("photo-ask-ai").addEventListener("click", async () => {
  switchTab("ai");
  try {
    await postConsole("ai/look", { text: "帮我看看刚拍到的画面里有什么" });
    showToast("已请求 AI 识图");
    setTimeout(() => pollAI(true), 350);
  } catch (error) {
    showToast(error.message, true);
  }
});

/* ── Monitor Tab Rendering ─────────────────────────────────────────── */
function setMeter(id, pct, warnAt = 70, hotAt = 85) {
  const el = byId(id);
  if (!el) return;
  const val = Number.isFinite(pct) ? Math.max(0, Math.min(100, pct)) : 0;
  el.style.width = `${val.toFixed(0)}%`;
  el.classList.toggle("hot", val >= hotAt);
  el.classList.toggle("warn", val >= warnAt && val < hotAt);
}

function renderKV(containerId, rows) {
  const dl = byId(containerId);
  if (!dl) return;
  dl.innerHTML = rows.map(([k, v, cls]) =>
    `<div class="kv-row"><dt>${esc(k)}</dt><dd class="${cls || ""}">${esc(v)}</dd></div>`
  ).join("");
}

function renderServos(servos, limitMa) {
  const grid = byId("servo-grid");
  const list = Array.isArray(servos) ? servos : [];
  const filtered = servoGroup === "all" ? list : list.filter(s => s.group === servoGroup);
  if (!filtered.length) {
    grid.innerHTML = '<p class="empty-inline">暂无舵机遥测数据（控制服务未运行或未通电）</p>';
    return;
  }
  const maxMa = Number.isFinite(limitMa) && limitMa > 0 ? limitMa : 1300;
  grid.innerHTML = filtered.map(s => {
    const temp = s.temp_c;
    const tempClass = temp == null ? "na" : temp >= 60 ? "hot" : temp >= 50 ? "warm" : "";
    const tempText = temp == null ? "— °C" : `${temp.toFixed(1)} °C`;
    const angText = s.angle_deg == null ? "—" : `${s.angle_deg > 0 ? "+" : ""}${s.angle_deg.toFixed(1)}°`;
    const errText = s.error_deg == null ? "" : ` (Δ${s.error_deg > 0 ? "+" : ""}${s.error_deg.toFixed(1)}°)`;
    const currText = s.current_ma == null ? "— mA" : `${Math.round(s.current_ma)} mA`;
    const currPct = s.current_ma == null ? 0 : Math.min(100, (Math.abs(s.current_ma) / maxMa) * 100);
    const barCls = currPct >= 80 ? "hot" : currPct >= 55 ? "warn" : "";
    return `
      <div class="servo-tile${s.online ? "" : " offline"}">
        <div class="servo-tile-head">
          <div class="servo-title">
            <span class="servo-id">ID ${String(s.id).padStart(2, "0")}</span>
            <span class="servo-name">${esc(s.label)}</span>
          </div>
          <span class="temp-chip ${tempClass}">${tempText}</span>
        </div>
        <div class="servo-metrics">
          <span>角度 <strong>${angText}</strong>${esc(errText)}</span>
          <span>电流 <strong>${currText}</strong></span>
        </div>
        <div class="meter"><div class="meter-fill ${barCls}" style="width:${currPct.toFixed(0)}%"></div></div>
      </div>`;
  }).join("");
}

for (const btn of document.querySelectorAll("[data-servo-group]")) {
  btn.addEventListener("click", () => {
    servoGroup = btn.dataset.servoGroup;
    for (const other of document.querySelectorAll("[data-servo-group]")) {
      other.classList.toggle("active", other === btn);
    }
    renderServos(status.servos, status.robot?.motors?.current_limit_ma);
  });
}

function renderModels(models) {
  const tbody = byId("model-list");
  const list = Array.isArray(models) ? models : [];
  const loadedCount = list.filter(x => x.state === "loaded").length;
  byId("model-count-badge").textContent = `${loadedCount} / ${list.length} 已加载`;
  if (!list.length) {
    tbody.innerHTML = '<tr><td colspan="3">暂未配置动作模型</td></tr>';
    return;
  }
  const labels = { loaded: "已加载", configured: "待加载", missing: "文件缺失" };
  tbody.innerHTML = list.map(m =>
    `<tr><td>${esc(m.label)}</td><td>${esc(m.file)}</td><td data-state="${esc(m.state)}">${esc(labels[m.state] || "—")}</td></tr>`
  ).join("");
}

function renderServices(services) {
  const host = byId("service-list");
  const list = Array.isArray(services) ? services : [];
  if (!list.length) {
    host.innerHTML = '<p class="empty-inline">仅在 Linux 实机系统上显示 systemd 服务状态</p>';
    return;
  }
  const labels = { active: "运行中", inactive: "未启动", failed: "异常", activating: "启动中" };
  host.innerHTML = list.map(item => {
    const cls = item.state === "active" ? "active" : item.state === "failed" ? "failed" : "inactive";
    return `<div class="service-item"><span>${esc(item.label)}</span><span class="service-state ${cls}">${esc(labels[item.state] || item.state)}</span></div>`;
  }).join("");
}

function renderConsoleSnapshot(data) {
  status = data;
  if (data.persona?.name) updateDuckNameUI(data.persona.name);
  byId("demo-badge").hidden = !data.demo;

  const connPill = byId("conn-pill");
  const connText = byId("conn-text");
  const robot = data.robot || {};
  if (data.ready) {
    connPill.className = "pill pill-ok";
    connText.textContent = robot.phase || "已连接";
  } else if (data.online) {
    connPill.className = "pill pill-amber";
    connText.textContent = robot.phase || "待就绪";
  } else {
    connPill.className = "pill pill-neutral";
    connText.textContent = "控制离线";
  }

  const alertEl = byId("robot-alert");
  alertEl.textContent = data.reason || "";
  alertEl.hidden = !data.reason;

  if (armed && (!data.controls || !data.actions?.walk)) {
    armed = false;
    stopDrive(false);
  }
  refreshControlButtons();

  // Monitor KPIs
  byId("monitor-updated").textContent = `更新于 ${formatTime(data.ts || Date.now() / 1000)}`;

  const bat = data.battery || {};
  byId("kpi-battery").textContent = Number.isFinite(bat.volts) ? `${bat.volts.toFixed(2)} V` : "—";
  const batPct = Number.isFinite(bat.percent) ? Math.round(bat.percent) : null;
  byId("kpi-battery-sub").textContent = [batPct != null ? `${batPct}%` : null, bat.pack].filter(Boolean).join(" · ") || "等待电池读数";
  const batBar = byId("bar-battery");
  batBar.style.width = `${batPct != null ? Math.max(0, Math.min(100, batPct)) : 0}%`;
  batBar.classList.toggle("hot", batPct != null && batPct < 20);
  batBar.classList.toggle("warn", batPct != null && batPct >= 20 && batPct < 35);

  const sys = data.system || {};
  const socTemp = sys.cpu_temp_c;
  byId("kpi-soc-temp").textContent = Number.isFinite(socTemp) ? `${socTemp.toFixed(1)} °C` : "—";
  byId("kpi-soc-sub").textContent = Number.isFinite(socTemp) ? (socTemp >= 75 ? "主板偏热" : "SoC 温度正常") : "暂无热区读数";
  setMeter("bar-soc-temp", Number.isFinite(socTemp) ? (socTemp / 90) * 100 : 0, 72, 85);

  byId("kpi-cpu").textContent = Number.isFinite(sys.cpu_percent) ? `${sys.cpu_percent.toFixed(1)}%` : "—";
  const loadText = Array.isArray(sys.load_avg) ? `负载 ${sys.load_avg[0].toFixed(2)}` : "";
  byId("kpi-cpu-sub").textContent = [sys.cpu_cores ? `${sys.cpu_cores} 核` : "", loadText].filter(Boolean).join(" · ") || "等待采样";
  setMeter("bar-cpu", sys.cpu_percent, 70, 88);

  const mem = sys.memory;
  byId("kpi-mem").textContent = mem ? `${mem.percent.toFixed(1)}%` : "—";
  byId("kpi-mem-sub").textContent = mem ? `${(mem.used_mb / 1024).toFixed(2)} / ${(mem.total_mb / 1024).toFixed(2)} GB` : "仅 Linux 可用";
  setMeter("bar-mem", mem?.percent, 75, 90);

  // Robot KV card
  const rBadge = byId("mon-robot-badge");
  rBadge.className = "pill " + (data.ready ? "pill-ok" : data.online ? "pill-amber" : "pill-neutral");
  rBadge.textContent = robot.phase || "离线";

  const motors = robot.motors || {};
  const loop = robot.loop || {};
  const imu = robot.imu || {};
  const bus = robot.bus || {};
  const imuLabel = imu.ready == null ? "—" : imu.frozen ? "已冻结" : imu.ready ? "已就绪" : "校准中";
  const imuCls = imu.frozen ? "bad" : imu.ready ? "ok" : "";
  const hottestText = Number.isFinite(motors.max_c)
    ? `${motors.max_c.toFixed(1)} °C${motors.hottest_label ? ` (${motors.hottest_label})` : ""}`
    : "—";
  const tempCls = Number.isFinite(motors.max_c) ? (motors.max_c >= 60 ? "bad" : motors.max_c >= 50 ? "warn" : "ok") : "";
  const loopText = Number.isFinite(loop.hz)
    ? `${loop.hz.toFixed(1)} Hz${Number.isFinite(loop.busy_ms) ? ` · ${loop.busy_ms.toFixed(1)} ms` : ""}${loop.missed ? ` · 丢帧 ${loop.missed}` : ""}`
    : "—";

  renderKV("robot-kv", [
    ["控制服务", data.online ? "在线运行" : "未运行", data.online ? "ok" : "warn"],
    ["运动模式", (data.mode === "roller" ? "轮滑模式 (roller)" : "步行模式 (walk)"), data.mode === "roller" ? "ok" : ""],
    ["当前策略", robot.policy || "—", ""],
    ["运行阶段", robot.phase || "—", robot.fallen ? "bad" : ""],
    ["控制环路", loopText, ""],
    ["IMU 姿态", imuLabel, imuCls],
    ["在线舵机", `${motors.online_count ?? 0} / ${motors.total_count ?? 15} 在线`, (motors.online_count ?? 0) === 15 ? "ok" : "warn"],
    ["舵机最高温", hottestText, tempCls],
    ["舵机均温", Number.isFinite(motors.mean_c) ? `${motors.mean_c.toFixed(1)} °C` : "—", ""],
    ["总线连续错误", bus.consecutive_errors != null ? String(bus.consecutive_errors) : "—", bus.consecutive_errors ? "warn" : "ok"],
  ]);

  // Host KV card
  byId("mon-model-badge").textContent = sys.hardware_model || "DuckBuddy";
  const net = data.net || {};
  const disk = sys.disk;
  const revText = [sys.image_revision, sys.image_variant].filter(Boolean).join(" · ") || "—";
  renderKV("host-kv", [
    ["中控地址", sys.server_host || location.host, ""],
    ["主机名", sys.hostname || "—", ""],
    ["局域网 IP", net.ip || "—", ""],
    ["Wi-Fi 网络", net.ssid || "未连接 / 有线", net.ssid ? "ok" : ""],
    ["机型规格", sys.hardware_model || "—", ""],
    ["镜像版本", revText, ""],
    ["已运行时长", formatUptime(sys.uptime_s), ""],
    ["存储占用", disk ? `${disk.used_gb} / ${disk.total_gb} GB (${disk.percent}%)` : "—", ""],
  ]);

  // Servos, services, models
  byId("servo-summary").textContent = `在线 ${motors.online_count ?? 0} / ${motors.total_count ?? 15} · 最高 ${Number.isFinite(motors.max_c) ? motors.max_c.toFixed(1) + " °C" : "—"} · 均温 ${Number.isFinite(motors.mean_c) ? motors.mean_c.toFixed(1) + " °C" : "—"}`;
  renderServos(data.servos, motors.current_limit_ma);
  renderServices(data.services);
  renderModels(data.models);
}

let consolePollTimer = null;
async function pollConsole(immediate = false) {
  clearTimeout(consolePollTimer);
  try {
    const res = await fetch("/api/console", { cache: "no-store" });
    if (res.ok) renderConsoleSnapshot(await res.json());
  } catch {
    byId("conn-pill").className = "pill pill-danger";
    byId("conn-text").textContent = "连接中断";
    if (armed) { armed = false; stopDrive(false); }
  }
  const delay = (activeTab === "control" || activeTab === "monitor") ? 1200 : 3200;
  consolePollTimer = setTimeout(() => pollConsole(false), immediate ? delay : delay);
}
byId("monitor-refresh").addEventListener("click", () => { pollConsole(true); showToast("已刷新状态"); });

/* ── AI Dialog & Agent Tasks ───────────────────────────────────────── */
function renderAI(data) {
  aiState = data;
  const life = data.life || {};
  const hasLife = Boolean(data.life);
  const aiCfg = data.ai || {};
  const modelCfg = aiCfg.model || {};
  const providerLabel = PROVIDER_LABELS[modelCfg.provider] || modelCfg.provider || "大模型";

  const pill = byId("ai-brain-pill");
  const pillText = byId("ai-brain-text");
  if (!data.model_configured) {
    pill.className = "pill pill-amber";
    pillText.textContent = "待填 API Key";
  } else if (!hasLife) {
    pill.className = "pill pill-lavender";
    pillText.textContent = `${providerLabel} 已配置`;
  } else if (life.brain_online === false) {
    pill.className = "pill pill-amber";
    pillText.textContent = "离线 · 小脑模式";
  } else {
    pill.className = "pill pill-ok";
    pillText.textContent = `${providerLabel} 已连接`;
  }

  byId("ai-model-caption").textContent = `${providerLabel} · ${modelCfg.model || "未设模型"} · ${aiCfg.tts?.provider === "edge" ? "Edge 人声" : (aiCfg.tts?.provider || "TTS")}`;
  byId("ai-convo-status").textContent = !hasLife
    ? "lifed 服务未启动，可先在「系统配置」填好提示词与 API"
    : life.convo_s_left > 0
      ? `对话激活中，持续倾听剩余 ${Math.round(life.convo_s_left)} 秒`
      : `待命中 · 叫一声「${data.persona_name || "小鸭子"}」或直接打字交流`;

  // Voice mode buttons
  const currentVoice = life.voice_mode || aiCfg.voice_mode || "human";
  for (const btn of document.querySelectorAll("[data-voice-mode]")) {
    btn.classList.toggle("active", btn.dataset.voiceMode === currentVoice);
  }
  const vol = life.volume;
  if (vol && !volDragging) {
    byId("ai-vol").value = vol.user;
    byId("ai-vol-val").textContent = `${vol.user}%${vol.night_cap ? " (夜间)" : ""}`;
  } else if (!vol) {
    byId("ai-vol-val").textContent = "—";
  }

  // Mission / Agent card
  const tofVal = life.tof_m;
  byId("tof-chip").textContent = tofVal == null ? "ToF：暂无" : tofVal === "far" ? "ToF：前方空旷" : `ToF：${tofVal} m`;
  byId("life-state-chip").textContent = `状态：${LIFE_STATES[life.state] || (hasLife ? life.state : "未运行")}`;

  const roam = life.roam || {};
  const roamBtn = byId("roam-toggle");
  roamBtn.classList.toggle("on", Boolean(roam.enabled));
  roamBtn.textContent = roam.enabled ? `自己逛：开${roam.active ? " (行动中)" : ""}` : "自己逛：关";

  const mission = life.mission;
  const mPill = byId("mission-state-pill");
  const mSteps = byId("mission-steps");
  if (mission && Array.isArray(mission.steps) && mission.steps.length) {
    const stateLabel = MISSION_STATES[mission.state] || mission.state || "进行中";
    mPill.textContent = stateLabel;
    mPill.className = "pill " + (
      mission.state === "running" ? "pill-ok"
        : mission.state === "failed" || mission.state === "cancelled" ? "pill-danger"
          : mission.state === "paused" ? "pill-amber" : "pill-lavender"
    );
    byId("mission-meta").textContent = mission.why ? `说明：${mission.why}` : "实时跟踪 Agent 任务分解与执行进度";
    mSteps.innerHTML = mission.steps.map(step => `
      <div class="mstep-row ${esc(step.status || "pending")}">
        <span class="mstep-dot">${STEP_MARKS[step.status] || "·"}</span>
        <div>
          <span class="mstep-text">${esc(step.words)}</span>
          ${step.note ? `<span class="mstep-note">${esc(step.note)}</span>` : ""}
        </div>
      </div>`).join("")
      + (mission.sigma_m != null ? `<div class="mission-sigma">位置估计精度：±${esc(mission.sigma_m)} m · ±${esc(mission.sigma_deg)}°</div>` : "");
  } else {
    mPill.textContent = "待命中";
    mPill.className = "pill pill-neutral";
    byId("mission-meta").textContent = "可通过对话直接下达移动、观察或复合任务";
    mSteps.innerHTML = '<p class="empty-inline">当前没有进行中的路线或任务。点击下方快捷任务，或在对话区输入自然语言指令。</p>';
  }

  // Chat log
  const dialog = Array.isArray(life.dialog) ? life.dialog : [];
  const dKey = dialog.map(item => `${item.t}|${item.who}|${item.text}`).join("||");
  if (dKey !== lastDialogKey) {
    lastDialogKey = dKey;
    const logEl = byId("chat-log");
    if (!dialog.length) {
      logEl.innerHTML = `<div class="empty-chat">还没有对话记录。叫一声「${esc(data.persona_name || "小鸭子")}」，或在下方打字对话。</div>`;
    } else {
      const duckShort = (data.persona_name || "鸭").slice(0, 1);
      logEl.innerHTML = dialog.map(item => {
        if (item.who === "you") {
          return `
            <div class="chat-row you">
              <span class="chat-avatar">你</span>
              <div class="chat-bubble">
                <div class="chat-meta"><span>你</span><span>${formatTime(item.t)}</span>${item.command ? "<span>· 指令</span>" : ""}</div>
                <div class="chat-main">${esc(item.text)}</div>
              </div>
            </div>`;
        }
        const viaName = PROVIDER_LABELS[item.via] || item.via || "";
        return `
          <div class="chat-row duck">
            <span class="chat-avatar">${esc(duckShort)}</span>
            <div class="chat-bubble">
              <div class="chat-meta">
                <span>${esc(data.persona_name || "小鸭子")}</span>
                ${item.emotion ? `<span class="chat-emo">${esc(item.emotion)}</span>` : ""}
                <span>${formatTime(item.t)}</span>
                ${viaName ? `<span>· ${esc(viaName)}</span>` : ""}
              </div>
              <div class="chat-main">${esc(item.meaning || item.text)}</div>
              ${item.photo ? `<img class="chat-photo" src="/api/look/${encodeURIComponent(item.photo)}.jpg" alt="小鸭子看到的画面" onerror="this.remove()">` : ""}
              ${item.meaning && item.text && item.text !== item.meaning ? `<div class="chat-subline">鸭语：${esc(item.text)}</div>` : ""}
            </div>
          </div>`;
      }).join("");
      logEl.scrollTop = logEl.scrollHeight;
    }
  }

  // Mind & events accordion (when opened)
  if (byId("ai-mind-details").open) {
    const drives = [
      ["想陪伴", life.social, 0, 1],
      ["好奇心", life.curiosity, 0, 1],
      ["兴奋度", life.arousal, 0, 1],
      ["好心情", life.valence, -1, 1],
      ["体力值", life.energy, 0, 1],
      ["头部活力", life.head_energy, 0, 1],
    ];
    byId("ai-drives").innerHTML = drives.map(([lbl, val, lo, hi]) => {
      const pct = Number.isFinite(val) ? Math.max(0, Math.min(100, ((val - lo) / (hi - lo)) * 100)) : 0;
      return `
        <div class="drive-item">
          <div class="drive-head"><span>${lbl}</span><span>${Number.isFinite(val) ? val.toFixed(2) : "—"}</span></div>
          <div class="meter"><div class="meter-fill" style="width:${pct.toFixed(0)}%"></div></div>
        </div>`;
    }).join("");
    const perc = life.perception;
    byId("ai-perception").textContent = perc?.scene
      ? `最近视野：${perc.scene}（${Math.round(perc.age_s || 0)} 秒前${perc.people ? `，检测到 ${perc.people} 人` : ""}）`
      : "最近视野：暂无视觉观察记录";
    const evs = Array.isArray(data.events) ? data.events.slice(-16).reverse() : [];
    byId("ai-events").innerHTML = evs.length
      ? evs.map(ev => `<div class="event-line">[${esc((ev.ts || "").slice(11, 19))}] ${esc(ev.kind || "")}: ${esc(ev.text || ev.say || ev.what || ev.persona || "")}</div>`).join("")
      : '<span class="card-sub">暂无事件流</span>';
  }
}

let aiPollTimer = null;
async function pollAI(immediate = false) {
  clearTimeout(aiPollTimer);
  try {
    const wantEvents = byId("ai-mind-details").open ? "?events=1" : "";
    const res = await fetch("/api/console/ai" + wantEvents, { cache: "no-store" });
    if (res.ok) renderAI(await res.json());
  } catch {}
  const delay = activeTab === "ai" ? 1400 : 4500;
  aiPollTimer = setTimeout(() => pollAI(false), immediate ? delay : delay);
}

async function sendChatText(text, withLook = false) {
  const clean = text.trim();
  if (!clean && !withLook) return;
  try {
    if (withLook) {
      await postConsole("ai/look", { text: clean || "帮我看看眼前有什么" });
      showToast("已触发拍照识图");
    } else {
      await postConsole("ai/say", { text: clean });
    }
    setTimeout(() => pollAI(true), 250);
  } catch (error) {
    showToast(error.message, true);
  }
}

byId("chat-form").addEventListener("submit", async e => {
  e.preventDefault();
  const input = byId("chat-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  await sendChatText(text, false);
});
byId("chat-look-send").addEventListener("click", async () => {
  const input = byId("chat-input");
  const text = input.value.trim();
  input.value = "";
  await sendChatText(text || "帮我看看眼前有什么", true);
});
byId("ai-look-btn").addEventListener("click", () => sendChatText("帮我看看眼前有什么", true));
byId("ai-scan-btn").addEventListener("click", async () => {
  try {
    await postConsole("ai/scan", {});
    showToast("已启动二维码连网");
    setTimeout(() => pollAI(true), 300);
  } catch (error) { showToast(error.message, true); }
});
byId("ai-stop-btn").addEventListener("click", async () => {
  try {
    await postConsole("ai/stop", { client, sequence: ++sequence });
    showToast("已停止当前任务");
    setTimeout(() => pollAI(true), 250);
  } catch (error) { showToast(error.message, true); }
});
byId("ai-refresh-btn").addEventListener("click", () => { pollAI(true); showToast("已刷新对话"); });
byId("ai-mind-details").addEventListener("toggle", () => { if (byId("ai-mind-details").open) pollAI(true); });

for (const btn of document.querySelectorAll("[data-prompt]")) {
  btn.addEventListener("click", () => sendChatText(btn.dataset.prompt, false));
}

for (const btn of document.querySelectorAll("[data-voice-mode]")) {
  btn.addEventListener("click", async () => {
    const mode = btn.dataset.voiceMode;
    try {
      await apiPost("/api/ai-settings", { voice_mode: mode });
      byId("cfg-voice-mode").value = mode;
      showToast(`已切换为${mode === "human" ? "人声播报" : "鸭语模式"}`);
      pollAI(true);
    } catch (error) { showToast(error.message, true); }
  });
}

const volSlider = byId("ai-vol");
volSlider.addEventListener("input", () => {
  volDragging = true;
  byId("ai-vol-val").textContent = `${volSlider.value}%`;
});
volSlider.addEventListener("change", async () => {
  volDragging = false;
  try {
    await postConsole("ai/volume", { value: Number(volSlider.value) });
    showToast(`音量已设为 ${volSlider.value}%`);
  } catch (error) { showToast(error.message, true); }
});

byId("roam-toggle").addEventListener("click", async () => {
  const next = !(aiState.life?.roam?.enabled);
  try {
    await postConsole("ai/roam", { on: next });
    showToast(next ? "已开启自主闲逛" : "已关闭自主闲逛");
    setTimeout(() => pollAI(true), 250);
  } catch (error) { showToast(error.message, true); }
});

/* ── Settings Tab (Persona + Personality Prompts + APIs) ───────────── */
function syncApiFieldsVisibility() {
  const modelProvider = byId("cfg-model-provider").value;
  byId("cfg-model-url-row").hidden = modelProvider !== "compatible";
  byId("cfg-model-name").placeholder = modelProvider === "ark" ? "方舟模型 ID 或 ep- 接入点 ID" : (MODEL_DEFAULTS[modelProvider] || "模型名称");

  const ttsProvider = byId("cfg-tts-provider").value;
  const isEdge = ttsProvider === "edge";
  byId("cfg-tts-url-row").hidden = ttsProvider !== "compatible";
  byId("cfg-tts-name-row").hidden = isEdge;
  byId("cfg-tts-key-row").hidden = isEdge;
  byId("cfg-tts-clear-row").hidden = isEdge;
  byId("cfg-tts-edge-note").hidden = !isEdge;
}

function fillPersonaForm(p) {
  if (!p) return;
  byId("p-name").value = p.name || "";
  byId("p-name-preview").textContent = p.name ? `保存后可对鸭子说「${p.name}，你好」。` : "";
  byId("p-aliases").value = p.aliases || "";
  byId("p-pinyin").value = p.pinyin || "";
  byId("p-description").value = p.description || "";
  byId("p-character").value = p.character || "";
  byId("p-chat-character").value = p.chat_character || "";
  byId("p-express-style").value = p.express_style || "";
  byId("p-agent-style-row").hidden = !p.supports_agent_style;
  byId("p-agent-style").value = p.agent_style || "";
  const lively = Number.isFinite(p.lively) ? p.lively : 0.5;
  const talkative = Number.isFinite(p.talkative) ? p.talkative : 0.5;
  byId("p-lively").value = lively;
  byId("p-lively-val").textContent = `${Math.round(lively * 100)}%`;
  byId("p-talkative").value = talkative;
  byId("p-talkative-val").textContent = `${Math.round(talkative * 100)}%`;
  updateDuckNameUI(p.name);
}

function fillApiForm(s) {
  if (!s) return;
  byId("cfg-voice-mode").value = s.voice_mode || "human";
  for (const kind of ["model", "tts"]) {
    const cfg = s[kind] || {};
    byId(`cfg-${kind}-provider`).value = cfg.provider || (kind === "model" ? "zhipu" : "edge");
    byId(`cfg-${kind}-url`).value = cfg.base_url || "";
    byId(`cfg-${kind}-name`).value = cfg.model || "";
    byId(`cfg-${kind}-key`).value = "";
    byId(`cfg-${kind}-key`).placeholder = cfg.has_key ? "已保存，留空则继续保留" : "请输入 API Key";
    byId(`cfg-${kind}-clear`).checked = false;
    const badge = byId(`cfg-${kind}-key-badge`);
    if (badge) {
      badge.textContent = cfg.has_key ? "已保存" : "未设置";
      badge.classList.toggle("saved", Boolean(cfg.has_key));
    }
  }
  byId("cfg-tts-voice").value = s.tts?.voice || "zh-CN-XiaoxiaoNeural";
  syncApiFieldsVisibility();
}

async function loadSettings() {
  try {
    const [personaRes, apiRes] = await Promise.all([
      fetch("/api/console/persona", { cache: "no-store" }),
      fetch("/api/ai-settings", { cache: "no-store" }),
    ]);
    if (personaRes.ok) {
      const pData = await personaRes.json();
      fillPersonaForm(pData.persona);
    }
    if (apiRes.ok) {
      fillApiForm(await apiRes.json());
    }
    settingsLoaded = true;
  } catch (error) {
    byId("persona-result").textContent = "读取配置失败，请重试";
    byId("persona-result").classList.add("error");
  }
}

byId("p-name").addEventListener("input", () => {
  const val = byId("p-name").value.trim();
  byId("p-name-preview").textContent = val ? `保存后可对鸭子说「${val}，你好」。` : "";
});
byId("p-lively").addEventListener("input", () => {
  byId("p-lively-val").textContent = `${Math.round(Number(byId("p-lively").value) * 100)}%`;
});
byId("p-talkative").addEventListener("input", () => {
  byId("p-talkative-val").textContent = `${Math.round(Number(byId("p-talkative").value) * 100)}%`;
});

byId("persona-form").addEventListener("submit", async e => {
  e.preventDefault();
  const saveBtn = byId("persona-save");
  const resultEl = byId("persona-result");
  saveBtn.disabled = true;
  resultEl.classList.remove("error");
  resultEl.textContent = "正在保存并重载…";
  try {
    const payload = {
      name: byId("p-name").value,
      aliases: byId("p-aliases").value,
      pinyin: byId("p-pinyin").value,
      description: byId("p-description").value,
      character: byId("p-character").value,
      chat_character: byId("p-chat-character").value,
      express_style: byId("p-express-style").value,
      lively: Number(byId("p-lively").value),
      talkative: Number(byId("p-talkative").value),
    };
    if (!byId("p-agent-style-row").hidden) {
      payload.agent_style = byId("p-agent-style").value;
    }
    const res = await postConsole("persona", payload);
    fillPersonaForm(res.persona);
    resultEl.classList.toggle("error", !res.applied);
    resultEl.textContent = res.applied ? `已保存并生效，现在可以叫它「${res.name}」了。` : res.reason;
    showToast(res.applied ? "名字与性格已保存" : "已保存（服务重载待完成）", !res.applied);
  } catch (error) {
    resultEl.classList.add("error");
    resultEl.textContent = error.message;
    showToast(error.message, true);
  } finally {
    saveBtn.disabled = false;
  }
});

byId("persona-reset").addEventListener("click", async () => {
  const resultEl = byId("persona-result");
  resultEl.classList.remove("error");
  resultEl.textContent = "正在恢复默认提示词…";
  try {
    const res = await postConsole("persona", {
      name: byId("p-name").value.trim() || byId("brand-name").textContent.trim(),
      aliases: byId("p-aliases").value,
      pinyin: byId("p-pinyin").value,
      reset_prompts: true,
    });
    fillPersonaForm(res.persona);
    resultEl.textContent = "已恢复默认性格提示词（保留当前名字）。";
    showToast("已恢复默认提示词");
  } catch (error) {
    resultEl.classList.add("error");
    resultEl.textContent = error.message;
    showToast(error.message, true);
  }
});

byId("cfg-model-provider").addEventListener("change", () => {
  const p = byId("cfg-model-provider").value;
  byId("cfg-model-name").value = MODEL_DEFAULTS[p] ?? "";
  byId("cfg-model-key").value = "";
  byId("cfg-model-key").placeholder = "留空使用该服务商已保存的 Key";
  syncApiFieldsVisibility();
});

byId("cfg-tts-provider").addEventListener("change", () => {
  const p = byId("cfg-tts-provider").value;
  const [model, voice] = TTS_DEFAULTS[p] || ["", ""];
  byId("cfg-tts-name").value = model;
  byId("cfg-tts-voice").value = voice;
  byId("cfg-tts-key").value = "";
  byId("cfg-tts-key").placeholder = "留空使用该服务商已保存的 Key";
  syncApiFieldsVisibility();
});

byId("api-form").addEventListener("submit", async e => {
  e.preventDefault();
  const btn = byId("api-save");
  const resultEl = byId("api-result");
  btn.disabled = true;
  resultEl.classList.remove("error");
  resultEl.textContent = "正在保存 API 配置…";
  const pack = kind => ({
    provider: byId(`cfg-${kind}-provider`).value,
    base_url: byId(`cfg-${kind}-url`).value,
    model: byId(`cfg-${kind}-name`).value,
    api_key: byId(`cfg-${kind}-key`).value,
    clear_key: byId(`cfg-${kind}-clear`).checked,
  });
  try {
    const res = await apiPost("/api/ai-settings", {
      voice_mode: byId("cfg-voice-mode").value,
      model: pack("model"),
      tts: { ...pack("tts"), voice: byId("cfg-tts-voice").value },
    });
    fillApiForm(res.settings);
    resultEl.textContent = "API 与语音配置已保存，下次对话立即生效。";
    showToast("API 配置已保存");
    pollAI(true);
  } catch (error) {
    resultEl.classList.add("error");
    resultEl.textContent = error.message;
    showToast(error.message, true);
  } finally {
    btn.disabled = false;
  }
});

/* ── Boot ──────────────────────────────────────────────────────────── */
const initialHash = location.hash.replace(/^#/, "");
if (["control", "ai", "monitor", "settings"].includes(initialHash)) {
  switchTab(initialHash, false);
}
pollConsole(true);
pollAI(true);
