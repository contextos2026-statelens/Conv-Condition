// --- Configuration & State ---
let state = {
    isRunning: false,
    isDemo: false,
    gaze: { strength: 0, headYaw: 0, headPitch: 0, headRoll: 0, tiltX: 0, tiltY: 0, headMovement: 0, lastUpdate: null },
    heart: { stress: 0, arousal: 0, calm: 0, focus: 0, heartRate: null, lastUpdate: null },
    condition: 'Initializing',
    score: 0,
    startTime: null,
    yawBuffer: [] // 揺れ計算用のバッファ
};

const BUFFER_SIZE = 20; // 1秒分 (20Hz想定)

function calculateStability(val) {
    state.yawBuffer.push(val);
    if (state.yawBuffer.length > BUFFER_SIZE) state.yawBuffer.shift();
    
    if (state.yawBuffer.length < 2) return 0;
    
    // 標準偏差 (揺れの大きさ) を計算
    const mean = state.yawBuffer.reduce((a, b) => a + b) / state.yawBuffer.length;
    const variance = state.yawBuffer.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / state.yawBuffer.length;
    return Math.sqrt(variance);
}

function getGazeMotionSource(gaze) {
    const yaw = Number(gaze.headYaw) || 0;
    if (Math.abs(yaw) > 0.01) return yaw;

    const tiltX = Number(gaze.tiltX) || 0;
    const tiltY = Number(gaze.tiltY) || 0;
    return Math.sqrt((tiltX * tiltX) + (tiltY * tiltY));
}

function getGazeActivity(gaze) {
    const strength = Number(gaze.strength) || 0;
    const tiltX = Math.abs(Number(gaze.tiltX) || 0);
    const tiltY = Math.abs(Number(gaze.tiltY) || 0);
    const tiltScore = Math.min(100, Math.sqrt((tiltX * tiltX) + (tiltY * tiltY)) * 6);
    const eogScore = Math.min(100, strength * 10);
    return Math.max(eogScore, tiltScore);
}

let heartInterval = null;

// UI Elements
const conditionLabel = document.getElementById('condition-label');
const conditionDesc = document.getElementById('condition-desc');
const statusCard = document.getElementById('main-status-card');
const vibePulse = document.getElementById('vibe-pulse');
const heartVal = document.getElementById('heart-val');
const gazeVal = document.getElementById('gaze-val');
const headVal = document.getElementById('head-val');
const heartBar = document.getElementById('heart-bar');
const gazeBar = document.getElementById('gaze-bar');
const headBar = document.getElementById('head-bar');
const startBtn = document.getElementById('start-btn');
const demoBtn = document.getElementById('demo-btn');
const statusDot = document.getElementById('status-dot');

// --- Logic Engine (Scoring & Classification) ---
function updateCondition() {
    if (!state.isRunning) return;

    let condition = 'Stable';
    let desc = '落ち着いた状態で会話できています';
    let cssClass = 'calm-mode';

    const { stress, arousal, calm, focus } = state.heart;
    const { strength, headMovement, headPitch } = state.gaze;

    // Logic: Enthusiastic (盛り上がり/前のめり)
    // Pitch < -5 (少し下/前を向く) ＋ 動きが極端に不安定ではない ＋ 覚醒/集中が高い
    if (headPitch < -5 && headMovement < 5.0 && (arousal > 0.6 || focus > 0.5)) {
        condition = '盛り上がっています';
        desc = '前のめりで、非常に積極的な対話ができています！';
        cssClass = 'focused-mode'; // 青色/青紫系
    }
    // Logic: Tense (緊張) - 心拍ストレスが高い、または「そわそわ」している
    else if (stress > 0.65 || (arousal > 0.7 && headMovement > 3.0)) {
        condition = '緊張気味';
        desc = '心拍の緊張傾向、または頭部の小刻みな揺れが出ています';
        cssClass = 'tense-mode';
    }
    // Logic: Distracted (注意散漫)
    else if (strength > 45 && headMovement > 6.0) {
        condition = '注意が散漫';
        desc = '視線が泳ぎ、落ち着きがなくなっています';
        cssClass = 'distracted-mode';
    }
    // Logic: Calm (落ち着いている)
    else if (calm > 0.6 || (stress < 0.3 && headMovement < 1.5)) {
        condition = '落ち着いています';
        desc = 'リラックスして安定した姿勢で対話できています';
        cssClass = 'calm-mode';
    }
    // Logic: Focused (集中)
    else if (state.heart.focus > 0.6) {
        condition = 'いい集中です';
        desc = '会話にしっかり集中できています';
        cssClass = 'focused-mode';
    }

    state.condition = condition;
    conditionLabel.innerText = condition;
    conditionDesc.innerText = desc;
    statusCard.className = `status-card ${cssClass}`;
}

