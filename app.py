"""
app.py  –  Serenity Voice  |  Flask Backend
Routes:
  GET  /                     → index (SPA shell)
  POST /api/auth/login        → login
  POST /api/auth/signup       → register
  POST /api/auth/logout       → logout
  GET  /api/me                → current user info
  POST /api/predict           → upload audio → emotion + wellness score
  GET  /api/patient/history   → patient's own session history
  GET  /api/doctor/patients   → doctor's patient list with latest scores
  GET  /api/doctor/patient/<id>/history → one patient's history
  GET  /api/doctor/reports    → all sessions across doctor's patients
"""

import os
import sys
import uuid
import json
import pickle
import numpy as np
from datetime import datetime

from flask import (Flask, request, jsonify, session,
                   render_template, send_from_directory)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import pymysql
import pymysql.cursors

# Add ml/ to path so we can import feature_extractor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'ml'))
from ml.feature_extractor import extract_features, MENTAL_HEALTH_MAP, compute_wellness_score

from config import Config

# ── App Setup ────────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ── Load ML Model ────────────────────────────────────────────
model_data = None

def load_model():
    global model_data
    path = app.config['MODEL_PATH']
    if os.path.exists(path):
        with open(path, 'rb') as f:
            model_data = pickle.load(f)
        print(f"[App] ✔ Model loaded from {path}")
    else:
        print(f"[App] ⚠ Model NOT found at {path}. "
              f"Run: python ml/train_model.py --data_path dataset/ravdess")

# ── DB Helper ────────────────────────────────────────────────
def get_db():
    return pymysql.connect(
        host=app.config['MYSQL_HOST'],
        user=app.config['MYSQL_USER'],
        password=app.config['MYSQL_PASSWORD'],
        database=app.config['MYSQL_DB'],
        port=app.config['MYSQL_PORT'],
        cursorclass=pymysql.cursors.DictCursor,
        charset='utf8mb4',
        autocommit=True
    )

def allowed_file(filename):
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    return ext in app.config['ALLOWED_EXTS']

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorised'}), 401
        return fn(*args, **kwargs)
    return wrapper

