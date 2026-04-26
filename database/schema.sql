-- ============================================================
--  SERENITY VOICE – MySQL Database Schema
--  Run this file in MySQL Workbench or via:
--    mysql -u root -p serenity_voice < schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS serenity_voice CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE serenity_voice;

-- ─────────────────────────────────────────
-- USERS  (patients + doctors share table)
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    full_name       VARCHAR(120)        NOT NULL,
    email           VARCHAR(180)        NOT NULL UNIQUE,
    password_hash   VARCHAR(256)        NOT NULL,
    role            ENUM('patient','doctor') NOT NULL DEFAULT 'patient',
    age             INT,
    contact_number  VARCHAR(20),
    created_at      DATETIME            DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME            DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- ─────────────────────────────────────────
-- DOCTOR PROFILES
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS doctor_profiles (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL UNIQUE,
    specialisation  VARCHAR(120),
    hospital        VARCHAR(200),
    experience_yrs  INT DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- ─────────────────────────────────────────
-- PATIENT → DOCTOR ASSIGNMENTS
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patient_doctor (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    patient_id      INT NOT NULL,
    doctor_id       INT NOT NULL,
    assigned_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_pd (patient_id, doctor_id),
    FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id)  REFERENCES users(id) ON DELETE CASCADE
);

-- ─────────────────────────────────────────
-- VOICE ANALYSIS SESSIONS
-- ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS analysis_sessions (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    patient_id      INT NOT NULL,
    recorded_at     DATETIME            DEFAULT CURRENT_TIMESTAMP,
    duration_secs   FLOAT,
    audio_filename  VARCHAR(256),          -- stored temp name (can be NULL after cleanup)

    -- ML Results
    predicted_emotion   VARCHAR(40),
    confidence_pct      FLOAT,
    wellness_score      FLOAT,             -- 0-100 derived score
    risk_level          ENUM('Low','Moderate','High') DEFAULT 'Low',

    -- Raw probabilities (JSON)
    emotion_probabilities JSON,

    -- Doctor note
    doctor_note         TEXT,

    FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE
);

-- ─────────────────────────────────────────
-- SEED DATA  (Demo accounts)
-- ─────────────────────────────────────────

-- Passwords are stored as Werkzeug pbkdf2 hashes.
-- For the seed we use plaintext marker; Flask will re-hash on first real login.
-- Demo:  patient  abc@gmail.com / 123
--        patient  xyz@gmail.com / 456  (NEW)
--        doctor   doc@gmail.com / 123
--        doctor   pqr@gmail.com / 567  (NEW)

INSERT INTO users (full_name, email, password_hash, role, age, contact_number) VALUES
('Demo Patient',   'abc@gmail.com', 'pbkdf2:sha256:600000$abc$demo_hash_patient1',  'patient', 28, '+91 98765 43210'),
('Arjun Nair',     'arjun@gmail.com','pbkdf2:sha256:600000$arjun$demo_hash_p2',     'patient', 35, '+91 91234 56789'),
('Kavya Reddy',    'kavya@gmail.com','pbkdf2:sha256:600000$kavya$demo_hash_p3',     'patient', 24, '+91 93456 78901'),
('Suresh Pillai',  'suresh@gmail.com','pbkdf2:sha256:600000$suresh$demo_hash_p4',   'patient', 52, '+91 94567 89012'),
('Meera Iyer',     'meera@gmail.com','pbkdf2:sha256:600000$meera$demo_hash_p5',     'patient', 31, '+91 95678 90123'),
('Dr. Rajan Mehta','doc@gmail.com', 'pbkdf2:sha256:600000$doc$demo_hash_doctor1',   'doctor',  45, '+91 99001 12233'),
('Dr. Priya Singh','pqr@gmail.com', 'pbkdf2:sha256:600000$pqr$demo_hash_doctor2',   'doctor',  38, '+91 99002 34455');

INSERT INTO doctor_profiles (user_id, specialisation, hospital, experience_yrs) VALUES
(6, 'Clinical Psychology',  'Mind & Wellness Clinic, Mumbai',  12),
(7, 'Psychiatry',           'Apollo Mental Health, Delhi',      8);

-- Assign patients 1-3 to doctor 1 (doc@gmail.com),  patients 4-5 to doctor 2 (pqr@gmail.com)
INSERT INTO patient_doctor (patient_id, doctor_id) VALUES
(1,6),(2,6),(3,6),
(4,7),(5,7);

-- Sample sessions
INSERT INTO analysis_sessions
    (patient_id, recorded_at, duration_secs, predicted_emotion, confidence_pct, wellness_score, risk_level, emotion_probabilities)
VALUES
(1,'2026-04-03 10:14:00', 102, 'calm',    79.2, 79, 'Low',      '{"calm":0.79,"happy":0.10,"neutral":0.06,"sad":0.03,"surprised":0.02}'),
(1,'2026-04-02 09:05:00', 120, 'happy',   84.1, 84, 'Low',      '{"happy":0.84,"calm":0.08,"neutral":0.05,"sad":0.02,"surprised":0.01}'),
(1,'2026-03-31 08:55:00', 90,  'sad',     61.3, 51, 'Moderate', '{"sad":0.61,"neutral":0.20,"calm":0.10,"fearful":0.06,"angry":0.03}'),
(2,'2026-04-03 11:00:00', 95,  'fearful', 72.5, 42, 'High',     '{"fearful":0.73,"sad":0.15,"angry":0.07,"neutral":0.04,"disgust":0.01}'),
(3,'2026-04-03 09:30:00', 110, 'happy',   88.0, 88, 'Low',      '{"happy":0.88,"calm":0.07,"neutral":0.03,"surprised":0.02}'),
(4,'2026-04-02 14:20:00', 85,  'sad',     65.0, 55, 'Moderate', '{"sad":0.65,"neutral":0.18,"calm":0.10,"happy":0.07}'),
(5,'2026-04-02 16:00:00', 75,  'angry',   78.3, 33, 'High',     '{"angry":0.78,"fearful":0.12,"sad":0.06,"disgust":0.04}');
