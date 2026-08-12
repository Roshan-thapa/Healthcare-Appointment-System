"""
tests/test_password_reset.py
Unit tests for Strong Password validation and Forgot Password reset flow.
"""
import pytest
import sys
import os
from unittest.mock import patch
from datetime import datetime, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.app import create_app
from backend.app.utils.security import validate_strong_password


def test_validate_strong_password():
    """Test strong password validator rules."""
    # Reject short password
    ok, err = validate_strong_password('Short1!')
    assert not ok
    assert '8 characters' in err

    # Reject no uppercase
    ok, err = validate_strong_password('weakpass1!')
    assert not ok
    assert 'uppercase' in err

    # Reject no lowercase
    ok, err = validate_strong_password('WEAKPASS1!')
    assert not ok
    assert 'lowercase' in err

    # Reject no digit
    ok, err = validate_strong_password('WeakPassword!')
    assert not ok
    assert 'digit' in err

    # Reject no special char
    ok, err = validate_strong_password('WeakPassword123')
    assert not ok
    assert 'special character' in err

    # Accept valid strong password
    ok, err = validate_strong_password('StrongPass123!')
    assert ok
    assert err == ""


@pytest.fixture
def client(tmp_path):
    """Create test client with temp database."""
    app = create_app('development')
    app.config['TESTING']       = True
    app.config['DATABASE_PATH'] = str(tmp_path / 'test_reset.db')
    app.config['SECRET_KEY']    = 'test-secret'
    from backend.app.database.db import init_db
    init_db(app)
    with app.test_client() as c:
        yield c


def _seed_otp(client, email, otp='654321'):
    app = client.application
    with app.app_context():
        from backend.app.database.db import get_db
        db = get_db()
        expires = (datetime.utcnow() + timedelta(minutes=10)).strftime('%Y-%m-%d %H:%M:%S')
        db.execute("DELETE FROM email_otps WHERE email=?", (email,))
        db.execute(
            "INSERT INTO email_otps (email, otp, expires_at, used) VALUES (?,?,?,0)",
            (email, otp, expires)
        )
        db.commit()


@patch('backend.app.services.email_service.send_reset_otp_email', return_value=True)
def test_forgot_password_flow(mock_send, client):
    """Test full forgot password send-otp and reset flow."""
    # 1. Send OTP for non-existent email
    res = client.post('/api/auth/forgot-password/send-otp', json={'email': 'nonexistent@gmail.com'})
    assert res.status_code == 404

    # 2. Register a user first (with strong password)
    email = 'user_reset@gmail.com'
    _seed_otp(client, email, '111222')
    res = client.post('/api/auth/register', json={
        'name': 'Test Reset User',
        'email': email,
        'password': 'OldPassword123!',
        'role': 'patient',
        'otp': '111222'
    })
    assert res.status_code == 201

    # 3. Request password reset OTP
    res = client.post('/api/auth/forgot-password/send-otp', json={'email': email})
    assert res.status_code == 200
    assert 'sent to your email' in res.json['message']

    # 4. Try reset with weak password -> fail
    _seed_otp(client, email, '654321')
    res = client.post('/api/auth/forgot-password/reset', json={
        'email': email,
        'otp': '654321',
        'new_password': 'weak'
    })
    assert res.status_code == 400
    assert 'at least 8 characters' in res.json['error']

    # 5. Reset with strong password -> success
    _seed_otp(client, email, '654321')
    res = client.post('/api/auth/forgot-password/reset', json={
        'email': email,
        'otp': '654321',
        'new_password': 'NewStrongPassword123!'
    })
    assert res.status_code == 200
    assert 'Password reset successfully' in res.json['message']

    # 6. Verify login with new password
    res = client.post('/api/auth/login', json={
        'email': email,
        'password': 'NewStrongPassword123!'
    })
    assert res.status_code == 200
    assert res.json['role'] == 'patient'
