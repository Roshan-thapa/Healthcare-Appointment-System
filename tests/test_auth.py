"""
tests/test_auth.py
Unit tests for registration and login endpoints.

NOTE: The registration flow now requires OTP verification.
      In tests we inject a pre-stored OTP directly into the DB
      to skip the email-sending step (which is mocked out).
Run: python -m pytest tests/ -v
"""
import pytest
import sys, os
from unittest.mock import patch
from datetime import datetime, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.app import create_app


@pytest.fixture
def client(tmp_path):
    """Create a test Flask client with a temporary in-memory database."""
    app = create_app('development')
    app.config['TESTING']       = True
    app.config['DATABASE_PATH'] = str(tmp_path / 'test.db')
    app.config['SECRET_KEY']    = 'test-secret'
    from backend.app.database.db import init_db
    init_db(app)
    with app.test_client() as c:
        yield c


def _seed_otp(client, email, otp='123456'):
    """Helper: inject a valid OTP into the DB for the given email."""
    from backend.app.database.db import get_db
    app = client.application
    with app.app_context():
        db = get_db()
        expires = (datetime.utcnow() + timedelta(minutes=10)).strftime('%Y-%m-%d %H:%M:%S')
        db.execute("DELETE FROM email_otps WHERE email=?", (email,))
        db.execute(
            "INSERT INTO email_otps (email, otp, expires_at, used) VALUES (?,?,?,0)",
            (email, otp, expires)
        )
        db.commit()


# ─── Send-OTP endpoint ────────────────────────────────────────

@patch('backend.app.services.email_service.send_otp_email', return_value=True)
def test_send_otp_success(mock_mail, client):
    res = client.post('/api/auth/send-otp', json={
        'email': 'newuser@gmail.com', 'name': 'New User'
    })
    assert res.status_code == 200
    assert 'sent' in res.get_json().get('message', '').lower()


@patch('backend.app.services.email_service.send_otp_email', return_value=True)
def test_send_otp_gmail_required(mock_mail, client):
    res = client.post('/api/auth/send-otp', json={
        'email': 'user@yahoo.com', 'name': 'Test'
    })
    assert res.status_code == 400
    assert 'gmail' in res.get_json().get('error', '').lower()


@patch('backend.app.services.email_service.send_otp_email', return_value=True)
def test_send_otp_duplicate_email(mock_mail, client):
    """Cannot send OTP to an already-registered email."""
    res = client.post('/api/auth/send-otp', json={
        'email': 'hari@gmail.com', 'name': 'Hari'   # seeded user
    })
    assert res.status_code == 409


# ─── Registration ─────────────────────────────────────────────

