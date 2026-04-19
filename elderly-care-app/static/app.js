/* ============================================================
   ElderCare AI — Frontend JavaScript
   Handles: Mood API, Health API, Monitoring, Voice I/O
   ============================================================ */

'use strict';

// ── State ─────────────────────────────────────────────────────────────────────
let monitoringInterval = null;
let isMonitoring = false;
let recognition = null;
let isListening = false;
let synthesis = window.speechSynthesis;

// ── Utility ───────────────────────────────────────────────────────────────────

function showLoading(show) {
    document.getElementById('loadingOverlay').style.display = show ? 'flex' : 'none';
}

function setStatus(text, type) {
    const dot = document.getElementById('statusDot');
    const statusText = document.getElementById('statusText');
    statusText.textContent = text;
    dot.style.background = type === 'error' ? '#ff5252' : type === 'warning' ? '#ffd740' : '#69f0ae';
}

function speak(text) {
    if (!synthesis) return;
    synthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 0.88;
    utterance.pitch = 1.0;
    utterance.volume = 1.0;
    synthesis.speak(utterance);
}

function showAlertBanner(message, type) {
    const banner = document.getElementById('alertBanner');
    banner.className = `alert-banner alert-${type}`;
    banner.innerHTML = message;
    banner.style.display = 'block';
    if (type === 'emergency') {
        speak(message.replace(/<[^>]*>/g, ''));
    }
    setTimeout(() => { banner.style.display = 'none'; }, 12000);
}

// ── Voice Assistant ────────────────────────────────────────────────────────────

function initVoiceRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        document.getElementById('voiceStatus').textContent = 'Voice input not supported in this browser. Please type instead.';
        document.getElementById('speakBtn').disabled = true;
        return;
    }

    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = 'en-US';

    recognition.onstart = () => {
        isListening = true;
        document.getElementById('speakBtn').classList.add('listening');
        document.getElementById('micIcon').textContent = '🔴';
        document.getElementById('micText').textContent = 'Listening...';
        document.getElementById('voiceStatus').textContent = 'Listening... Please speak now.';
        setStatus('Listening...', 'warning');
    };

    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        document.getElementById('moodText').value = transcript;
        document.getElementById('voiceStatus').textContent = `Heard: "${transcript}"`;
        setStatus('Voice captured', 'ok');
        speak(`I heard: ${transcript}. Analyzing your mood now.`);
        setTimeout(analyzeMood, 1200);
    };

    recognition.onerror = (event) => {
        document.getElementById('voiceStatus').textContent = `Voice error: ${event.error}. Please try again or type.`;
        setStatus('Voice error', 'error');
        stopListening();
    };

    recognition.onend = () => {
        stopListening();
    };
}

function stopListening() {
    isListening = false;
    document.getElementById('speakBtn').classList.remove('listening');
    document.getElementById('micIcon').textContent = '🎤';
    document.getElementById('micText').textContent = 'Speak';
    setStatus('System Ready', 'ok');
}

function startVoiceInput() {
    if (!recognition) {
        alert('Voice input is not available in your browser. Please type your message instead.');
        return;
    }
    if (isListening) {
        recognition.stop();
        return;
    }
    recognition.start();
}

// ── Mood Detection ─────────────────────────────────────────────────────────────

async function analyzeMood() {
    const text = document.getElementById('moodText').value.trim();
    if (!text) {
        alert('Please type or speak how you are feeling first.');
        return;
    }

    showLoading(true);
    setStatus('Analyzing mood...', 'warning');

    try {
        const response = await fetch('/predict_mood', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text }),
        });

        if (!response.ok) throw new Error(`Server error: ${response.status}`);
        const data = await response.json();

        if (data.error) throw new Error(data.error);

        displayMoodResult(data);
        setStatus('Mood analysis complete', 'ok');

        const voiceMsg = `Your mood is detected as ${data.mood} with ${data.confidence}% confidence. ${data.suggestions[0]}`;
        speak(voiceMsg);

    } catch (error) {
        console.error('Mood analysis error:', error);
        setStatus('Analysis failed', 'error');
        alert(`Could not analyze mood: ${error.message}`);
    } finally {
        showLoading(false);
    }
}

function displayMoodResult(data) {
    const result = document.getElementById('moodResult');
    result.style.display = 'flex';

    document.getElementById('moodEmoji').textContent = data.emoji || '😐';
    document.getElementById('moodValue').textContent = data.mood.charAt(0).toUpperCase() + data.mood.slice(1);
    document.getElementById('moodConfidence').textContent = `${data.confidence}%`;

    const suggList = document.getElementById('moodSuggestions');
    suggList.innerHTML = data.suggestions.map(s =>
        `<div class="suggestion-item">
            <span class="suggestion-bullet">→</span>
            <span>${s}</span>
        </div>`
    ).join('');

    const moodColors = {
        happy: '#e8f5e9',
        sad: '#e3f2fd',
        anxious: '#fff3e0',
        angry: '#ffebee',
        neutral: '#f5f5f5',
        confused: '#f3e5f5',
    };
    result.style.borderColor = {
        happy: '#66bb6a',
        sad: '#42a5f5',
        anxious: '#ffa726',
        angry: '#ef5350',
        neutral: '#bdbdbd',
        confused: '#ab47bc',
    }[data.mood] || '#dadce0';
    result.style.background = moodColors[data.mood] || '#f8faff';
}

