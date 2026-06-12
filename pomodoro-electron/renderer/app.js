// ─── 番茄钟 · Pomodoro Timer ──────────────────────
// Electron 渲染进程 — 计时逻辑 + UI 交互

// ============================================================
// 常量
// ============================================================
const WORK_MINUTES      = 25;
const WORK_TIME         = WORK_MINUTES * 60;
const SHORT_BREAK_TIME  = 5 * 60;
const LONG_BREAK_TIME   = 15 * 60;
const LONG_BREAK_INTERVAL = 4;

const STATE = { IDLE: 'idle', WORK: 'work', SHORT: 'short', LONG: 'long' };
const COLORS = {
    [STATE.WORK]:  '#e74c3c',
    [STATE.SHORT]: '#3498db',
    [STATE.LONG]:  '#9b59b6',
};

const LABELS = {
    [STATE.WORK]:  { title: '🍅 番茄钟', sub: '专注工作，保持高效！', sess: '工作时间' },
    [STATE.SHORT]: { title: '☕ 短休息',  sub: '起来走走，喝杯水吧~', sess: '休息时间' },
    [STATE.LONG]:  { title: '😴 长休息', sub: '辛苦了，好好放松~',    sess: '休息时间' },
};

// ============================================================
// 状态
// ============================================================
let currentState    = STATE.IDLE;
let remaining       = WORK_TIME;
let totalDuration   = WORK_TIME;
let running         = false;
let startTimestamp  = 0;
let pausedRemaining = WORK_TIME;
let tickTimer       = null;
let pomodorosDone   = 0;
let todayDone       = 0;
let totalDone       = 0;
let mute            = false;
let notifTimeout    = null;

// SVG 环周长（从 DOM 动态读取，避免与 CSS 硬编码不同步）
let ringCircumference = 628; // 默认值，init 时校准

// AudioContext 单例（避免每次播声音都创建新的音频线程）
let audioCtx = null;

// ============================================================
// DOM 引用
// ============================================================
const $ = (sel) => document.querySelector(sel);

const el = {
    title:       $('#titleText'),
    subtitle:    $('#subtitleText'),
    time:        $('#timeDisplay'),
    session:     $('#sessionLabel'),
    progress:    $('#progressCircle'),
    dots:        $('#dotsRow').querySelectorAll('.dot'),
    btnStart:    $('#btnStart'),
    modeWork:    $('#modeWork'),
    modeShort:   $('#modeShort'),
    modeLong:    $('#modeLong'),
    toggleTop:   $('#toggleTop'),
    toggleMute:  $('#toggleMute'),
    stats:       $('#statsText'),
    notif:       $('#notification'),
    notifTitle:  $('#notifTitle'),
    notifBody:   $('#notifBody'),
};

// ============================================================
// IPC 桥接辅助
// ============================================================
function apiCall(method, ...args) {
    if (window.pomodoroAPI && window.pomodoroAPI[method]) {
        return window.pomodoroAPI[method](...args);
    }
}

// ============================================================
// 初始化
// ============================================================
function init() {
    // 从 SVG 读取实际周长，保证 JS 与 CSS stroke-dasharray 一致
    if (el.progress) {
        ringCircumference = el.progress.getTotalLength() || ringCircumference;
    }
    loadStats();
    syncUI(STATE.WORK);
    updateDots();
    updateStats();
    el.toggleTop.checked = true;
    apiCall('setAlwaysOnTop', true);
}

// ============================================================
// 计时核心
// ============================================================
function toggleTimer() {
    running ? pause() : start();
}

function start() {
    if (currentState === STATE.IDLE) setWork();
    running = true;
    startTimestamp = Date.now();
    pausedRemaining = remaining;
    updateStartBtn();
    scheduleTick();
}

function pause() {
    running = false;
    remaining = Math.max(0, pausedRemaining - elapsed());
    pausedRemaining = remaining;
    updateStartBtn();
    updateDisplay();
}

function scheduleTick() {
    if (tickTimer) clearInterval(tickTimer);
    // setInterval 替代 rAF：显示精度为秒级，60fps 是浪费
    // CSS transition(stroke-dashoffset 0.25s) 自动补间，视觉上依然流畅
    tickTimer = setInterval(tick, 500);
}

function tick() {
    if (!running) return;

    const e = elapsed();
    remaining = Math.max(0, pausedRemaining - e);
    updateDisplay();

    if (remaining <= 0) {
        finish();
    }
}

function elapsed() {
    return Math.floor((Date.now() - startTimestamp) / 1000);
}

function finish() {
    running = false;
    clearInterval(tickTimer);
    tickTimer = null;

    if (currentState === STATE.WORK) {
        pomodorosDone++;
        todayDone++;
        totalDone++;
        updateDots();
        updateStats();
        saveStats();
        playSound();
        showNotification('🍅 番茄完成！', '一个番茄时间结束，休息一下吧~');
        if (pomodorosDone % LONG_BREAK_INTERVAL === 0) {
            setLongBreak();
        } else {
            setShortBreak();
        }
    } else {
        playSound();
        showNotification('⏰ 休息结束！', '开始新的番茄吧！');
        setWork();
    }

    updateStartBtn();
    updateDisplay();
}

