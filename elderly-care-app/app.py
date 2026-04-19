import os
import pickle
import numpy as np
import pandas as pd
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)
CORS(app)

MODEL_DIR = os.path.join(os.path.dirname(__file__), 'models')
os.makedirs(MODEL_DIR, exist_ok=True)

mood_model = None
mood_vectorizer = None
health_model = None
health_label_encoder = None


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

    print("Mood model trained successfully.")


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

    print("Health model trained successfully.")


def get_mood_suggestions(mood):
    suggestions = {
        'happy': [
            "Great to see you in good spirits! Keep up the positive energy.",
            "Consider sharing your happiness with loved ones today.",
            "This is a perfect time for light exercises like a gentle walk.",
        ],
        'sad': [
            "It's okay to feel sad. Please talk to someone you trust.",
            "Consider calling a family member or friend for company.",
            "Gentle activities like listening to music or reading may help.",
            "If sadness persists, please consult your doctor.",
        ],
        'anxious': [
            "Try deep breathing: inhale for 4 counts, hold for 4, exhale for 4.",
            "Grounding exercises can help: name 5 things you can see around you.",
            "Consider speaking with your caregiver or doctor about your anxiety.",
            "Gentle stretching or yoga may reduce anxiety.",
        ],
        'neutral': [
            "You seem balanced today. Maintain a healthy routine.",
            "A gentle walk outdoors may boost your mood.",
            "Stay hydrated and eat balanced meals today.",
        ],
        'angry': [
            "Try to take slow, deep breaths to calm yourself.",
            "Step away from stressful situations for a few minutes.",
            "Talk to someone you trust about what is bothering you.",
            "Gentle physical activity like walking can help release tension.",
        ],
        'confused': [
            "Take things one step at a time. No need to rush.",
            "Write down your thoughts to organize them.",
            "Ask a caregiver or family member for assistance.",
            "Rest and adequate sleep can help clear confusion.",
        ],
    }
    return suggestions.get(mood, ["Stay positive and take care of yourself."])


