'use strict';

// ── Guardian Portal — Auto-refresh every 3 seconds ─────────────
let refreshInterval = null;
let lastStatus      = 'waiting';

function setStatus(text, type) {
    const dot  = document.getElementById('gStatusDot');
    const span = document.getElementById('gStatusText');
    if (!dot || !span) return;
    span.textContent = text;
    const colors = { error:'#ff5252', warning:'#ffd740', ok:'#69f0ae', emergency:'#ff5252' };
    dot.style.background = colors[type] || colors.ok;
}

// ── Fetch Latest Patient Data ───────────────────────────────────
async function fetchData() {
    try {
        const res = await fetch('/get_data');
        if (!res.ok) throw new Error(`Server error: ${res.status}`);
        const d = await res.json();
        renderDashboard(d);
        setStatus('Live', 'ok');
    } catch(e) {
        setStatus('Connection error — retrying...', 'error');
    }
}

function renderDashboard(d) {
    // ─── Last updated & status badge ────────────────────────────
    const lu = document.getElementById('lastUpdated');
    lu.textContent = d.last_updated ? `${d.last_updated}` : 'Waiting for patient data...';

    const sb = document.getElementById('patientStatus');
    const statusMap = {
        waiting:   { label:'⏳ Waiting',   cls:'waiting' },
        normal:    { label:'✅ Normal',    cls:'normal' },
        warning:   { label:'⚠️ Warning',  cls:'warning' },
        emergency: { label:'🚨 Emergency', cls:'emergency' },
    };
    const s = statusMap[d.status] || statusMap.waiting;
    sb.textContent = s.label;
    sb.className   = `patient-status-badge ${s.cls}`;

    // ─── Emergency banner ────────────────────────────────────────
    const em = document.getElementById('guardianEmergency');
    if (d.status === 'emergency') {
        const msg = d.alerts?.[0]?.message || 'EMERGENCY DETECTED';
        document.getElementById('emergencyMsg').textContent = msg.toUpperCase();
        em.style.display = 'flex';
    } else {
        em.style.display = 'none';
    }

    // ─── Vitals cards ────────────────────────────────────────────
    if (d.heart_rate != null) {
        const hrStatus = d.heart_rate > 120 ? 'emergency' : d.heart_rate > 100 ? 'warning' : 'normal';
        setVital('g-hrCard', 'g-hr', 'g-hrStatus', d.heart_rate, hrStatus,
            hrStatus === 'emergency' ? 'CRITICAL' : hrStatus === 'warning' ? 'Elevated' : 'Normal');
    }
    if (d.spo2 != null) {
        const spStatus = d.spo2 < 90 ? 'emergency' : d.spo2 < 94 ? 'warning' : 'normal';
        setVital('g-spo2Card', 'g-spo2', 'g-spo2Status', d.spo2, spStatus,
            spStatus === 'emergency' ? 'CRITICAL' : spStatus === 'warning' ? 'Low' : 'Normal');
    }
    if (d.blood_pressure) {
        document.getElementById('g-bp').textContent = d.blood_pressure;
        setVitalCard('g-bpCard', 'normal');
        setVitalStatus('g-bpStatus', 'Normal', 'normal');
    }
    if (d.temperature != null) {
        const tmpStatus = d.temperature > 38 ? 'warning' : d.temperature < 35 ? 'warning' : 'normal';
        setVital('g-tempCard', 'g-temp', 'g-tempStatus', d.temperature, tmpStatus,
            tmpStatus === 'warning' ? 'Abnormal' : 'Normal');
    }

    // ─── Mood & Risk ─────────────────────────────────────────────
    if (d.mood) {
        document.getElementById('g-moodEmoji').textContent = d.mood_emoji || '😐';
        document.getElementById('g-mood').textContent      = d.mood.charAt(0).toUpperCase() + d.mood.slice(1);
        document.getElementById('g-moodConf').textContent  = d.mood_confidence ? `${d.mood_confidence}% confidence` : '';
    }
    if (d.risk_level) {
        const riskIcons = { low:'✅', medium:'⚠️', high:'🚨' };
        document.getElementById('g-riskIcon').textContent  = riskIcons[d.risk_level] || '—';
        document.getElementById('g-risk').textContent      = d.risk_level.charAt(0).toUpperCase() + d.risk_level.slice(1) + ' Risk';
        document.getElementById('g-riskConf').textContent  = d.risk_confidence ? `${d.risk_confidence}% confidence` : '';

        const riskBox = document.querySelector('.risk-box');
        if (riskBox) {
            const riskBg = { low:'#e8f5e9', medium:'#fff3e0', high:'#ffebee' };
            riskBox.style.background = riskBg[d.risk_level] || '';
        }
    }

    // ─── Active Alerts ───────────────────────────────────────────
    const alertsEl = document.getElementById('g-alertsList');
    const alerts   = d.alerts || [];
    if (!alerts.length) {
        alertsEl.innerHTML = '<div class="no-alerts">No active alerts — all clear ✅</div>';
    } else {
        alertsEl.innerHTML = alerts.map(a => {
            const cls  = a.type === 'emergency' ? 'emergency' : a.type === 'warning' ? 'warning' : 'normal';
            const icon = a.type === 'emergency' ? '🚨' : a.type === 'warning' ? '⚠️' : '✅';
            return `<div class="g-alert-item ${cls}">${icon} ${a.message}</div>`;
        }).join('');
    }

    // ─── Suggestions ─────────────────────────────────────────────
    const sugg = d.suggestions || [];
    document.getElementById('g-suggestions').innerHTML = sugg.length
        ? sugg.map(s => `<div class="suggestion-item"><span class="suggestion-bullet">→</span><span>${s}</span></div>`).join('')
        : '<div class="no-alerts">Waiting for patient data...</div>';

    lastStatus = d.status;
}