// ── Health Prediction ──────────────────────────────────────────────────────────

async function analyzeHealth() {
    const heartRate = parseFloat(document.getElementById('heartRate').value);
    const spo2 = parseFloat(document.getElementById('spo2').value);

    if (!heartRate || !spo2) {
        alert('Please enter at least Heart Rate and SpO2 values.');
        return;
    }

    showLoading(true);
    setStatus('Analyzing health...', 'warning');

    const payload = {
        age: parseFloat(document.getElementById('age').value) || 70,
        heart_rate: heartRate,
        spo2: spo2,
        blood_pressure_systolic: parseFloat(document.getElementById('bpSystolic').value) || 120,
        blood_pressure_diastolic: parseFloat(document.getElementById('bpDiastolic').value) || 80,
        temperature: parseFloat(document.getElementById('temperature').value) || 36.6,
        has_diabetes: document.getElementById('hasDiabetes').checked ? 1 : 0,
        has_hypertension: document.getElementById('hasHypertension').checked ? 1 : 0,
        has_heart_disease: document.getElementById('hasHeartDisease').checked ? 1 : 0,
    };

    try {
        const response = await fetch('/predict_health', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });

        if (!response.ok) throw new Error(`Server error: ${response.status}`);
        const data = await response.json();

        if (data.error) throw new Error(data.error);

        displayHealthResult(data);
        handleAlerts(data.alerts, data.emergency);
        setStatus('Health analysis complete', 'ok');

        const voiceMsg = `Your health risk level is ${data.risk_level}. ${data.suggestions[0]}`;
        speak(voiceMsg);

    } catch (error) {
        console.error('Health analysis error:', error);
        setStatus('Analysis failed', 'error');
        alert(`Could not analyze health: ${error.message}`);
    } finally {
        showLoading(false);
    }
}

function displayHealthResult(data) {
    const result = document.getElementById('healthResult');
    result.style.display = 'flex';

    const riskIcons = { low: '✅', medium: '⚠️', high: '🚨' };
    const riskColors = { low: '#66bb6a', medium: '#ffa726', high: '#ef5350' };
    const riskBg = { low: '#f0fff4', medium: '#fffbf0', high: '#fff5f5' };

    const indicator = document.getElementById('riskIndicator');
    indicator.textContent = riskIcons[data.risk_level] || '⚠️';
    indicator.className = `risk-indicator risk-${data.risk_level}`;

    document.getElementById('healthRisk').textContent =
        data.risk_level.charAt(0).toUpperCase() + data.risk_level.slice(1) + ' Risk';
    document.getElementById('healthConfidence').textContent = `${data.confidence}%`;

    result.style.borderColor = riskColors[data.risk_level] || '#dadce0';
    result.style.background = riskBg[data.risk_level] || '#f8faff';

    const vitals = data.vitals;
    document.getElementById('vitalsDisplay').innerHTML = `
        <div class="vital-chip">❤️ ${vitals.heart_rate} bpm</div>
        <div class="vital-chip">🩸 SpO2: ${vitals.spo2}%</div>
        <div class="vital-chip">📊 BP: ${vitals.blood_pressure}</div>
        <div class="vital-chip">🌡️ ${vitals.temperature}°C</div>
    `;

    const suggList = document.getElementById('healthSuggestions');
    suggList.innerHTML = data.suggestions.map(s =>
        `<div class="suggestion-item">
            <span class="suggestion-bullet">→</span>
            <span>${s}</span>
        </div>`
    ).join('');
}

function handleAlerts(alerts, isEmergency) {
    if (!alerts || alerts.length === 0) return;

    const criticalAlerts = alerts.filter(a => a.severity === 'critical');
    if (criticalAlerts.length > 0) {
        const msgs = criticalAlerts.map(a => `🚨 ${a.message}`).join('<br>');
        showAlertBanner(msgs, 'emergency');
    } else {
        const warningAlerts = alerts.filter(a => a.severity === 'high');
        if (warningAlerts.length > 0) {
            const msgs = warningAlerts.map(a => `⚠️ ${a.message}`).join('<br>');
            showAlertBanner(msgs, 'warning');
        }
    }
}

// ── Quick Monitor ──────────────────────────────────────────────────────────────

