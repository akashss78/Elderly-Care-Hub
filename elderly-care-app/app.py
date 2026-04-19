import os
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

# ── Shared State ───────────────────────────────────────────────────────────────
alert_history = []  # {timestamp, type, message, vitals, sms_sent}

latest_data = {
    'mood': None, 'mood_emoji': '😐', 'mood_confidence': 0,
    'heart_rate': None, 'spo2': None, 'blood_pressure': '--/--',
    'temperature': None, 'risk_level': None, 'risk_confidence': 0,
    'alerts': [], 'suggestions': [], 'last_updated': None,
    'status': 'waiting',
}

# ── ML Models ──────────────────────────────────────────────────────────────────
mood_model      = None
mood_vectorizer = None
health_model    = None
health_le       = None

# ── Twilio ─────────────────────────────────────────────────────────────────────
TWILIO_ENABLED = False
twilio_client  = None

def init_twilio():
    global TWILIO_ENABLED, twilio_client
    sid   = os.environ.get('TWILIO_ACCOUNT_SID', '').strip()
    token = os.environ.get('TWILIO_AUTH_TOKEN',  '').strip()
    if sid and token:
        try:
            from twilio.rest import Client
            twilio_client  = Client(sid, token)
            TWILIO_ENABLED = True
            print("Twilio SMS enabled.")
        except Exception as e:
            print(f"Twilio init failed: {e}")
    else:
        print("Twilio not configured — SMS disabled.")

def send_sms(body):
    if not TWILIO_ENABLED or not twilio_client:
        print(f"[SMS SKIPPED] {body}")
        return False, "Twilio not configured"
    frm = os.environ.get('TWILIO_FROM_NUMBER', '').strip()
    to  = os.environ.get('CAREGIVER_PHONE',    '').strip()
    if not frm or not to:
        return False, "Phone numbers missing"
    try:
        m = twilio_client.messages.create(body=body, from_=frm, to=to)
        print(f"SMS sent: {m.sid}")
        return True, m.sid
    except Exception as e:
        print(f"SMS failed: {e}")
        return False, str(e)

# ── Model Training ─────────────────────────────────────────────────────────────
def train_mood_model():
    global mood_model, mood_vectorizer
    path = os.path.join(os.path.dirname(__file__), 'data', 'mood_data.csv')
    df   = pd.read_csv(path)
    mood_vectorizer = TfidfVectorizer(max_features=500, stop_words='english', ngram_range=(1, 2))
    X = mood_vectorizer.fit_transform(df['text'].values)
    mood_model = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
    mood_model.fit(X, df['mood'].values)
    print("Mood model trained.")

def train_health_model():
    global health_model, health_le
    path = os.path.join(os.path.dirname(__file__), 'data', 'health_data.csv')
    df   = pd.read_csv(path)
    cols = ['age','heart_rate','spo2','blood_pressure_systolic',
            'blood_pressure_diastolic','temperature',
            'has_diabetes','has_hypertension','has_heart_disease']
    health_le    = LabelEncoder()
    y_enc        = health_le.fit_transform(df['risk_level'].values)
    health_model = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=5)
    health_model.fit(df[cols].values, y_enc)
    print("Health model trained.")

