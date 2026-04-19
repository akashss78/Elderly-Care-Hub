import os
import json
import datetime
import numpy as np
import pandas as pd
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)
CORS(app)

# ── In-Memory Alert History ────────────────────────────────────────────────────
alert_history = []  # list of dicts: {timestamp, type, message, vitals}

# ── Models (trained at startup) ───────────────────────────────────────────────
mood_model = None
mood_vectorizer = None
health_model = None
health_label_encoder = None

# ── Twilio Setup ───────────────────────────────────────────────────────────────
TWILIO_ENABLED = False
twilio_client = None

def init_twilio():
    global TWILIO_ENABLED, twilio_client
    account_sid = os.environ.get('TWILIO_ACCOUNT_SID', '').strip()
    auth_token  = os.environ.get('TWILIO_AUTH_TOKEN', '').strip()
    if account_sid and auth_token:
        try:
            from twilio.rest import Client
            twilio_client = Client(account_sid, auth_token)
            TWILIO_ENABLED = True
            print("Twilio SMS enabled.")
        except Exception as e:
            print(f"Twilio init failed: {e}")
    else:
        print("Twilio credentials not set — SMS disabled.")

def send_sms(message):
    if not TWILIO_ENABLED or twilio_client is None:
        print(f"[SMS SKIPPED — Twilio not configured] {message}")
        return False, "Twilio not configured"
    from_number  = os.environ.get('TWILIO_FROM_NUMBER', '').strip()
    to_number    = os.environ.get('CAREGIVER_PHONE', '').strip()
    if not from_number or not to_number:
        return False, "Phone numbers not configured"
    try:
        msg = twilio_client.messages.create(
            body=message, from_=from_number, to=to_number
        )
        print(f"SMS sent: {msg.sid}")
        return True, msg.sid
    except Exception as e:
        print(f"SMS failed: {e}")
        return False, str(e)

# ── Model Training ─────────────────────────────────────────────────────────────

def train_mood_model():
    global mood_model, mood_vectorizer
    data_path = os.path.join(os.path.dirname(__file__), 'data', 'mood_data.csv')
    df = pd.read_csv(data_path)
    X = df['text'].values
    y = df['mood'].values
    mood_vectorizer = TfidfVectorizer(max_features=500, stop_words='english', ngram_range=(1, 2))
    X_tfidf = mood_vectorizer.fit_transform(X)
    mood_model = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
    mood_model.fit(X_tfidf, y)
    print("Mood model trained.")

def train_health_model():
    global health_model, health_label_encoder
    data_path = os.path.join(os.path.dirname(__file__), 'data', 'health_data.csv')
    df = pd.read_csv(data_path)
    feature_cols = ['age', 'heart_rate', 'spo2', 'blood_pressure_systolic',
                    'blood_pressure_diastolic', 'temperature', 'has_diabetes',
                    'has_hypertension', 'has_heart_disease']
    X = df[feature_cols].values
    y = df['risk_level'].values
    health_label_encoder = LabelEncoder()
    y_encoded = health_label_encoder.fit_transform(y)
    health_model = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=5)
    health_model.fit(X, y_encoded)
    print("Health model trained.")

# ── Smart Suggestion Engine ────────────────────────────────────────────────────