function resetTimer() {
    running = false;
    clearInterval(tickTimer);
    tickTimer = null;
    remaining = totalDuration;
    pausedRemaining = remaining;
    updateStartBtn();
    updateDisplay();
}

function skipTimer() {
    if (running) { running = false; clearInterval(tickTimer); tickTimer = null; }
    remaining = 0;
    finish();
}

// ============================================================
// 模式切换
// ============================================================
function setWork()       { switchState(STATE.WORK,  WORK_TIME);        }
function setShortBreak() { switchState(STATE.SHORT, SHORT_BREAK_TIME); }
function setLongBreak()  { switchState(STATE.LONG,  LONG_BREAK_TIME);  }

function switchState(state, duration) {
    running = false;
    clearInterval(tickTimer);
    tickTimer = null;
    currentState = state;
    remaining = duration;
    totalDuration = duration;
    pausedRemaining = duration;
    syncUI(state);
    updateStartBtn();
    updateDisplay();
}

function syncUI(state) {
    const c = COLORS[state];
    const l = LABELS[state];

    el.title.style.color = c;
    el.title.textContent = l.title;
    el.subtitle.textContent = l.sub;
    el.session.textContent = l.sess;
    el.progress.style.stroke = c;

    el.modeWork.classList.toggle('active',  state === STATE.WORK);
    el.modeShort.classList.toggle('active', state === STATE.SHORT);
    el.modeLong.classList.toggle('active',  state === STATE.LONG);
}

// ============================================================
// 界面更新
// ============================================================
function updateDisplay() {
    const m = Math.floor(remaining / 60);
    const s = remaining % 60;
    el.time.textContent = `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;

    const fraction = totalDuration > 0 ? remaining / totalDuration : 1;
    const offset = ringCircumference * (1 - fraction);
    el.progress.style.strokeDashoffset = offset;
}

function updateStartBtn() {
    if (running) {
        el.btnStart.textContent = '⏸ 暂 停';
        el.btnStart.classList.add('paused');
    } else {
        el.btnStart.textContent = '▶ 开 始';
        el.btnStart.classList.remove('paused');
    }
}

function updateDots() {
    const round = pomodorosDone % LONG_BREAK_INTERVAL;
    el.dots.forEach((dot, i) => {
        dot.classList.toggle('filled', i < round);
    });
}

function updateStats() {
    el.stats.textContent =
        `📊 本轮: ${pomodorosDone} 个番茄 | 今日: ${todayDone} 个 | 时长: ${WORK_MINUTES} 分钟`;
}

// ============================================================
// 通知
// ============================================================
function showNotification(title, body) {
    el.notifTitle.textContent = title;
    el.notifBody.textContent = body;
    el.notif.classList.add('show');

    if (notifTimeout) clearTimeout(notifTimeout);
    notifTimeout = setTimeout(() => {
        el.notif.classList.remove('show');
        notifTimeout = null;
    }, 3500);

    apiCall('sendNotification', title, body);
}

el.notif.addEventListener('click', () => {
    if (notifTimeout) clearTimeout(notifTimeout);
    notifTimeout = null;
    el.notif.classList.remove('show');
});

function playSound() {
    if (mute) return;

    // 复用 AudioContext，避免每次创建新的音频线程
    if (!audioCtx) {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    // 浏览器可能挂起未交互的 AudioContext
    if (audioCtx.state === 'suspended') {
        audioCtx.resume();
    }

    const notes = [800, 1000, 800, 1000];
    const durations = [0.12, 0.18, 0.12, 0.25];

    let offset = 0;
    notes.forEach((freq, i) => {
        const t = audioCtx.currentTime + offset + i * 0.06;
        offset += durations[i];

        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'sine';
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.15, t);
        gain.gain.exponentialRampToValueAtTime(0.001, t + durations[i]);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(t);
        osc.stop(t + durations[i] + 0.01);
    });
}

// ============================================================
// 选项切换
// ============================================================
function toggleAlwaysOnTop() {
    apiCall('setAlwaysOnTop', el.toggleTop.checked);
}

function toggleMute() {
    mute = el.toggleMute.checked;
}

// ============================================================
// 持久化 (localStorage)
// ============================================================
const STORAGE_KEY = 'pomodoro_stats';

function loadStats() {
    try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (!raw) return;
        const data = JSON.parse(raw);
        const today = new Date().toISOString().slice(0, 10);
        if (data.date === today) {
            todayDone = data.today || 0;
        } else {
            todayDone = 0;
        }
        totalDone = data.total || 0;
    } catch (e) {
        console.warn('[Pomodoro] 读取历史记录失败:', e.message);
    }
}

function saveStats() {
    const data = {
        date:  new Date().toISOString().slice(0, 10),
        today: todayDone,
        total: totalDone,
    };
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
    } catch (e) {
        console.warn('[Pomodoro] 保存历史记录失败:', e.message);
    }
}

// ============================================================
// 启动
// ============================================================
init();