# ── Suggestion Engine ──────────────────────────────────────────────────────────
def get_smart_suggestions(mood, risk_level, heart_rate, spo2):
    suggestions, actions = [], []

    mood_map = {
        'happy':   {'s': ["Great spirits! Keep that energy going with a short walk.",
                          "Call a loved one and share your positive mood today.",
                          "This is a great time for light stretching or a hobby."],
                    'a': ('📞', 'Call a loved one', 'green')},
        'sad':     {'s': ["It is okay to feel sad — please talk to someone you trust.",
                          "Listening to soft, calming music may help lift your spirits.",
                          "If sadness persists over 2 days, please see your doctor."],
                    'a': ('🎵', 'Play calming music', 'orange')},
        'low':     {'s': ["Energy seems low — a 10-minute walk may help you feel better.",
                          "Drink a glass of water and have a light, nutritious snack.",
                          "Gentle stretching or deep breathing improves energy levels."],
                    'a': ('🚶', 'Take a gentle walk', 'green')},
        'anxious': {'s': ["Try box breathing: inhale 4 counts, hold 4, exhale 4, hold 4.",
                          "Ground yourself: name 5 things you see, 4 you can touch.",
                          "Gentle yoga or a quiet walk can ease anxiety."],
                    'a': ('🧘', 'Breathing exercise', 'orange')},
        'neutral': {'s': ["You seem balanced — keep your healthy routine going today.",
                          "A gentle 30-minute walk is always a good idea.",
                          "Stay hydrated with at least 8 glasses of water."], 'a': None},
        'angry':   {'s': ["Take 5 slow deep breaths before responding to any stressor.",
                          "Step away briefly from frustrating situations.",
                          "A short walk can help release tension safely."], 'a': None},
        'confused':{'s': ["Take things one step at a time — no need to rush.",
                          "Write your thoughts down to organize them.",
                          "Ask a caregiver or family member for help if needed."], 'a': None},
    }

    md = mood_map.get(mood, mood_map['neutral'])
    suggestions.extend(md['s'])
    if md['a']:
        suggestions.append(f"Suggested activity: {md['a'][1]}")
        actions.append({'icon': md['a'][0], 'label': md['a'][1], 'type': md['a'][2]})

    if risk_level == 'high':
        suggestions.insert(0, "URGENT: Health risk is HIGH — contact your caregiver or doctor now.")
        actions.append({'icon': '🚨', 'label': 'Alert caregiver', 'type': 'red'})
    elif risk_level == 'medium':
        suggestions.append("Monitor your vitals every few hours and rest well.")
        actions.append({'icon': '⚠️', 'label': 'Monitor closely', 'type': 'orange'})

    if heart_rate > 100:
        suggestions.append("Heart rate elevated — sit, rest, and avoid exertion.")
    if spo2 < 94:
        suggestions.append("Oxygen low — sit upright and breathe slowly and deeply.")

    if mood in ('sad', 'anxious', 'low') and risk_level in ('medium', 'high'):
        suggestions.append("Your mood and health both need attention — please contact your caregiver today.")
        actions.append({'icon': '📋', 'label': 'Contact caregiver', 'type': 'red'})

    return suggestions[:5], actions

# ── Alert Logging ──────────────────────────────────────────────────────────────
def log_alert(atype, message, vitals=None, sms_sent=False):
    alert_history.append({
        'timestamp': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'type': atype, 'message': message,
        'vitals': vitals or {}, 'sms_sent': sms_sent,
    })
    if len(alert_history) > 100:
        alert_history.pop(0)

# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/patient')
def patient():
    return render_template('patient.html')

@app.route('/guardian')
def guardian():
    return render_template('guardian.html')

@app.route('/get_data')
def get_data():
    return jsonify(latest_data)

@app.route('/predict_mood', methods=['POST'])
def predict_mood():
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        vec  = mood_vectorizer.transform([text])
        mood = mood_model.predict(vec)[0]
        conf = float(max(mood_model.predict_proba(vec)[0])) * 100
        emojis = {'happy':'😊','sad':'😢','anxious':'😰','neutral':'😐',
                  'angry':'😠','confused':'😕','low':'😔'}
        suggs, _ = get_smart_suggestions(mood, 'low', 75, 97)

        latest_data['mood']            = mood
        latest_data['mood_emoji']      = emojis.get(mood, '😐')
        latest_data['mood_confidence'] = round(conf, 1)
        latest_data['last_updated']    = datetime.datetime.now().strftime('%H:%M:%S')

        return jsonify({'mood': mood, 'confidence': round(conf, 1),
                        'emoji': emojis.get(mood, '😐'), 'suggestions': suggs})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/predict_health', methods=['POST'])