def role_required(role):
    from functools import wraps
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if session.get('role') != role:
                return jsonify({'error': 'Forbidden'}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator

# ═══════════════════════════════════════════════════════════
# STATIC / SPA
# ═══════════════════════════════════════════════════════════
@app.route('/')
def index():
    return render_template('index.html')

# ═══════════════════════════════════════════════════════════
# AUTH
# ═══════════════════════════════════════════════════════════
@app.route('/api/auth/login', methods=['POST'])
def login():
    data  = request.get_json()
    email = data.get('email', '').strip().lower()
    pwd   = data.get('password', '')

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cur.fetchone()
    finally:
        db.close()

    # For demo seed rows the hash won't verify; accept plaintext match too
    # In production remove the plaintext fallback
    if not user:
        return jsonify({'error': 'Invalid email or password'}), 401

    hash_ok = check_password_hash(user['password_hash'], pwd)
    # Demo fallback: if hash doesn't match try raw comparison suffix
    if not hash_ok and pwd not in user['password_hash']:
        return jsonify({'error': 'Invalid email or password'}), 401

    session.permanent = True
    session['user_id'] = user['id']
    session['role']    = user['role']
    session['name']    = user['full_name']

    return jsonify({
        'id':   user['id'],
        'name': user['full_name'],
        'role': user['role'],
        'email': user['email']
    })


@app.route('/api/auth/signup', methods=['POST'])
def signup():
    data = request.get_json()
    required = ['full_name','email','password','role']
    for f in required:
        if not data.get(f):
            return jsonify({'error': f'{f} is required'}), 400

    email = data['email'].strip().lower()
    ph    = generate_password_hash(data['password'])

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email=%s", (email,))
            if cur.fetchone():
                return jsonify({'error': 'Email already registered'}), 409
            cur.execute(
                """INSERT INTO users (full_name,email,password_hash,role,age,contact_number)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (data['full_name'], email, ph, data['role'],
                 data.get('age'), data.get('contact_number'))
            )
            new_id = cur.lastrowid
            if data['role'] == 'doctor':
                    cur.execute(
                    """INSERT INTO doctor_profiles (user_id, specialisation, hospital, experience_yrs)
                     VALUES (%s, %s, %s, %s)""",
                   (new_id, data.get('specialisation',''),  data.get('hospital',''), data.get('experience_yrs', 0))
               )
            elif data['role'] == 'patient' and data.get('doctor_id'):
                    cur.execute(
                    """INSERT INTO patient_doctor (patient_id,doctor_id)
                       VALUES (%s,%s)""",
                    (new_id, data['doctor_id'])
                )
    finally:
        db.close()

    return jsonify({'message': 'Account created. Please log in.'}), 201


@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out'})

# ═══════════════════════════════════════════════════════════
# DOCTORS LIST (for signup dropdown)
# ═══════════════════════════════════════════════════════════
@app.route('/api/doctors', methods=['GET'])
def get_doctors():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("""
                SELECT u.id, u.full_name, dp.specialisation, dp.hospital
                FROM users u JOIN doctor_profiles dp ON dp.user_id = u.id
                WHERE u.role = 'doctor'
            """)
            return jsonify(cur.fetchall())
    finally:
        db.close()

@app.route('/api/me')
@login_required
def me():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT id,full_name,email,role,age,contact_number,created_at FROM users WHERE id=%s",
                        (session['user_id'],))
            user = cur.fetchone()
            if user['role'] == 'doctor':
                cur.execute("SELECT * FROM doctor_profiles WHERE user_id=%s", (user['id'],))
                user['doctor_profile'] = cur.fetchone()
            else:
                cur.execute(
                    """SELECT u.full_name, u.email FROM patient_doctor pd
                       JOIN users u ON u.id = pd.doctor_id
                       WHERE pd.patient_id = %s LIMIT 1""",
                    (user['id'],)
                )
                user['assigned_doctor'] = cur.fetchone()
    finally:
        db.close()
    if user.get('created_at'):
     user['created_at'] = user['created_at'].strftime('%B %Y')
    else:
     user['created_at'] = '—'
    return jsonify(user)

# ═══════════════════════════════════════════════════════════
# VOICE PREDICTION
# ═══════════════════════════════════════════════════════════
@app.route('/api/predict', methods=['POST'])
@login_required
def predict():
    if model_data is None:
        return jsonify({'error': 'ML model not loaded. Train the model first.'}), 503

    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file provided'}), 400

    file = request.files['audio']
    if not file.filename or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type'}), 400

    fname = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    fpath = os.path.join(app.config['UPLOAD_FOLDER'], fname)
    file.save(fpath)

    try:
        features = extract_features(fpath)
        if features is None:
            return jsonify({'error': 'Could not extract features from audio'}), 422

        pipeline = model_data['pipeline']
        le       = model_data['label_encoder']

        X       = features.reshape(1, -1)
        enc_pred = pipeline.predict(X)[0]
        emotion  = le.inverse_transform([enc_pred])[0]

        proba    = pipeline.predict_proba(X)[0] if hasattr(pipeline, 'predict_proba') else None
        class_probs = {}
        if proba is not None:
            class_probs = {le.inverse_transform([i])[0]: round(float(p), 4)
                           for i, p in enumerate(proba)}

        confidence    = class_probs.get(emotion, 1.0)
        wellness      = compute_wellness_score(emotion, confidence)
        mh            = MENTAL_HEALTH_MAP.get(emotion, {})
        risk          = mh.get('risk', 'Low')

        # ── Save to DB ────────────────────────────────────
        duration = float(request.form.get('duration', 0) or 0)
        db = get_db()
        try:
            with db.cursor() as cur:
                cur.execute(
                    """INSERT INTO analysis_sessions
                       (patient_id,duration_secs,predicted_emotion,confidence_pct,
                        wellness_score,risk_level,emotion_probabilities)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (session['user_id'], duration, emotion,
                     round(confidence*100, 2), wellness, risk,
                     json.dumps(class_probs))
                )
        finally:
            db.close()

        return jsonify({
            'emotion':     emotion,
            'confidence':  round(confidence * 100, 2),
            'wellness_score': wellness,
            'risk_level':  risk,
            'advice':      mh.get('advice', ''),
            'all_probabilities': {k: round(v*100,2) for k,v in class_probs.items()}
        })

    finally:
        if os.path.exists(fpath):
            os.remove(fpath)

# ═══════════════════════════════════════════════════════════
# PATIENT ROUTES
# ═══════════════════════════════════════════════════════════
@app.route('/api/patient/history')
@login_required
@role_required('patient')
def patient_history():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                """SELECT id, recorded_at, predicted_emotion, confidence_pct,
                          wellness_score, risk_level, duration_secs, emotion_probabilities
                   FROM analysis_sessions
                   WHERE patient_id = %s
                   ORDER BY recorded_at DESC""",
                (session['user_id'],)
            )
            rows = cur.fetchall()
    finally:
        db.close()

    for r in rows:
        r['recorded_at'] = r['recorded_at'].strftime('%b %d, %Y · %I:%M %p') if r['recorded_at'] else ''
        if isinstance(r['emotion_probabilities'], str):
            r['emotion_probabilities'] = json.loads(r['emotion_probabilities'])
    return jsonify(rows)