// Stats Update
function updateUI() {
    const heartRate = Number(state.heart.heartRate);
    const gazeActivity = getGazeActivity(state.gaze);
    if (Number.isFinite(heartRate) && heartRate > 0) {
        heartVal.innerText = heartRate.toFixed(0) + ' bpm';
    } else {
        heartVal.innerText = (state.heart.stress * 100).toFixed(0) + '%';
    }
    gazeVal.innerText = gazeActivity.toFixed(0);
    // Stability = 100 - (揺れ * 12) でスコア化 (0-100)
    const stabilityScore = Math.max(0, 100 - (state.gaze.headMovement * 12));
    headVal.innerText = stabilityScore.toFixed(0) + '%';

    heartBar.style.width = `${state.heart.stress * 100}%`;
    gazeBar.style.width = `${gazeActivity}%`;
    headBar.style.width = `${stabilityScore}%`;
}

// --- Data Connection ---

function updateConnectionStatus() {
    const heartFresh = state.heart?.timestamp && (Date.now() - new Date(state.heart.timestamp).getTime()) < 5000;
    const gazeFresh = state.gaze?.timestamp && (Date.now() - new Date(state.gaze.timestamp).getTime()) < 5000;
    statusDot.className = (heartFresh || gazeFresh) ? 'dot connected' : 'dot disconnected';
}

async function fetchLiveState() {
    try {
        const response = await fetch('/api/state');
        const data = await response.json();
        if (data && data.heart) {
            state.heart = data.heart;
        }
        if (data && data.gaze) {
            const motionSource = getGazeMotionSource(data.gaze);
            state.gaze = {
                ...state.gaze,
                ...data.gaze,
                headMovement: calculateStability(motionSource),
                lastUpdate: Date.now()
            };
        }
        updateConnectionStatus();
        if (state.isRunning) {
            updateUI();
            updateCondition();
        }
    } catch (e) {
        statusDot.className = 'dot disconnected';
        console.error('State fetch error:', e);
    }
}

// --- Demo Mode (Simulator) ---
function runDemo() {
    if (!state.isRunning) return;
    
    // Simulate heart stress fluctuating
    state.heart.stress = 0.3 + Math.random() * 0.5;
    state.heart.calm = Math.random() < 0.5 ? 0.7 : 0.2;
    state.heart.focus = Math.random() * 0.8;
    
    // Simulate gaze/head movement
    state.gaze.strength = Math.random() * 80;
    state.gaze.headYaw = (Math.random() - 0.5) * 50;
    
    updateUI();
    updateCondition();
}

// --- Lifecycle ---

function toggleSession() {
    state.isRunning = !state.isRunning;
    
    if (state.isRunning) {
        startBtn.innerText = 'Stop Session';
        startBtn.style.background = '#ef4444';
        state.startTime = Date.now();
        document.getElementById('summary-panel').classList.add('hidden');
        
        if (!state.isDemo) {
            fetchLiveState();
            heartInterval = setInterval(fetchLiveState, 1000);
        } else {
            heartInterval = setInterval(runDemo, 800);
        }
    } else {
        startBtn.innerText = 'Start Session';
        startBtn.style.background = '#3b82f6';
        clearInterval(heartInterval);
        showSummary();
    }
}

function showSummary() {
    document.getElementById('summary-panel').classList.remove('hidden');
    document.getElementById('session-score').innerText = (Math.random() * 30 + 70).toFixed(0);
}

// --- App Event Listeners ---

startBtn.addEventListener('click', toggleSession);

demoBtn.addEventListener('click', () => {
    state.isDemo = !state.isDemo;
    demoBtn.innerText = state.isDemo ? 'Live Mode' : 'Demo Mode';
    demoBtn.classList.toggle('primary-btn');
});

const settingsModal = document.getElementById('settings-modal');
document.getElementById('settings-btn').addEventListener('click', () => settingsModal.classList.remove('hidden'));
document.getElementById('close-modal').addEventListener('click', () => settingsModal.classList.add('hidden'));
document.getElementById('save-settings').addEventListener('click', () => {
    localStorage.setItem('meme-ip', document.getElementById('meme-ip').value);
    settingsModal.classList.add('hidden');
});

// Load saved settings
window.onload = () => {
    const savedIp = localStorage.getItem('meme-ip');
    if (savedIp) document.getElementById('meme-ip').value = savedIp;
};