function setVital(cardId, valId, statusId, value, status, label) {
    document.getElementById(valId).textContent = typeof value === 'number' && !Number.isInteger(value) ? value.toFixed(1) : value;
    setVitalCard(cardId, status);
    setVitalStatus(statusId, label, status);
}

function setVitalCard(cardId, status) {
    document.getElementById(cardId).className = `gvital-card ${status}`;
}

function setVitalStatus(statusId, label, status) {
    const el = document.getElementById(statusId);
    el.textContent = label;
    el.className   = `gvital-status status-${status}`;
}

// ── Alert History ───────────────────────────────────────────────
async function loadHistory() {
    try {
        const d = await (await fetch('/alert_history')).json();
        const alerts = d.alerts || [];
        document.getElementById('hTotal').textContent     = alerts.length;
        document.getElementById('hEmergency').textContent = alerts.filter(a=>a.type==='emergency').length;
        document.getElementById('hWarning').textContent   = alerts.filter(a=>a.type==='warning').length;
        document.getElementById('hSms').textContent       = alerts.filter(a=>a.sms_sent).length;

        const icon = { emergency:'🚨', warning:'⚠️', high_risk:'📈', normal:'✅' };
        document.getElementById('g-historyList').innerHTML = alerts.length
            ? alerts.map(a => {
                const vitals = a.vitals ? Object.entries(a.vitals).map(([k,v])=>`${k}: ${v}`).join(' | ') : '';
                const sms    = a.sms_sent ? '<span class="sms-tag">📱 SMS sent</span>' : '';
                return `<div class="history-item ${a.type}">
                    <div class="history-badge">${icon[a.type]||'📋'}</div>
                    <div class="history-body">
                        <div class="history-message">${a.message}</div>
                        <div class="history-meta">
                            <span class="history-time">🕐 ${a.timestamp}</span>
                            ${vitals ? `<span>${vitals}</span>` : ''}
                            ${sms}
                        </div>
                    </div>
                </div>`;
            }).join('')
            : '<div class="no-alerts">No history yet.</div>';
    } catch(e) {
        document.getElementById('g-historyList').innerHTML = `<div class="no-alerts">Error: ${e.message}</div>`;
    }
}

async function clearHistory() {
    if (!confirm('Clear all alert history?')) return;
    await fetch('/clear_history', { method:'POST' });
    loadHistory();
}

// ── Init ────────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', () => {
    setStatus('Connecting...', 'warning');
    fetchData();
    loadHistory();
    refreshInterval = setInterval(() => {
        fetchData();
        loadHistory();
    }, 3000);
    document.getElementById('refreshLabel').textContent = 'Refreshing every 3s';
});
