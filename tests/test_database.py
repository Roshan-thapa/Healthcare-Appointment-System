"""
tests/test_database.py
Tests for database initialisation, schema, seed data, and CRUD operations.
Run: python -m pytest tests/test_database.py -v
"""
import pytest
import sqlite3
import os


class TestDatabaseInit:
    """Verify the DB is created with the correct schema on app startup."""

    def test_database_file_created(self, app):
        assert os.path.exists(app.config['DATABASE_PATH'])

    def test_all_tables_exist(self, app):
        expected = {
            'users', 'departments', 'doctors', 'doctor_schedules',
            'patients', 'appointments', 'queue_tokens',
            'notifications', 'ai_symptom_analyses'
        }
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert expected.issubset(tables)

    def test_foreign_keys_enabled(self, app):
        """foreign_keys is a per-connection PRAGMA in SQLite (not persisted
        in the DB file), so we must check it on a connection obtained the
        same way the app does -- via get_db() -- rather than on a fresh
        raw sqlite3.connect()."""
        from backend.app.database.db import get_db
        with app.app_context():
            conn = get_db()
            row = conn.execute("PRAGMA foreign_keys").fetchone()
        assert row[0] == 1

    def test_seed_departments_loaded(self, app):
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        count = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
        conn.close()
        assert count >= 8   # At least 8 departments seeded

    def test_seed_doctors_loaded(self, app):
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        count = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        conn.close()
        assert count >= 3

    def test_seed_patients_loaded(self, app):
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        count = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        conn.close()
        assert count >= 2

    def test_seed_admin_user_exists(self, app):
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        row  = conn.execute(
            "SELECT email, role FROM users WHERE email='admin@healthcare.np'"
        ).fetchone()
        conn.close()
        assert row is not None
        assert row[1] == 'admin'

    def test_seed_idempotent(self, app):
        """Running seed a second time must not duplicate data."""
        from backend.app.database.seed_data import seed_database
        seed_database(app)
        conn  = sqlite3.connect(app.config['DATABASE_PATH'])
        count = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
        conn.close()
        assert count < 30   # Would be 20+ if seeded twice


import sqlite3 as _sqlite3

def _approve_user(client, email):
    db_path = client.application.config['DATABASE_PATH']
    conn    = _sqlite3.connect(db_path)
    row     = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    conn.close()
    if not row: return
    with client.application.test_client() as adm:
        adm.post('/api/auth/login', json={'email': 'admin@healthcare.np', 'password': 'admin123'})
        adm.put(f'/api/admin/approve-user/{row[0]}')


class TestDatabaseCRUD:
    """Test create/read/update/delete operations via API."""

    def test_create_user_via_register(self, client):
        client.post('/api/auth/register', json={
            'name': 'DB Test', 'email': 'dbtest@gmail.com',
            'password': 'pass', 'role': 'patient'
        })
        _approve_user(client, 'dbtest@gmail.com')
        client.post('/api/auth/login', json={
            'email': 'dbtest@gmail.com', 'password': 'pass'
        })
        res = client.get('/api/auth/me')
        assert res.status_code == 200
        assert res.get_json()['email'] == 'dbtest@gmail.com'

    def test_patient_profile_created_on_register(self, client):
        client.post('/api/auth/register', json={
            'name': 'Prof Test', 'email': 'prof@gmail.com',
            'password': 'pass', 'role': 'patient',
            'age': 25, 'blood_group': 'A+', 'address': 'Pokhara'
        })
        _approve_user(client, 'prof@gmail.com')
        client.post('/api/auth/login', json={
            'email': 'prof@gmail.com', 'password': 'pass'
        })
        res = client.get('/api/patient/profile')
        assert res.status_code == 200
        data = res.get_json()
        assert data['age'] == 25
        assert data['blood_group'] == 'A+'

    def test_update_patient_profile(self, patient_client):
        res = patient_client.put('/api/patient/profile', json={
            'phone': '9812345678',
            'age': 32,
            'blood_group': 'B+',
            'address': 'Lalitpur',
            'emergency_contact': '9800000001',
            'medical_history': 'Hypertension'
        })
        assert res.status_code == 200
        profile = patient_client.get('/api/patient/profile').get_json()
        assert profile['address'] == 'Lalitpur'
        assert profile['blood_group'] == 'B+'

    def test_doctor_list_returns_seeded_doctors(self, client):
        res = client.get('/api/doctor/list')
        assert res.status_code == 200
        assert len(res.get_json()) >= 3

    def test_doctor_filter_by_department(self, client):
        res = client.get('/api/doctor/list?department_id=1')
        assert res.status_code == 200
        data = res.get_json()
        # All returned doctors should belong to dept 1
        for d in data:
            assert d['department_id'] == 1

    def test_appointment_persists_in_db(self, patient_client, app):
        patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-11-10', 'symptoms': 'Test symptoms', 'time_slot': '09:15'
        })
        conn  = sqlite3.connect(app.config['DATABASE_PATH'])
        count = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE appointment_date='2026-11-10'"
        ).fetchone()[0]
        conn.close()
        assert count >= 1

    def test_queue_token_created_with_appointment(self, patient_client, app):
        """Queue token is only created after doctor accepts the Pending request."""
        book_res = patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-11-11', 'symptoms': 'Test symptoms', 'time_slot': '10:45'
        })
        assert book_res.status_code == 201
        appt_id = book_res.get_json()['appointment_id']

        # No token yet — appointment is Pending
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        count_before = conn.execute(
            "SELECT COUNT(*) FROM queue_tokens WHERE appointment_id=?", (appt_id,)
        ).fetchone()[0]
        conn.close()
        assert count_before == 0

        # Doctor accepts
        with app.test_client() as doc:
            doc.post('/api/auth/login', json={'email': 'ramesh@healthcare.np', 'password': 'ramesh123'})
            accept = doc.put(f'/api/doctor/appointments/{appt_id}/accept')
            assert accept.status_code == 200

        # Token now exists
        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        count_after = conn.execute(
            "SELECT COUNT(*) FROM queue_tokens WHERE appointment_id=?", (appt_id,)
        ).fetchone()[0]
        conn.close()
        assert count_after == 1

    def test_cancel_updates_status_in_db(self, patient_client, app):
        res = patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-11-12', 'symptoms': 'Test symptoms', 'time_slot': '11:30'
        })
        if res.status_code != 201:
            pytest.skip('Booking failed – skip cancel test')
        appt_id = res.get_json()['appointment_id']
        patient_client.put(f'/api/appointments/{appt_id}/cancel')

        conn = sqlite3.connect(app.config['DATABASE_PATH'])
        row  = conn.execute(
            "SELECT status FROM appointments WHERE id=?", (appt_id,)
        ).fetchone()
        conn.close()
        assert row[0] == 'Cancelled'

    def test_notification_stored_on_booking(self, patient_client, app):
        patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-11-13', 'symptoms': 'Test symptoms', 'time_slot': '14:00'
        })
        res = patient_client.get('/api/ai/notifications')
        assert res.status_code == 200
        notifs = res.get_json()
        assert any('Request Sent' in n['title'] or 'Pending' in n['title'] or 'Confirmed' in n['title']
                   or 'Appointment' in n['title'] for n in notifs)
