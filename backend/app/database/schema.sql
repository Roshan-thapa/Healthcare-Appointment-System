-- AI-Powered Smart Healthcare Appointment System
-- Database Schema

-- ─── Users ────────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    password    TEXT    NOT NULL,
    role        TEXT    NOT NULL CHECK(role IN ('patient','doctor','admin')),
    phone       TEXT,
    is_approved INTEGER NOT NULL DEFAULT 0,  -- 0=pending, 1=approved, 2=rejected
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Departments ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS departments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT,
    icon        TEXT    DEFAULT 'fa-hospital'
);

-- ─── Doctors ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS doctors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            TEXT    DEFAULT '',
    specialization  TEXT    NOT NULL,
    department_id   INTEGER REFERENCES departments(id),
    hospital_name   TEXT    DEFAULT '',
    fee             REAL    DEFAULT 500.0,
    experience_yrs  INTEGER DEFAULT 0,
    bio                  TEXT,
    certification_pdf    TEXT,   -- stored filename under backend/uploads/certifications/
    is_available         INTEGER DEFAULT 1,
    max_daily_slots      INTEGER DEFAULT 20
);

-- ─── Doctor Schedules ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS doctor_schedules (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    day_of_week TEXT    NOT NULL,  -- Monday, Tuesday, …
    start_time  TEXT    NOT NULL,  -- HH:MM
    end_time    TEXT    NOT NULL,
    slot_duration INTEGER DEFAULT 15  -- minutes
);

-- ─── Patients ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            TEXT    DEFAULT '',
    age             INTEGER,
    blood_group     TEXT,
    address         TEXT,
    emergency_contact TEXT,
    medical_history TEXT
);

-- ─── Appointments ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS appointments (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id          INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id           INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    appointment_date    TEXT    NOT NULL,
    time_slot           TEXT    NOT NULL,
    status              TEXT    DEFAULT 'Pending'
                                CHECK(status IN ('Pending','Booked','Confirmed','Completed','Cancelled','No-Show')),
    notes               TEXT,
    symptoms            TEXT,
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Queue Tokens ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS queue_tokens (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id  INTEGER NOT NULL REFERENCES appointments(id) ON DELETE CASCADE,
    token_number    TEXT    NOT NULL,
    queue_position  INTEGER,
    estimated_wait  INTEGER DEFAULT 0,  -- minutes
    status          TEXT    DEFAULT 'Waiting'
                            CHECK(status IN ('Waiting','Called','Completed','Skipped'))
);

-- ─── Notifications ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS notifications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       TEXT    NOT NULL,
    message     TEXT    NOT NULL,
    type        TEXT    DEFAULT 'info'
                        CHECK(type IN ('info','reminder','alert','success')),
    is_read     INTEGER DEFAULT 0,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── AI Symptom Analyses ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ai_symptom_analyses (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id          INTEGER REFERENCES patients(id) ON DELETE CASCADE,
    symptoms            TEXT    NOT NULL,
    department_suggestion TEXT,
    urgency_level       TEXT,
    advice              TEXT,
    full_response       TEXT,
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Appointment Reviews ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS appointment_reviews (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id  INTEGER NOT NULL UNIQUE REFERENCES appointments(id) ON DELETE CASCADE,
    doctor_id       INTEGER NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
    patient_id      INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    diagnosis       TEXT,
    prescription    TEXT,
    follow_up_date  TEXT,
    follow_up_notes TEXT,
    general_notes   TEXT,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Email OTP Verification ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS email_otps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT    NOT NULL,
    otp         TEXT    NOT NULL,
    expires_at  DATETIME NOT NULL,
    used        INTEGER DEFAULT 0,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Convenience Views (for SQLite Viewer / debugging) ───────────────────────
-- These are read-only joined views. All actual data still lives in the
-- normalised tables above. Use these in SQLite Viewer to see names directly.

CREATE VIEW IF NOT EXISTS patients_view AS
    SELECT
        p.id              AS patient_id,
        u.name            AS name,
        u.email           AS email,
        u.phone           AS phone,
        p.age             AS age,
        p.blood_group     AS blood_group,
        p.address         AS address,
        p.emergency_contact,
        p.medical_history,
        u.is_approved,
        u.created_at
    FROM patients p
    JOIN users u ON u.id = p.user_id;

CREATE VIEW IF NOT EXISTS doctors_view AS
    SELECT
        d.id              AS doctor_id,
        u.name            AS name,
        u.email           AS email,
        u.phone           AS phone,
        d.specialization,
        dep.name          AS department,
        d.hospital_name,
        d.fee,
        d.experience_yrs,
        d.bio,
        CASE WHEN d.certification_pdf IS NOT NULL AND d.certification_pdf != ''
             THEN 'Yes' ELSE 'No'
        END               AS has_certification,
        d.is_available,
        d.max_daily_slots,
        u.is_approved,
        u.created_at
    FROM doctors d
    JOIN users u ON u.id = d.user_id
    LEFT JOIN departments dep ON dep.id = d.department_id;

CREATE VIEW IF NOT EXISTS appointments_view AS
    SELECT
        a.id              AS appointment_id,
        a.appointment_date,
        a.time_slot,
        a.status,
        a.symptoms,
        pu.name           AS patient_name,
        du.name           AS doctor_name,
        dep.name          AS department,
        d.specialization,
        qt.token_number,
        qt.queue_position,
        a.created_at
    FROM appointments a
    JOIN patients p  ON p.id  = a.patient_id
    JOIN users pu    ON pu.id = p.user_id
    JOIN doctors d   ON d.id  = a.doctor_id
    JOIN users du    ON du.id = d.user_id
    LEFT JOIN departments dep ON dep.id = d.department_id
    LEFT JOIN queue_tokens qt ON qt.appointment_id = a.id;
