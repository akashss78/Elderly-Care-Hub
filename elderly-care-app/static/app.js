'use strict';

// ── State ─────────────────────────────────────────────────────
let monitoringInterval = null;
let isMonitoring = false;
let recognition = null;
let isListening = false;
const synthesis = window.speechSynthesis;
let lastMood = 'neutral';
let lastRisk = 'low';

// ── Utilities ─────────────────────────────────────────────────

function showLoading(show) {
    document.getElementById('loadingOverlay').style.display = show ? 'flex' : 'none';
}

function setStatus(text, type) {
    document.getElementById('statusText').textContent = text;
    const colors = { error: '#ff5252', warning: '#ffd740', ok: '#69f0ae' };
    document.getElementById('statusDot').style.background = colors[type] || colors.ok;
}

function speak(text) {
    if (!synthesis) return;
    synthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.88; u.pitch = 1.0; u.volume = 1.0;
    synthesis.speak(u);
}

function showAlertBanner(message, type) {
    const b = document.getElementById('alertBanner');
    b.className = `alert-banner alert-${type}`;
    b.innerHTML = message;
    b.style.display = 'block';
    if (type === 'emergency') speak(message.replace(/<[^>]*>/g, ''));
    setTimeout(() => { b.style.display = 'none'; }, 14000);
}

function showSmsBanner(sent, enabled) {
    const b = document.getElementById('smsBanner');
    if (!enabled) {
        b.className = 'sms-banner sms-off';
        b.innerHTML = '📵 SMS alerts not configured — add Twilio credentials in Secrets to enable';
    } else if (sent) {
        b.className = 'sms-banner sms-ok';
        b.innerHTML = '✅ SMS alert sent to caregiver!';
    } else {
        b.className = 'sms-banner sms-fail';
        b.innerHTML = '⚠️ SMS alert could not be sent — check Twilio credentials';
    }
    b.style.display = 'flex';
    setTimeout(() => { b.style.display = 'none'; }, 8000);
}

// ── Tab Switching ──────────────────────────────────────────────
function switchTab(tab) {
    ['main', 'monitor', 'dashboard'].forEach(t => {
        document.getElementById(`tab${t.charAt(0).toUpperCase() + t.slice(1)}`).style.display = t === tab ? 'block' : 'none';
        document.getElementById(`tab-${t}`).classList.toggle('active', t === tab);
    });
    if (tab === 'dashboard') loadAlertHistory();
}

// ── SMS Status Badge ──────────────────────────────────────────
async function checkSmsStatus() {
    try {
        const r = await fetch('/sms_status');
        const d = await r.json();
        const badge = document.getElementById('smsBadge');
        const icon  = document.getElementById('smsIcon');
        const label = document.getElementById('smsLabel');
        if (d.enabled) {
            icon.textContent = '📱';
            label.textContent = 'SMS On';
            badge.classList.add('active');
        } else {
            icon.textContent = '📵';
            label.textContent = 'SMS Off';
        }
    } catch (_) {}
}

// ── Voice Recognition ─────────────────────────────────────────
function initVoiceRecognition() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
        document.getElementById('voiceStatus').textContent = 'Voice input not supported — please type instead.';
        document.getElementById('speakBtn').disabled = true;
        return;
    }
    recognition = new SR();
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
    recognition.onresult = (e) => {
        const t = e.results[0][0].transcript;
        document.getElementById('moodText').value = t;
        document.getElementById('voiceStatus').textContent = `Heard: "${t}"`;
        setStatus('Voice captured', 'ok');
        speak(`I heard: ${t}. Analyzing your mood now.`);
        setTimeout(analyzeMood, 1200);
    };
    recognition.onerror = (e) => {
        document.getElementById('voiceStatus').textContent = `Error: ${e.error}. Please try again or type.`;
        setStatus('Voice error', 'error');
        stopListening();
    };
    recognition.onend = stopListening;
}

function stopListening() {
    isListening = false;
    document.getElementById('speakBtn').classList.remove('listening');
    document.getElementById('micIcon').textContent = '🎤';
    document.getElementById('micText').textContent = 'Speak';
    setStatus('System Ready', 'ok');
}

function startVoiceInput() {
    if (!recognition) { alert('Voice input not available — please type.'); return; }
    isListening ? recognition.stop() : recognition.start();
}