def get_health_suggestions(risk_level):
    suggestions = {
        'low': [
            "Your health indicators look good. Keep maintaining a healthy lifestyle.",
            "Continue regular light exercise like walking for 30 minutes daily.",
            "Stay hydrated with at least 8 glasses of water per day.",
            "Maintain regular doctor check-ups every 6 months.",
        ],
        'medium': [
            "Your health needs some attention. Please monitor your vitals regularly.",
            "Consult your doctor about your current readings.",
            "Maintain a low-sodium, heart-healthy diet.",
            "Avoid strenuous activities and prioritize rest.",
            "Track your blood pressure and heart rate daily.",
        ],
        'high': [
            "URGENT: Your health indicators suggest elevated risk. Seek medical attention.",
            "Contact your doctor or emergency services immediately if you feel unwell.",
            "Avoid physical exertion until you consult a healthcare provider.",
            "Ensure someone is with you or nearby for support.",
            "Take prescribed medications as directed by your doctor.",
        ],
    }
    return suggestions.get(risk_level, ["Please consult your healthcare provider."])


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

        if mood_model is None or mood_vectorizer is None:
            return jsonify({'error': 'Mood model not loaded'}), 500

        text_tfidf = mood_vectorizer.transform([text])
        mood = mood_model.predict(text_tfidf)[0]
        probabilities = mood_model.predict_proba(text_tfidf)[0]
        confidence = float(max(probabilities)) * 100

        suggestions = get_mood_suggestions(mood)

        mood_emojis = {
            'happy': '😊',
            'sad': '😢',
            'anxious': '😰',
            'neutral': '😐',
            'angry': '😠',
            'confused': '😕',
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

        required_fields = ['age', 'heart_rate', 'spo2']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400

        age = float(data.get('age', 70))
        heart_rate = float(data.get('heart_rate', 75))
        spo2 = float(data.get('spo2', 97))
        bp_systolic = float(data.get('blood_pressure_systolic', 120))
        bp_diastolic = float(data.get('blood_pressure_diastolic', 80))
        temperature = float(data.get('temperature', 36.6))
        has_diabetes = int(data.get('has_diabetes', 0))
        has_hypertension = int(data.get('has_hypertension', 0))
        has_heart_disease = int(data.get('has_heart_disease', 0))

        alerts = []
        emergency = False

        if heart_rate > 120:
            alerts.append({
                'type': 'emergency',
                'message': f'EMERGENCY: Heart rate is critically high ({heart_rate} bpm). Seek immediate medical help!',
                'severity': 'critical'
            })
            emergency = True
        elif heart_rate > 100:
            alerts.append({
                'type': 'warning',
                'message': f'WARNING: Heart rate is elevated ({heart_rate} bpm). Rest and monitor closely.',
                'severity': 'high'
            })

        if spo2 < 90:
            alerts.append({
                'type': 'emergency',
                'message': f'EMERGENCY: Blood oxygen is critically low (SpO2: {spo2}%). Call emergency services NOW!',
                'severity': 'critical'
            })
            emergency = True
        elif spo2 < 94:
            alerts.append({
                'type': 'warning',
                'message': f'WARNING: Blood oxygen is below normal (SpO2: {spo2}%). Seek medical advice.',
                'severity': 'high'
            })

        if health_model is None or health_label_encoder is None:
            return jsonify({'error': 'Health model not loaded'}), 500

        features = np.array([[age, heart_rate, spo2, bp_systolic, bp_diastolic,
                               temperature, has_diabetes, has_hypertension, has_heart_disease]])
        prediction_encoded = health_model.predict(features)[0]
        risk_level = health_label_encoder.inverse_transform([prediction_encoded])[0]

        probabilities = health_model.predict_proba(features)[0]
        confidence = float(max(probabilities)) * 100

        suggestions = get_health_suggestions(risk_level)

        risk_colors = {
            'low': 'green',
            'medium': 'orange',
            'high': 'red',
        }

        return jsonify({
            'risk_level': risk_level,
            'confidence': round(confidence, 1),
            'color': risk_colors.get(risk_level, 'orange'),
            'alerts': alerts,
            'emergency': emergency,
            'suggestions': suggestions,
            'vitals': {
                'heart_rate': heart_rate,
                'spo2': spo2,
                'blood_pressure': f'{int(bp_systolic)}/{int(bp_diastolic)}',
                'temperature': temperature,
            }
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

        if heart_rate > 120:
            alerts.append({
                'type': 'emergency',
                'message': f'EMERGENCY ALERT! Heart rate is {heart_rate} bpm — dangerously high! Call for help immediately!',
                'severity': 'critical',
                'color': 'red'
            })
            status = 'emergency'
        elif heart_rate > 100:
            alerts.append({
                'type': 'warning',
                'message': f'CAUTION: Heart rate elevated at {heart_rate} bpm. Please rest and monitor.',
                'severity': 'high',
                'color': 'orange'
            })
            status = 'warning'
        elif heart_rate < 50:
            alerts.append({
                'type': 'warning',
                'message': f'CAUTION: Heart rate is unusually low at {heart_rate} bpm. Please consult a doctor.',
                'severity': 'high',
                'color': 'orange'
            })
            status = 'warning'

        if spo2 < 90:
            alerts.append({
                'type': 'emergency',
                'message': f'EMERGENCY ALERT! Blood oxygen (SpO2) is critically low at {spo2}%! Call emergency services NOW!',
                'severity': 'critical',
                'color': 'red'
            })
            status = 'emergency'
        elif spo2 < 94:
            alerts.append({
                'type': 'warning',
                'message': f'WARNING: Blood oxygen (SpO2) is low at {spo2}%. Seek medical attention.',
                'severity': 'high',
                'color': 'orange'
            })
            if status != 'emergency':
                status = 'warning'

        if not alerts:
            alerts.append({
                'type': 'normal',
                'message': f'Vitals are normal. Heart Rate: {int(heart_rate)} bpm | SpO2: {spo2}%',
                'severity': 'low',
                'color': 'green'
            })

        return jsonify({
            'status': status,
            'alerts': alerts,
            'heart_rate': heart_rate,
            'spo2': spo2,
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    print("Training mood model...")
    train_mood_model()
    print("Training health model...")
    train_health_model()
    port = int(os.environ.get('PORT', 5000))
    print(f"Models ready. Starting Flask server on port {port}...")
    app.run(host='0.0.0.0', port=port, debug=False)
