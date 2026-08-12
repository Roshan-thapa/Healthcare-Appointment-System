"""
tests/conftest.py
Shared pytest fixtures for the entire test suite.
"""
import pytest
import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.app import create_app


@pytest.fixture(scope='function')
def app(tmp_path):
    """Create a fresh Flask app with a temporary SQLite DB per test."""
    application = create_app('development')
    application.config.update(
        TESTING=True,
        DATABASE_PATH=str(tmp_path / 'test_healthcare.db'),
        SECRET_KEY='pytest-secret-key',
        WTF_CSRF_ENABLED=False,
    )
    # create_app() already ran init_db() against the *old* DATABASE_PATH
    # before we overrode it above, so the schema/seed data never reached
    # this test's tmp_path database. Re-run it now against the real path.
    from backend.app.database.db import init_db
    init_db(application)
    yield application


@pytest.fixture(scope='function')
def client(app):
    """Flask test client."""
    with app.test_client() as c:
        yield c


@pytest.fixture(scope='function')
def patient_client(client):
    """A test client pre-logged-in as an approved patient.
    Registers, then uses the seeded admin to approve, then logs in."""
    client.post('/api/auth/register', json={
        'name': 'Test Patient',
        'email': 'testpatient@gmail.com',
        'password': 'testpass123',
        'role': 'patient',
        'age': 30,
        'blood_group': 'O+',
        'address': 'Kathmandu'
    })
    # Approve via seeded admin
    with client.application.test_client() as admin:
        admin.post('/api/auth/login', json={
            'email': 'admin@healthcare.np', 'password': 'admin123'
        })
        import sqlite3
        db_path = client.application.config['DATABASE_PATH']
        conn = sqlite3.connect(db_path)
        row = conn.execute(
            "SELECT id FROM users WHERE email='testpatient@gmail.com'"
        ).fetchone()
        conn.close()
        if row:
            admin.put(f'/api/admin/approve-user/{row[0]}')

    client.post('/api/auth/login', json={
        'email': 'testpatient@gmail.com',
        'password': 'testpass123'
    })
    return client


@pytest.fixture(scope='function')
def doctor_client(client):
    """A test client pre-logged-in as an approved doctor."""
    client.post('/api/auth/register', json={
        'name': 'Test Doctor',
        'email': 'testdoctor@gmail.com',
        'password': 'testpass123',
        'role': 'doctor',
        'specialization': 'MBBS, MD',
        'department_id': 1
    })
    # Approve via seeded admin
    with client.application.test_client() as admin:
        admin.post('/api/auth/login', json={
            'email': 'admin@healthcare.np', 'password': 'admin123'
        })
        import sqlite3
        db_path = client.application.config['DATABASE_PATH']
        conn = sqlite3.connect(db_path)
        row = conn.execute(
            "SELECT id FROM users WHERE email='testdoctor@gmail.com'"
        ).fetchone()
        conn.close()
        if row:
            admin.put(f'/api/admin/approve-user/{row[0]}')

    client.post('/api/auth/login', json={
        'email': 'testdoctor@gmail.com',
        'password': 'testpass123'
    })
    return client


@pytest.fixture(scope='function')
def admin_client(client):
    """A test client pre-logged-in as an admin (uses seeded admin account)."""
    client.post('/api/auth/login', json={
        'email': 'admin@healthcare.np',
        'password': 'admin123'
    })
    return client


@pytest.fixture(scope='function')
def booked_appointment(patient_client):
    """Book an appointment and return the response JSON."""
    res = patient_client.post('/api/appointments/book', json={
        'doctor_id': 1,
        'date': '2026-12-15',
        'time_slot': '10:00',
        'symptoms': 'Test symptoms for pytest'
    })
    if res.status_code == 201:
        return res.get_json()
    return None