// ── Mood Detection ─────────────────────────────────────────────
async function analyzeMood() {
    const text = document.getElementById('moodText').value.trim();
    if (!text) { alert('Please type or speak how you feel first.'); return; }
    showLoading(true);
    setStatus('Analyzing mood...', 'warning');
    try {
        const r = await fetch('/predict_mood', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text }),
        });
        const d = await r.json();
        if (d.error) throw new Error(d.error);
        lastMood = d.mood;
        displayMoodResult(d);
        setStatus('Mood analysis complete', 'ok');
        speak(`Your mood is detected as ${d.mood} with ${d.confidence}% confidence. ${d.suggestions[0]}`);
    } catch (err) {
        setStatus('Analysis failed', 'error');
        alert(`Could not analyze mood: ${err.message}`);
    } finally { showLoading(false); }
}

function displayMoodResult(d) {
    const box = document.getElementById('moodResult');
    box.style.display = 'flex';
    document.getElementById('moodEmoji').textContent = d.emoji || '😐';
    document.getElementById('moodValue').textContent = d.mood.charAt(0).toUpperCase() + d.mood.slice(1);
    document.getElementById('moodConfidence').textContent = `${d.confidence}%`;

    const colorMap = { happy:'#66bb6a', sad:'#42a5f5', anxious:'#ffa726', angry:'#ef5350', neutral:'#bdbdbd', confused:'#ab47bc', low:'#78909c' };
    const bgMap    = { happy:'#e8f5e9', sad:'#e3f2fd', anxious:'#fff3e0', angry:'#ffebee', neutral:'#f5f5f5', confused:'#f3e5f5', low:'#eceff1' };
    box.style.borderColor = colorMap[d.mood] || '#dadce0';
    box.style.background  = bgMap[d.mood]    || '#f8faff';

    document.getElementById('moodSuggestions').innerHTML = d.suggestions.map(s =>
        `<div class="suggestion-item"><span class="suggestion-bullet">→</span><span>${s}</span></div>`
    ).join('');
}

// ── Health Analysis ────────────────────────────────────────────
async function analyzeHealth() {
    const hr  = parseFloat(document.getElementById('heartRate').value);
    const sp  = parseFloat(document.getElementById('spo2').value);
    if (!hr || !sp) { alert('Please enter Heart Rate and SpO2 values.'); return; }
    showLoading(true);
    setStatus('Analyzing health...', 'warning');
    const payload = {
        age: parseFloat(document.getElementById('age').value) || 70,
        heart_rate: hr, spo2: sp,
        blood_pressure_systolic:  parseFloat(document.getElementById('bpSystolic').value)  || 120,
        blood_pressure_diastolic: parseFloat(document.getElementById('bpDiastolic').value) || 80,
        temperature: parseFloat(document.getElementById('temperature').value) || 36.6,
        has_diabetes:     document.getElementById('hasDiabetes').checked    ? 1 : 0,
        has_hypertension: document.getElementById('hasHypertension').checked ? 1 : 0,
        has_heart_disease:document.getElementById('hasHeartDisease').checked ? 1 : 0,
        mood: lastMood,
    };
    try {
        const r = await fetch('/predict_health', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        const d = await r.json();
        if (d.error) throw new Error(d.error);
        lastRisk = d.risk_level;
        displayHealthResult(d);
        handleAlerts(d.alerts, d.emergency);
        handleSmsResult(d.sms, d.sms_enabled);
        setStatus('Health analysis complete', 'ok');
        speak(`Your health risk level is ${d.risk_level}. ${d.suggestions[0]}`);
    } catch (err) {
        setStatus('Analysis failed', 'error');
        alert(`Could not analyze health: ${err.message}`);
    } finally { showLoading(false); }
}

function displayHealthResult(d) {
    const box = document.getElementById('healthResult');
    box.style.display = 'flex';

    const icons = { low:'✅', medium:'⚠️', high:'🚨' };
    const colors = { low:'#66bb6a', medium:'#ffa726', high:'#ef5350' };
    const bgs    = { low:'#f0fff4', medium:'#fffbf0', high:'#fff5f5' };

    const ind = document.getElementById('riskIndicator');
    ind.textContent = icons[d.risk_level] || '⚠️';
    ind.className   = `risk-indicator risk-${d.risk_level}`;
    document.getElementById('healthRisk').textContent = d.risk_level.charAt(0).toUpperCase() + d.risk_level.slice(1) + ' Risk';
    document.getElementById('healthConfidence').textContent = `${d.confidence}%`;
    box.style.borderColor = colors[d.risk_level] || '#dadce0';
    box.style.background  = bgs[d.risk_level]    || '#f8faff';

    const v = d.vitals;
    document.getElementById('vitalsDisplay').innerHTML = [
        `<div class="vital-chip">❤️ ${v.heart_rate} bpm</div>`,
        `<div class="vital-chip">🩸 SpO2: ${v.spo2}%</div>`,
        `<div class="vital-chip">📊 BP: ${v.blood_pressure}</div>`,
        `<div class="vital-chip">🌡️ ${v.temperature}°C</div>`,
    ].join('');

    // Smart action chips
    const actRow = document.getElementById('actionsRow');
    if (d.actions && d.actions.length > 0) {
        actRow.style.display = 'flex';
        actRow.innerHTML = d.actions.map(a =>
            `<button class="action-chip ${a.type}" onclick="speak('${a.label}. ${d.suggestions[0] || ''}')">${a.icon} ${a.label}</button>`
        ).join('');
    } else {
        actRow.style.display = 'none';
    }

    document.getElementById('healthSuggestions').innerHTML = d.suggestions.map(s =>
        `<div class="suggestion-item"><span class="suggestion-bullet">→</span><span>${s}</span></div>`
    ).join('');
}

function handleAlerts(alerts, isEmergency) {
    if (!alerts || !alerts.length) return;
    const crits = alerts.filter(a => a.severity === 'critical');
    if (crits.length) {
        showAlertBanner(crits.map(a => `🚨 ${a.message}`).join('<br>'), 'emergency');
    } else {
        const warns = alerts.filter(a => a.severity === 'high');
        if (warns.length) showAlertBanner(warns.map(a => `⚠️ ${a.message}`).join('<br>'), 'warning');
    }
}

function handleSmsResult(smsArr, enabled) {
    if (!smsArr || !smsArr.length) {
        if (!enabled) showSmsBanner(false, false);
        return;
    }
    const sent = smsArr.some(s => s.sent);
    showSmsBanner(sent, enabled);
}

// ── Quick Monitor ──────────────────────────────────────────────
async function monitorVitals() {
    const hr = parseFloat(document.getElementById('heartRate').value);
    const sp = parseFloat(document.getElementById('spo2').value);
    if (!hr || !sp) { alert('Please enter Heart Rate and SpO2.'); return; }
    showLoading(true);
    try {
        const r = await fetch('/monitor_vitals', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ heart_rate: hr, spo2: sp }),
        });
        const d = await r.json();
        if (d.error) throw new Error(d.error);
        handleAlerts(d.alerts, d.status === 'emergency');
        speak(d.alerts[0]?.message || 'Vitals checked.');
        if (d.status === 'emergency' || d.sms_sent) showSmsBanner(d.sms_sent, d.sms_enabled);
        setStatus('Vitals monitored', 'ok');
    } catch (err) {
        alert(`Monitoring error: ${err.message}`);
    } finally { showLoading(false); }
}

