"""
tests/test_queue.py
Tests for queue token generation and wait-time prediction.
Run: python -m pytest tests/ -v
"""
import pytest, sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from backend.app import create_app
from backend.app.utils.token_generator import generate_queue_token, generate_token_for_date
from backend.app.ai.wait_time_predictor import predict_wait_time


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


# ─── Unit tests: token generator ──────────────────────────────

def test_generate_queue_token_format():
    token = generate_queue_token()
    assert token.startswith('Q-')
    assert len(token) == 6  # Q-LLDD


def test_generate_queue_token_uniqueness():
    tokens = {generate_queue_token() for _ in range(50)}
    # With randomness there should be multiple unique tokens
    assert len(tokens) > 1


def test_generate_token_for_date():
    token = generate_token_for_date(3, '2026-06-01', 7)
    assert token == 'Q03-007'

    token2 = generate_token_for_date(12, '2026-06-01', 100)
    assert token2 == 'Q12-100'


# ─── Unit tests: wait time predictor ──────────────────────────

def test_predict_wait_position_1():
    result = predict_wait_time(1)
    assert result['estimated_minutes'] == 0
    assert result['color'] == 'success'


def test_predict_wait_position_2():
    result = predict_wait_time(2)
    assert result['estimated_minutes'] == 15
    assert result['color'] == 'success'


def test_predict_wait_medium():
    result = predict_wait_time(4)   # 3 * 15 = 45 min
    assert result['estimated_minutes'] == 45
    assert result['color'] in ('warning', 'danger')


def test_predict_wait_long():
    result = predict_wait_time(10)  # 9 * 15 = 135 min
    assert result['estimated_minutes'] == 135
    assert result['color'] == 'danger'
    assert 'h' in result['message']   # hours notation


def test_predict_wait_with_delay():
    result = predict_wait_time(2, avg_duration=15, current_delay_minutes=10)
    assert result['estimated_minutes'] == 25


def test_predict_wait_zero_position():
    result = predict_wait_time(0)
    assert result['estimated_minutes'] == 0


# ─── Integration tests: queue API ─────────────────────────────

@pytest.fixture
def client(tmp_path):
    app = create_app('development')
    app.config.update(TESTING=True, DATABASE_PATH=str(tmp_path / 'test.db'),
                      SECRET_KEY='test-secret')
    # create_app() already initialized the schema against the path that
    # was active *before* we overrode DATABASE_PATH above; re-run it now
    # so the schema actually exists on the tmp_path DB tests use.
    from backend.app.database.db import init_db
    init_db(app)
    with app.test_client() as c:
        yield c


def test_queue_status_requires_auth(client):
    res = client.get('/api/queue/status/1')
    assert res.status_code == 401


def test_queue_status_not_found(client):
    # Login as patient (register then approve then login)
    client.post('/api/auth/register', json={
        'name': 'Q', 'email': 'q@gmail.com', 'password': 'x', 'role': 'patient'
    })
    _approve_user(client, 'q@gmail.com')
    client.post('/api/auth/login', json={'email': 'q@gmail.com', 'password': 'x'})
    res = client.get('/api/queue/status/99999')
    assert res.status_code == 404


def test_queue_after_booking(client):
    """Queue token is retrievable only after doctor accepts the appointment."""
    client.post('/api/auth/register', json={
        'name': 'QP', 'email': 'qp@gmail.com', 'password': 'x', 'role': 'patient'
    })
    _approve_user(client, 'qp@gmail.com')
    client.post('/api/auth/login', json={'email': 'qp@gmail.com', 'password': 'x'})

    book = client.post('/api/appointments/book', json={
        'doctor_id': 1, 'date': '2026-09-01', 'symptoms': 'Test symptoms', 'time_slot': '10:00'
    })
    if book.status_code != 201:
        pytest.skip("Seeded doctor not available – skip integration test")

    appt_id = book.get_json()['appointment_id']

    # Queue status 404 before acceptance (no token yet)
    assert client.get(f'/api/queue/status/{appt_id}').status_code == 404

    # Doctor logs in and accepts
    client.post('/api/auth/logout', json={})
    client.post('/api/auth/login', json={'email': 'ramesh@healthcare.np', 'password': 'ramesh123'})
    accept = client.put(f'/api/doctor/appointments/{appt_id}/accept')
    assert accept.status_code == 200

    # Now queue status is available
    client.post('/api/auth/logout', json={})
    client.post('/api/auth/login', json={'email': 'qp@gmail.com', 'password': 'x'})
    res = client.get(f'/api/queue/status/{appt_id}')
    assert res.status_code == 200
    data = res.get_json()
    assert 'token_number' in data
    assert 'estimated_minutes' in data