def test_register_patient_success(client):
    """Patient registers with OTP → immediately approved, can log in."""
    email = 'patient@gmail.com'
    _seed_otp(client, email)
    res = client.post('/api/auth/register', json={
        'name': 'Test Patient', 'email': email,
        'password': 'Pass1234!', 'role': 'patient', 'otp': '123456'
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data.get('status') == 'approved'
    assert data.get('role')   == 'patient'
    assert 'successful' in data.get('message', '').lower()


def test_register_patient_can_login_immediately(client):
    """Patient should be able to log in right after registration (no admin step)."""
    email = 'directlogin@gmail.com'
    _seed_otp(client, email)
    client.post('/api/auth/register', json={
        'name': 'Direct Login', 'email': email,
        'password': 'Pass1234!', 'role': 'patient', 'otp': '123456'
    })
    res = client.post('/api/auth/login', json={'email': email, 'password': 'Pass1234!'})
    assert res.status_code == 200
    assert res.get_json()['role'] == 'patient'


def test_register_doctor_pending(client):
    """Doctor registers with OTP → still pending admin approval."""
    email = 'doctor@gmail.com'
    _seed_otp(client, email)
    res = client.post('/api/auth/register', json={
        'name': 'Dr. Test', 'email': email,
        'password': 'Pass1234!', 'role': 'doctor', 'otp': '123456',
        'specialization': 'MBBS'
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data.get('status') == 'pending'
    assert data.get('role')   == 'doctor'


def test_register_doctor_blocked_until_approved(client):
    """Doctor cannot log in until admin approves."""
    email = 'pendingdoc@gmail.com'
    _seed_otp(client, email)
    client.post('/api/auth/register', json={
        'name': 'Pending Doc', 'email': email,
        'password': 'Pass1234!', 'role': 'doctor', 'otp': '123456',
        'specialization': 'General'
    })
    res = client.post('/api/auth/login', json={'email': email, 'password': 'Pass1234!'})
    assert res.status_code == 403
    assert 'pending' in res.get_json().get('error', '').lower()


def test_register_wrong_otp(client):
    """Registration with wrong OTP must fail."""
    email = 'wrongotp@gmail.com'
    _seed_otp(client, email, otp='999999')
    res = client.post('/api/auth/register', json={
        'name': 'Wrong OTP', 'email': email,
        'password': 'Pass1234!', 'role': 'patient', 'otp': '000000'
    })
    assert res.status_code == 400
    assert 'incorrect' in res.get_json().get('error', '').lower()


def test_register_missing_otp(client):
    """Registration without OTP field must fail."""
    res = client.post('/api/auth/register', json={
        'name': 'No OTP', 'email': 'nootp@gmail.com',
        'password': 'Pass1234!', 'role': 'patient'
    })
    assert res.status_code == 400


def test_register_gmail_required(client):
    res = client.post('/api/auth/register', json={
        'name': 'Test', 'email': 'user@yahoo.com',
        'password': 'Pass1234!', 'role': 'patient', 'otp': '123456'
    })
    assert res.status_code == 400
    assert 'gmail' in res.get_json().get('error', '').lower()


def test_register_duplicate_email(client):
    """Cannot register same email twice."""
    email = 'dup@gmail.com'
    _seed_otp(client, email)
    client.post('/api/auth/register', json={
        'name': 'A', 'email': email, 'password': 'Pass1234!', 'role': 'patient', 'otp': '123456'
    })
    _seed_otp(client, email)
    res = client.post('/api/auth/register', json={
        'name': 'A', 'email': email, 'password': 'Pass1234!', 'role': 'patient', 'otp': '123456'
    })
    assert res.status_code == 409


def test_register_missing_fields(client):
    res = client.post('/api/auth/register', json={'name': 'Only Name'})
    assert res.status_code == 400


# ─── Login ────────────────────────────────────────────────────

def test_login_success(client):
    """Use a seeded (pre-approved) account."""
    res = client.post('/api/auth/login', json={
        'email': 'hari@gmail.com', 'password': 'hari123'
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data['role'] == 'patient'
    assert data['name'] == 'Hari Bahadur'


def test_login_wrong_password(client):
    email = 'u@gmail.com'
    _seed_otp(client, email)
    client.post('/api/auth/register', json={
        'name': 'U', 'email': email, 'password': 'correct',
        'role': 'patient', 'otp': '123456'
    })
    res = client.post('/api/auth/login', json={'email': email, 'password': 'wrong'})
    assert res.status_code == 401


def test_login_nonexistent_email(client):
    res = client.post('/api/auth/login', json={
        'email': 'nobody@gmail.com', 'password': 'any'
    })
    assert res.status_code == 401


def test_logout(client):
    client.post('/api/auth/login', json={'email': 'hari@gmail.com', 'password': 'hari123'})
    res = client.post('/api/auth/logout')
    assert res.status_code == 200


def test_me_unauthenticated(client):
    res = client.get('/api/auth/me')
    assert res.status_code == 401


def test_me_authenticated(client):
    client.post('/api/auth/login', json={'email': 'hari@gmail.com', 'password': 'hari123'})
    res = client.get('/api/auth/me')
    assert res.status_code == 200
    assert res.get_json()['email'] == 'hari@gmail.com'