// ── Real-Time Monitoring ───────────────────────────────────────
function toggleMonitoring() {
    isMonitoring ? stopMonitoring() : startMonitoring();
}
function startMonitoring() {
    isMonitoring = true;
    const btn = document.getElementById('monitorToggle');
    btn.textContent = '⏹ Stop Monitoring'; btn.classList.add('active');
    setStatus('Real-time monitoring active', 'ok');
    addLog('Monitoring started — checking vitals every 5 seconds...', 'info');
    runMonitorCycle();
    monitoringInterval = setInterval(runMonitorCycle, 5000);
}
function stopMonitoring() {
    isMonitoring = false;
    clearInterval(monitoringInterval); monitoringInterval = null;
    const btn = document.getElementById('monitorToggle');
    btn.textContent = '▶ Start Monitoring'; btn.classList.remove('active');
    setStatus('Monitoring stopped', 'ok');
    addLog('Monitoring stopped.', 'info');
    resetVitalCards();
}
async function runMonitorCycle() {
    const hr   = parseFloat(document.getElementById('heartRate').value) || 75;
    const sp   = parseFloat(document.getElementById('spo2').value)      || 97;
    const bp   = `${document.getElementById('bpSystolic').value||120}/${document.getElementById('bpDiastolic').value||80}`;
    const temp = document.getElementById('temperature').value || '36.6';

    document.getElementById('liveHR').textContent   = Math.round(hr);
    document.getElementById('liveSpo2').textContent = sp;
    document.getElementById('liveBP').textContent   = bp;
    document.getElementById('liveTemp').textContent  = temp;

    try {
        const r = await fetch('/monitor_vitals', {
            method: 'POST', headers: {'Content-Type':'application/json'},
            body: JSON.stringify({ heart_rate: hr, spo2: sp }),
        });
        const d = await r.json();
        updateVitalCardStatus('hrCard',   hr > 120 ? 'emergency' : hr > 100 ? 'warning' : 'normal');
        updateVitalCardStatus('spo2Card', sp < 90  ? 'emergency' : sp < 94  ? 'warning' : 'normal');
        updateVitalCardStatus('bpCard',   'normal');
        updateVitalCardStatus('tempCard', 'normal');

        const ts = new Date().toLocaleTimeString();
        if (d.status === 'emergency') {
            const msg = d.alerts[0]?.message || 'Emergency!';
            addLog(`[${ts}] 🚨 ${msg}`, 'emergency');
            speak(msg);
            if (d.sms_sent) addLog(`[${ts}] 📱 SMS alert sent to caregiver`, 'info');
        } else if (d.status === 'warning') {
            addLog(`[${ts}] ⚠️ ${d.alerts[0]?.message || 'Warning'}`, 'warning');
        } else {
            addLog(`[${ts}] ✓ Vitals normal — HR: ${Math.round(hr)} bpm | SpO2: ${sp}%`, 'normal');
        }
    } catch (err) {
        addLog(`[Error] Server unreachable: ${err.message}`, 'warning');
    }
}
function updateVitalCardStatus(id, status) { document.getElementById(id).className = `vital-card ${status}`; }
function resetVitalCards() {
    ['hrCard','spo2Card','bpCard','tempCard'].forEach(id => {
        document.getElementById(id).className = 'vital-card';
    });
    document.getElementById('liveHR').textContent   = '--';
    document.getElementById('liveSpo2').textContent = '--';
    document.getElementById('liveBP').textContent   = '--/--';
    document.getElementById('liveTemp').textContent  = '--';
}
function addLog(message, type) {
    const log = document.getElementById('monitorLog');
    const e = document.createElement('div');
    e.className = `log-entry log-${type}`;
    e.textContent = message;
    log.appendChild(e);
    log.scrollTop = log.scrollHeight;
    while (log.children.length > 50) log.removeChild(log.firstChild);
}