def predict_health():
    try:
        data = request.get_json()
        age   = float(data.get('age', 70))
        hr    = float(data.get('heart_rate', 75))
        spo2  = float(data.get('spo2', 97))
        bps   = float(data.get('blood_pressure_systolic', 120))
        bpd   = float(data.get('blood_pressure_diastolic', 80))
        temp  = float(data.get('temperature', 36.6))
        diab  = int(data.get('has_diabetes', 0))
        htn   = int(data.get('has_hypertension', 0))
        hd    = int(data.get('has_heart_disease', 0))
        mood  = data.get('mood', 'neutral')

        alerts, emergency, sms_results = [], False, []

        # Rule-based checks + SMS
        if hr > 120:
            msg = f'EMERGENCY: Heart rate critically high ({hr} bpm)!'
            alerts.append({'type':'emergency','message':msg,'severity':'critical'})
            emergency = True
            ok, sid = send_sms(
                f"Emergency Alert!\nHeart Rate: {hr} bpm (CRITICAL)\nSpO2: {spo2}%\nImmediate attention required.")
            sms_results.append({'sent':ok,'detail':sid})
            log_alert('emergency', msg, {'heart_rate':hr,'spo2':spo2}, sms_sent=ok)
        elif hr > 100:
            msg = f'WARNING: Heart rate elevated ({hr} bpm). Please rest.'
            alerts.append({'type':'warning','message':msg,'severity':'high'})
            log_alert('warning', msg, {'heart_rate':hr,'spo2':spo2})

        if spo2 < 90:
            msg = f'EMERGENCY: Blood oxygen critically low (SpO2: {spo2}%)!'
            alerts.append({'type':'emergency','message':msg,'severity':'critical'})
            emergency = True
            ok, sid = send_sms(
                f"Emergency Alert!\nSpO2: {spo2}% (CRITICALLY LOW)\nHeart Rate: {hr} bpm\nImmediate attention required.")
            sms_results.append({'sent':ok,'detail':sid})
            log_alert('emergency', msg, {'heart_rate':hr,'spo2':spo2}, sms_sent=ok)
        elif spo2 < 94:
            msg = f'WARNING: Blood oxygen low (SpO2: {spo2}%). Seek advice.'
            alerts.append({'type':'warning','message':msg,'severity':'high'})
            log_alert('warning', msg, {'heart_rate':hr,'spo2':spo2})

        # ML prediction
        feats = np.array([[age, hr, spo2, bps, bpd, temp, diab, htn, hd]])
        risk  = health_le.inverse_transform(health_model.predict(feats))[0]
        conf  = float(max(health_model.predict_proba(feats)[0])) * 100
        suggs, actions = get_smart_suggestions(mood, risk, hr, spo2)

        if risk == 'high' and not emergency:
            ok, sid = send_sms(
                f"Emergency Alert!\nHeart Rate: {hr} bpm\nSpO2: {spo2}%\nImmediate attention required.")
            sms_results.append({'sent':ok,'detail':sid})
            log_alert('high_risk','High risk — ML prediction',
                      {'heart_rate':hr,'spo2':spo2,'risk':risk}, sms_sent=ok)

        # Update latest_data for Guardian Portal
        latest_data.update({
            'heart_rate': hr, 'spo2': spo2,
            'blood_pressure': f'{int(bps)}/{int(bpd)}',
            'temperature': temp, 'risk_level': risk,
            'risk_confidence': round(conf,1), 'alerts': alerts,
            'suggestions': suggs,
            'last_updated': datetime.datetime.now().strftime('%H:%M:%S'),
            'status': 'emergency' if emergency else ('warning' if alerts else 'normal'),
        })

        return jsonify({
            'risk_level': risk, 'confidence': round(conf,1),
            'color': {'low':'green','medium':'orange','high':'red'}.get(risk,'orange'),
            'alerts': alerts, 'emergency': emergency,
            'suggestions': suggs, 'actions': actions,
            'sms': sms_results, 'sms_enabled': TWILIO_ENABLED,
            'vitals': {'heart_rate':hr,'spo2':spo2,
                       'blood_pressure':f'{int(bps)}/{int(bpd)}','temperature':temp},
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/monitor_vitals', methods=['POST'])
def monitor_vitals():
    try:
        data = request.get_json()
        hr   = float(data.get('heart_rate', 75))
        spo2 = float(data.get('spo2', 97))
        alerts, status, sms_sent = [], 'normal', False

        if hr > 120:
            msg = f'EMERGENCY: Heart rate {hr} bpm — dangerously high!'
            alerts.append({'type':'emergency','message':msg,'severity':'critical','color':'red'})
            status = 'emergency'
            ok, _ = send_sms(f"Emergency Alert!\nHeart Rate: {hr} bpm\nSpO2: {spo2}%\nImmediate attention required.")
            sms_sent = ok
            log_alert('emergency', msg, {'heart_rate':hr,'spo2':spo2}, sms_sent=ok)
        elif hr > 100:
            msg = f'CAUTION: Heart rate elevated at {hr} bpm.'
            alerts.append({'type':'warning','message':msg,'severity':'high','color':'orange'})
            status = 'warning'
            log_alert('warning', msg, {'heart_rate':hr,'spo2':spo2})
        elif hr < 50:
            msg = f'CAUTION: Heart rate unusually low at {hr} bpm.'
            alerts.append({'type':'warning','message':msg,'severity':'high','color':'orange'})
            status = 'warning'
            log_alert('warning', msg, {'heart_rate':hr,'spo2':spo2})

        if spo2 < 90:
            msg = f'EMERGENCY: Blood oxygen critically low at {spo2}%!'
            alerts.append({'type':'emergency','message':msg,'severity':'critical','color':'red'})
            status = 'emergency'
            ok, _ = send_sms(f"Emergency Alert!\nSpO2: {spo2}%\nHeart Rate: {hr} bpm\nImmediate attention required.")
            sms_sent = ok
            log_alert('emergency', msg, {'heart_rate':hr,'spo2':spo2}, sms_sent=ok)
        elif spo2 < 94:
            msg = f'WARNING: Blood oxygen low at {spo2}%.'
            alerts.append({'type':'warning','message':msg,'severity':'high','color':'orange'})
            if status != 'emergency':
                status = 'warning'
            log_alert('warning', msg, {'heart_rate':hr,'spo2':spo2})

        if not alerts:
            alerts.append({'type':'normal','message':f'Vitals normal — HR: {int(hr)} bpm | SpO2: {spo2}%','severity':'low','color':'green'})

        latest_data.update({
            'heart_rate':hr,'spo2':spo2,
            'last_updated':datetime.datetime.now().strftime('%H:%M:%S'),
            'alerts':alerts,'status':status,
        })

        return jsonify({'status':status,'alerts':alerts,'heart_rate':hr,'spo2':spo2,
                        'sms_sent':sms_sent,'sms_enabled':TWILIO_ENABLED})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/alert_history')
def get_alert_history():
    return jsonify({'alerts':list(reversed(alert_history)),
                    'count':len(alert_history),'sms_enabled':TWILIO_ENABLED})

@app.route('/clear_history', methods=['POST'])
def clear_history():
    alert_history.clear()
    return jsonify({'success': True})

@app.route('/sms_status')
def sms_status():
    return jsonify({'enabled':TWILIO_ENABLED,
                    'caregiver':bool(os.environ.get('CAREGIVER_PHONE')),
                    'from_number':bool(os.environ.get('TWILIO_FROM_NUMBER'))})

if __name__ == '__main__':
    train_mood_model()
    train_health_model()
    init_twilio()
    port = int(os.environ.get('PORT', 5000))
    print(f"Starting ElderCare AI on port {port}...")
    app.run(host='0.0.0.0', port=port, debug=False)