async function monitorVitals() {
    const heartRate = parseFloat(document.getElementById('heartRate').value);
    const spo2 = parseFloat(document.getElementById('spo2').value);

    if (!heartRate || !spo2) {
        alert('Please enter Heart Rate and SpO2 values to monitor.');
        return;
    }

    showLoading(true);

    try {
        const response = await fetch('/monitor_vitals', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ heart_rate: heartRate, spo2: spo2 }),
        });

        if (!response.ok) throw new Error(`Server error: ${response.status}`);
        const data = await response.json();

        if (data.error) throw new Error(data.error);

        handleAlerts(data.alerts, data.status === 'emergency');

        const alertMsg = data.alerts[0]?.message || 'Vitals checked.';
        speak(alertMsg);
        setStatus('Vitals monitored', 'ok');

    } catch (error) {
        console.error('Monitor error:', error);
        alert(`Monitoring error: ${error.message}`);
    } finally {
        showLoading(false);
    }
}

// ── Real-Time Monitoring ───────────────────────────────────────────────────────

function toggleMonitoring() {
    if (isMonitoring) {
        stopMonitoring();
    } else {
        startMonitoring();
    }
}

function startMonitoring() {
    isMonitoring = true;
    const btn = document.getElementById('monitorToggle');
    btn.textContent = '⏹ Stop Monitoring';
    btn.classList.add('active');
    setStatus('Real-time monitoring active', 'ok');
    addLog('Monitoring started. Reading vitals every 5 seconds...', 'info');

    runMonitorCycle();
    monitoringInterval = setInterval(runMonitorCycle, 5000);
}

function stopMonitoring() {
    isMonitoring = false;
    clearInterval(monitoringInterval);
    monitoringInterval = null;
    const btn = document.getElementById('monitorToggle');
    btn.textContent = '▶ Start Monitoring';
    btn.classList.remove('active');
    setStatus('Monitoring stopped', 'ok');
    addLog('Monitoring stopped.', 'info');

    resetVitalCards();
}

async function runMonitorCycle() {
    const heartRate = parseFloat(document.getElementById('heartRate').value) || 75;
    const spo2 = parseFloat(document.getElementById('spo2').value) || 97;
    const bp = `${document.getElementById('bpSystolic').value || 120}/${document.getElementById('bpDiastolic').value || 80}`;
    const temp = document.getElementById('temperature').value || '36.6';

    document.getElementById('liveHR').textContent = Math.round(heartRate);
    document.getElementById('liveSpo2').textContent = spo2;
    document.getElementById('liveBP').textContent = bp;
    document.getElementById('liveTemp').textContent = temp;

    try {
        const response = await fetch('/monitor_vitals', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ heart_rate: heartRate, spo2: spo2 }),
        });

        const data = await response.json();

        updateVitalCardStatus('hrCard', heartRate > 120 ? 'emergency' : heartRate > 100 ? 'warning' : 'normal');
        updateVitalCardStatus('spo2Card', spo2 < 90 ? 'emergency' : spo2 < 94 ? 'warning' : 'normal');
        updateVitalCardStatus('bpCard', 'normal');
        updateVitalCardStatus('tempCard', 'normal');

        const timestamp = new Date().toLocaleTimeString();
        if (data.status === 'emergency') {
            const msg = data.alerts[0]?.message || 'Emergency detected!';
            addLog(`[${timestamp}] 🚨 ${msg}`, 'emergency');
            speak(msg);
        } else if (data.status === 'warning') {
            const msg = data.alerts[0]?.message || 'Warning!';
            addLog(`[${timestamp}] ⚠️ ${msg}`, 'warning');
        } else {
            addLog(`[${timestamp}] ✓ Vitals normal — HR: ${Math.round(heartRate)} bpm | SpO2: ${spo2}%`, 'normal');
        }

    } catch (error) {
        addLog(`[Error] Could not reach monitoring server: ${error.message}`, 'warning');
    }
}

function updateVitalCardStatus(cardId, status) {
    const card = document.getElementById(cardId);
    card.className = `vital-card ${status}`;
}

function resetVitalCards() {
    ['hrCard', 'spo2Card', 'bpCard', 'tempCard'].forEach(id => {
        document.getElementById(id).className = 'vital-card';
    });
    document.getElementById('liveHR').textContent = '--';
    document.getElementById('liveSpo2').textContent = '--';
    document.getElementById('liveBP').textContent = '--/--';
    document.getElementById('liveTemp').textContent = '--';
}

function addLog(message, type) {
    const log = document.getElementById('monitorLog');
    const entry = document.createElement('div');
    entry.className = `log-entry log-${type}`;
    entry.textContent = message;
    log.appendChild(entry);
    log.scrollTop = log.scrollHeight;

    while (log.children.length > 40) {
        log.removeChild(log.firstChild);
    }
}

// ── Keyboard Shortcuts ─────────────────────────────────────────────────────────

document.addEventListener('keydown', (e) => {
    if (e.ctrlKey && e.key === 'Enter') {
        analyzeMood();
    }
    if (e.ctrlKey && e.key === 'm') {
        startVoiceInput();
    }
});

// ── Init ───────────────────────────────────────────────────────────────────────

window.addEventListener('DOMContentLoaded', () => {
    initVoiceRecognition();
    setStatus('System Ready', 'ok');

    setTimeout(() => {
        speak('Welcome to ElderCare AI Assistant. I am here to help monitor your mood and health. Click Analyze to get started.');
    }, 800);
});