// ── Alert History Dashboard ────────────────────────────────────
async function loadAlertHistory() {
    try {
        const r = await fetch('/alert_history');
        const d = await r.json();
        renderAlertHistory(d);
    } catch (err) {
        document.getElementById('alertHistoryList').innerHTML =
            `<div class="no-alerts">Could not load history: ${err.message}</div>`;
    }
}
function renderAlertHistory(d) {
    const alerts = d.alerts || [];
    document.getElementById('statTotal').textContent     = alerts.length;
    document.getElementById('statEmergency').textContent = alerts.filter(a => a.type === 'emergency').length;
    document.getElementById('statWarning').textContent   = alerts.filter(a => a.type === 'warning').length;
    document.getElementById('statSms').textContent       = alerts.filter(a => a.sms_sent).length;

    if (!alerts.length) {
        document.getElementById('alertHistoryList').innerHTML =
            '<div class="no-alerts">No alerts recorded yet. Run a health analysis to start logging.</div>';
        return;
    }

    const typeIcon = { emergency: '🚨', warning: '⚠️', high_risk: '📈', normal: '✅' };
    document.getElementById('alertHistoryList').innerHTML = alerts.map(a => {
        const vitalsStr = a.vitals ? Object.entries(a.vitals).map(([k,v]) => `${k}: ${v}`).join(' | ') : '';
        const smsTag = a.sms_sent ? '<span class="sms-tag">📱 SMS sent</span>' : '';
        return `<div class="history-item ${a.type}">
            <div class="history-badge">${typeIcon[a.type] || '📋'}</div>
            <div class="history-body">
                <div class="history-message">${a.message}</div>
                <div class="history-meta">
                    <span class="history-time">🕐 ${a.timestamp}</span>
                    ${vitalsStr ? `<span>${vitalsStr}</span>` : ''}
                    ${smsTag}
                </div>
            </div>
        </div>`;
    }).join('');
}
async function clearHistory() {
    if (!confirm('Clear all alert history?')) return;
    await fetch('/clear_history', { method: 'POST' });
    loadAlertHistory();
}

// ── Keyboard Shortcuts ─────────────────────────────────────────
document.addEventListener('keydown', e => {
    if (e.ctrlKey && e.key === 'Enter') analyzeMood();
    if (e.ctrlKey && e.key === 'm')     startVoiceInput();
});

// ── Init ───────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
    initVoiceRecognition();
    checkSmsStatus();
    setStatus('System Ready', 'ok');
    setTimeout(() => {
        speak('Welcome to ElderCare AI Assistant. I am here to help monitor your mood and health. Click Analyze to get started.');
    }, 800);
});