def get_smart_suggestions(mood, risk_level, heart_rate, spo2):
    """Combined mood + health suggestion engine."""
    suggestions = []
    actions = []

    # Mood-based suggestions
    mood_map = {
        'happy': {
            'suggestions': [
                "Great to see you in good spirits! Stay active and share your joy.",
                "This is a perfect time for a gentle 20-minute walk outside.",
                "Consider calling a loved one to share your positive mood.",
            ],
            'activity': 'social',
        },
        'sad': {
            'suggestions': [
                "It is okay to feel sad — please talk to someone you trust.",
                "Listening to calming music may help lift your spirits.",
                "Consider calling a family member or friend for company.",
                "If sadness persists for more than 2 days, please see your doctor.",
            ],
            'activity': 'music',
        },
        'low': {
            'suggestions': [
                "Your energy seems low — a short 10-minute walk may help.",
                "Drink a glass of water and have a light, nutritious snack.",
                "Gentle stretching or deep breathing can improve energy levels.",
            ],
            'activity': 'walking',
        },
        'anxious': {
            'suggestions': [
                "Try box breathing: inhale 4 counts, hold 4, exhale 4, hold 4.",
                "Ground yourself: name 5 things you can see, 4 you can touch.",
                "Speak with your caregiver or doctor if anxiety is frequent.",
                "Gentle yoga or a quiet walk can reduce anxiety.",
            ],
            'activity': 'breathing',
        },
        'neutral': [
            "You seem balanced. Maintain your healthy routine today.",
            "A gentle 30-minute walk is always a good choice.",
            "Stay hydrated with at least 8 glasses of water today.",
        ],
        'angry': [
            "Take 5 slow, deep breaths before responding to any stressor.",
            "Step away from frustrating situations for a short break.",
            "A brief walk can help release tension safely.",
        ],
        'confused': [
            "Take things one step at a time — no need to rush.",
            "Write down your thoughts to organize them clearly.",
            "Ask a caregiver or family member for help if needed.",
        ],
    }

    mood_data = mood_map.get(mood, {})
    if isinstance(mood_data, dict):
        suggestions.extend(mood_data.get('suggestions', []))
        act = mood_data.get('activity')
        if act == 'music':
            actions.append({'icon': '🎵', 'label': 'Play calming music', 'type': 'orange'})
        elif act == 'walking':
            actions.append({'icon': '🚶', 'label': 'Start a gentle walk', 'type': 'green'})
        elif act == 'social':
            actions.append({'icon': '📞', 'label': 'Call a loved one', 'type': 'green'})
        elif act == 'breathing':
            actions.append({'icon': '🧘', 'label': 'Try breathing exercise', 'type': 'orange'})
    else:
        suggestions.extend(mood_data)

    # Health-based additions
    if risk_level == 'high':
        suggestions.insert(0, "URGENT: Your health risk is HIGH. Contact your caregiver or doctor immediately.")
        actions.append({'icon': '🚨', 'label': 'Alert caregiver', 'type': 'red'})
    elif risk_level == 'medium':
        suggestions.append("Monitor your vitals every few hours and rest adequately.")
        actions.append({'icon': '⚠️', 'label': 'Monitor closely', 'type': 'orange'})

    # Vitals-based additions
    if heart_rate > 100:
        suggestions.append("Your heart rate is elevated — sit and rest, avoid exertion.")
    if spo2 < 94:
        suggestions.append("Your oxygen level is low — sit upright, breathe slowly and deeply.")

    # Cross-feature: sad + high risk → alert caregiver suggestion
    if mood in ('sad', 'anxious', 'low') and risk_level in ('medium', 'high'):
        suggestions.append("Your mood and health both need attention — please contact your caregiver today.")
        actions.append({'icon': '📋', 'label': 'Contact caregiver', 'type': 'red'})

    return suggestions[:5], actions

def get_mood_suggestions(mood):
    s, _ = get_smart_suggestions(mood, 'low', 75, 97)
    return s

def get_health_suggestions(risk_level):
    base = {
        'low': [
            "Your health indicators look good. Keep maintaining a healthy lifestyle.",
            "Continue regular light exercise like walking for 30 minutes daily.",
            "Stay hydrated with at least 8 glasses of water per day.",
            "Maintain regular doctor check-ups every 6 months.",
        ],
        'medium': [
            "Your health needs attention. Please monitor your vitals regularly.",
            "Consult your doctor about your current readings.",
            "Maintain a low-sodium, heart-healthy diet.",
            "Avoid strenuous activities and prioritize rest.",
        ],
        'high': [
            "URGENT: Your health indicators suggest elevated risk. Seek medical attention.",
            "Contact your doctor or emergency services immediately if you feel unwell.",
            "Avoid physical exertion until you consult a healthcare provider.",
            "Ensure someone is with you or nearby for support.",
        ],
    }
    return base.get(risk_level, ["Please consult your healthcare provider."])

# ── Alert History Helper ───────────────────────────────────────────────────────

def log_alert(alert_type, message, vitals=None, sms_sent=False):
    alert_history.append({
        'timestamp': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'type': alert_type,
        'message': message,
        'vitals': vitals or {},
        'sms_sent': sms_sent,
    })
    if len(alert_history) > 100:
        alert_history.pop(0)

# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/predict_mood', methods=['POST'])
def predict_mood():
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        if not text:
            return jsonify({'error': 'Please provide text input'}), 400
        if mood_model is None:
            return jsonify({'error': 'Mood model not loaded'}), 500

        text_tfidf = mood_vectorizer.transform([text])
        mood = mood_model.predict(text_tfidf)[0]
        confidence = float(max(mood_model.predict_proba(text_tfidf)[0])) * 100
        suggestions = get_mood_suggestions(mood)

        mood_emojis = {
            'happy': '😊', 'sad': '😢', 'anxious': '😰',
            'neutral': '😐', 'angry': '😠', 'confused': '😕', 'low': '😔',
        }

        return jsonify({
            'mood': mood,
            'confidence': round(confidence, 1),
            'emoji': mood_emojis.get(mood, '😐'),
            'suggestions': suggestions,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/predict_health', methods=['POST'])
def predict_health():
    try:
        data = request.get_json()
        for field in ['age', 'heart_rate', 'spo2']:
            if field not in data:
                return jsonify({'error': f'Missing field: {field}'}), 400

        age           = float(data.get('age', 70))
        heart_rate    = float(data.get('heart_rate', 75))
        spo2          = float(data.get('spo2', 97))
        bp_sys        = float(data.get('blood_pressure_systolic', 120))
        bp_dia        = float(data.get('blood_pressure_diastolic', 80))
        temperature   = float(data.get('temperature', 36.6))
        has_diabetes  = int(data.get('has_diabetes', 0))
        has_htn       = int(data.get('has_hypertension', 0))
        has_hd        = int(data.get('has_heart_disease', 0))
        mood          = data.get('mood', 'neutral')

        alerts = []
        emergency = False
        sms_results = []

        # Rule-based alerts
        if heart_rate > 120:
            msg = f'EMERGENCY: Heart rate critically high ({heart_rate} bpm). Seek immediate help!'
            alerts.append({'type': 'emergency', 'message': msg, 'severity': 'critical'})
            emergency = True
            ok, sid = send_sms(
                f"ElderCare EMERGENCY ALERT!\nHeart Rate: {heart_rate} bpm (CRITICAL)\nSpO2: {spo2}%\nAction: Call patient immediately!"
            )
            sms_results.append({'sent': ok, 'detail': sid})
            log_alert('emergency', msg, {'heart_rate': heart_rate, 'spo2': spo2}, sms_sent=ok)
        elif heart_rate > 100:
            msg = f'WARNING: Heart rate elevated ({heart_rate} bpm). Rest and monitor.'
            alerts.append({'type': 'warning', 'message': msg, 'severity': 'high'})
            log_alert('warning', msg, {'heart_rate': heart_rate, 'spo2': spo2})

        if spo2 < 90:
            msg = f'EMERGENCY: Blood oxygen critically low (SpO2: {spo2}%). Call emergency NOW!'
            alerts.append({'type': 'emergency', 'message': msg, 'severity': 'critical'})
            emergency = True
            ok, sid = send_sms(
                f"ElderCare EMERGENCY ALERT!\nSpO2: {spo2}% (CRITICALLY LOW)\nHeart Rate: {heart_rate} bpm\nAction: Call emergency services immediately!"
            )
            sms_results.append({'sent': ok, 'detail': sid})
            log_alert('emergency', msg, {'heart_rate': heart_rate, 'spo2': spo2}, sms_sent=ok)
        elif spo2 < 94:
            msg = f'WARNING: Blood oxygen below normal (SpO2: {spo2}%). Seek medical advice.'
            alerts.append({'type': 'warning', 'message': msg, 'severity': 'high'})
            log_alert('warning', msg, {'heart_rate': heart_rate, 'spo2': spo2})

        # ML prediction
        if health_model is None:
            return jsonify({'error': 'Health model not loaded'}), 500
        features = np.array([[age, heart_rate, spo2, bp_sys, bp_dia, temperature,
                               has_diabetes, has_htn, has_hd]])
        risk_level = health_label_encoder.inverse_transform(health_model.predict(features))[0]
        confidence = float(max(health_model.predict_proba(features)[0])) * 100

        # Smart suggestions combining mood + health
        suggestions, actions = get_smart_suggestions(mood, risk_level, heart_rate, spo2)

        # High-risk SMS (if not already sent for vitals)
        if risk_level == 'high' and not emergency:
            ok, sid = send_sms(
                f"ElderCare Health Alert!\nRisk Level: HIGH\nHeart Rate: {heart_rate} bpm | SpO2: {spo2}%\nPlease check on your patient."
            )
            sms_results.append({'sent': ok, 'detail': sid})
            log_alert('high_risk', f'High risk detected — ML model prediction', {'heart_rate': heart_rate, 'spo2': spo2, 'risk': risk_level}, sms_sent=ok)

        return jsonify({
            'risk_level': risk_level,
            'confidence': round(confidence, 1),
            'color': {'low': 'green', 'medium': 'orange', 'high': 'red'}.get(risk_level, 'orange'),
            'alerts': alerts,
            'emergency': emergency,
            'suggestions': suggestions,
            'actions': actions,
            'sms': sms_results,
            'sms_enabled': TWILIO_ENABLED,
            'vitals': {
                'heart_rate': heart_rate,
                'spo2': spo2,
                'blood_pressure': f'{int(bp_sys)}/{int(bp_dia)}',
                'temperature': temperature,
            },
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/monitor_vitals', methods=['POST'])
def monitor_vitals():
    try:
        data = request.get_json()
        heart_rate = float(data.get('heart_rate', 75))
        spo2 = float(data.get('spo2', 97))

        alerts = []
        status = 'normal'
        sms_sent = False

        if heart_rate > 120:
            msg = f'EMERGENCY ALERT! Heart rate is {heart_rate} bpm — dangerously high!'
            alerts.append({'type': 'emergency', 'message': msg, 'severity': 'critical', 'color': 'red'})
            status = 'emergency'
            ok, _ = send_sms(f"ElderCare EMERGENCY!\nHeart Rate: {heart_rate} bpm (CRITICAL)\nSpO2: {spo2}%\nPlease check immediately!")
            sms_sent = ok
            log_alert('emergency', msg, {'heart_rate': heart_rate, 'spo2': spo2}, sms_sent=ok)
        elif heart_rate > 100:
            msg = f'CAUTION: Heart rate elevated at {heart_rate} bpm. Please rest.'
            alerts.append({'type': 'warning', 'message': msg, 'severity': 'high', 'color': 'orange'})
            status = 'warning'
            log_alert('warning', msg, {'heart_rate': heart_rate, 'spo2': spo2})
        elif heart_rate < 50:
            msg = f'CAUTION: Heart rate unusually low at {heart_rate} bpm. Consult a doctor.'
            alerts.append({'type': 'warning', 'message': msg, 'severity': 'high', 'color': 'orange'})
            status = 'warning'
            log_alert('warning', msg, {'heart_rate': heart_rate, 'spo2': spo2})

        if spo2 < 90:
            msg = f'EMERGENCY ALERT! Blood oxygen critically low at {spo2}%!'
            alerts.append({'type': 'emergency', 'message': msg, 'severity': 'critical', 'color': 'red'})
            status = 'emergency'
            ok, _ = send_sms(f"ElderCare EMERGENCY!\nSpO2: {spo2}% (CRITICALLY LOW)\nHeart Rate: {heart_rate} bpm\nCall emergency services now!")
            sms_sent = ok
            log_alert('emergency', msg, {'heart_rate': heart_rate, 'spo2': spo2}, sms_sent=ok)
        elif spo2 < 94:
            msg = f'WARNING: Blood oxygen low at {spo2}%. Seek medical attention.'
            alerts.append({'type': 'warning', 'message': msg, 'severity': 'high', 'color': 'orange'})
            if status != 'emergency':
                status = 'warning'
            log_alert('warning', msg, {'heart_rate': heart_rate, 'spo2': spo2})

        if not alerts:
            alerts.append({'type': 'normal', 'message': f'Vitals normal — HR: {int(heart_rate)} bpm | SpO2: {spo2}%', 'severity': 'low', 'color': 'green'})

        return jsonify({
            'status': status,
            'alerts': alerts,
            'heart_rate': heart_rate,
            'spo2': spo2,
            'sms_sent': sms_sent,
            'sms_enabled': TWILIO_ENABLED,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/get_suggestions', methods=['POST'])
def get_suggestions():
    """Smart suggestion engine endpoint."""
    try:
        data = request.get_json()
        mood       = data.get('mood', 'neutral')
        risk_level = data.get('risk_level', 'low')
        heart_rate = float(data.get('heart_rate', 75))
        spo2       = float(data.get('spo2', 97))
        suggestions, actions = get_smart_suggestions(mood, risk_level, heart_rate, spo2)
        return jsonify({'suggestions': suggestions, 'actions': actions})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/alert_history', methods=['GET'])
def get_alert_history():
    return jsonify({
        'alerts': list(reversed(alert_history)),
        'count': len(alert_history),
        'sms_enabled': TWILIO_ENABLED,
    })

@app.route('/clear_history', methods=['POST'])
def clear_history():
    alert_history.clear()
    return jsonify({'success': True})

@app.route('/sms_status', methods=['GET'])
def sms_status():
    return jsonify({
        'enabled': TWILIO_ENABLED,
        'caregiver': bool(os.environ.get('CAREGIVER_PHONE')),
        'from_number': bool(os.environ.get('TWILIO_FROM_NUMBER')),
    })

if __name__ == '__main__':
    print("Training mood model...")
    train_mood_model()
    print("Training health model...")
    train_health_model()
    print("Initialising Twilio...")
    init_twilio()
    port = int(os.environ.get('PORT', 5000))
    print(f"Starting ElderCare AI on port {port}...")
    app.run(host='0.0.0.0', port=port, debug=False)