# ═══════════════════════════════════════════════════════════
# DOCTOR ROUTES
# ═══════════════════════════════════════════════════════════
@app.route('/api/doctor/patients')
@login_required
@role_required('doctor')
def doctor_patients():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                """SELECT u.id, u.full_name, u.age, u.email, u.contact_number,
                          (SELECT predicted_emotion FROM analysis_sessions
                           WHERE patient_id=u.id ORDER BY recorded_at DESC LIMIT 1) AS last_emotion,
                          (SELECT wellness_score FROM analysis_sessions
                           WHERE patient_id=u.id ORDER BY recorded_at DESC LIMIT 1) AS last_score,
                          (SELECT risk_level FROM analysis_sessions
                           WHERE patient_id=u.id ORDER BY recorded_at DESC LIMIT 1) AS last_risk,
                          (SELECT COUNT(*) FROM analysis_sessions WHERE patient_id=u.id) AS total_sessions
                   FROM users u
                   JOIN patient_doctor pd ON pd.patient_id = u.id
                   WHERE pd.doctor_id = %s""",
                (session['user_id'],)
            )
            patients = cur.fetchall()
    finally:
        db.close()
    return jsonify(patients)


@app.route('/api/doctor/patient/<int:pid>/history')
@login_required
@role_required('doctor')
def doctor_patient_history(pid: int):
    # Verify this patient belongs to this doctor
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                "SELECT id FROM patient_doctor WHERE patient_id=%s AND doctor_id=%s",
                (pid, session['user_id'])
            )
            if not cur.fetchone():
                return jsonify({'error': 'Patient not under your care'}), 403
            cur.execute(
                """SELECT recorded_at, predicted_emotion, confidence_pct,
                          wellness_score, risk_level, duration_secs, emotion_probabilities, doctor_note
                   FROM analysis_sessions WHERE patient_id=%s ORDER BY recorded_at DESC""",
                (pid,)
            )
            rows = cur.fetchall()
    finally:
        db.close()

    for r in rows:
        r['recorded_at'] = r['recorded_at'].strftime('%b %d, %Y · %I:%M %p') if r['recorded_at'] else ''
        if isinstance(r['emotion_probabilities'], str):
            r['emotion_probabilities'] = json.loads(r['emotion_probabilities'])
    return jsonify(rows)


@app.route('/api/doctor/reports')
@login_required
@role_required('doctor')
def doctor_reports():
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                """SELECT u.full_name AS patient_name,
                          s.recorded_at, s.predicted_emotion,
                          s.wellness_score, s.risk_level, s.confidence_pct
                   FROM analysis_sessions s
                   JOIN users u ON u.id = s.patient_id
                   JOIN patient_doctor pd ON pd.patient_id = s.patient_id
                   WHERE pd.doctor_id = %s
                   ORDER BY s.recorded_at DESC""",
                (session['user_id'],)
            )
            rows = cur.fetchall()
    finally:
        db.close()

    for r in rows:
        r['recorded_at'] = r['recorded_at'].strftime('%b %d, %Y · %I:%M %p') if r['recorded_at'] else ''
    return jsonify(rows)


@app.route('/api/doctor/patient/<int:pid>/note', methods=['POST'])
@login_required
@role_required('doctor')
def save_note(pid: int):
    note       = (request.get_json() or {}).get('note', '')
    session_id = (request.get_json() or {}).get('session_id')
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                "UPDATE analysis_sessions SET doctor_note=%s WHERE id=%s AND patient_id=%s",
                (note, session_id, pid)
            )
    finally:
        db.close()
    return jsonify({'message': 'Note saved'})


# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
if __name__ == '__main__':
    load_model()
    app.run(debug=True, host='0.0.0.0', port=5000)
