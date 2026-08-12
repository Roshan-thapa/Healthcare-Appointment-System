"""
tests/test_booking.py
Integration tests for appointment booking flow.
Run: python -m pytest tests/ -v
"""
import pytest, sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from backend.app import create_app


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


def _approve_user(client, email):
    """Approve a pending user using the seeded admin account."""
    import sqlite3
    db_path = client.application.config['DATABASE_PATH']
    conn    = sqlite3.connect(db_path)
    row     = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    conn.close()
    if not row:
        return
    with client.application.test_client() as adm:
        adm.post('/api/auth/login', json={'email': 'admin@healthcare.np', 'password': 'admin123'})
        adm.put(f'/api/admin/approve-user/{row[0]}')


def _register_and_login(client, name, email, pwd, role='patient',
                         dept_id=1, spec='MBBS'):
    client.post('/api/auth/register', json={
        'name': name, 'email': email, 'password': pwd, 'role': role,
        'department_id': dept_id, 'specialization': spec
    })
    _approve_user(client, email)
    client.post('/api/auth/login', json={'email': email, 'password': pwd})


# ─── Available slots ──────────────────────────────────────────

def test_available_slots_requires_login(client):
    res = client.get('/api/appointments/available-slots?doctor_id=1&date=2026-06-01')
    assert res.status_code == 401


def test_available_slots_missing_params(client):
    _register_and_login(client, 'P', 'p@gmail.com', 'x')
    res = client.get('/api/appointments/available-slots')
    assert res.status_code == 400


def test_available_slots_returns_list(client):
    # Register a doctor so schedules exist from seed
    _register_and_login(client, 'P2', 'p2@gmail.com', 'x')
    res = client.get('/api/appointments/available-slots?doctor_id=1&date=2026-06-02')
    # Should return 200 with a slots key (list may be empty if no schedule)
    assert res.status_code == 200
    data = res.get_json()
    assert 'slots' in data


# ─── Booking ─────────────────────────────────────────────────

def test_book_requires_patient_role(client):
    _register_and_login(client, 'D', 'd@gmail.com', 'x', role='doctor')
    res = client.post('/api/appointments/book', json={
        'doctor_id': 1, 'date': '2026-06-01', 'time_slot': '10:00'
    })
    assert res.status_code == 403


def test_book_missing_fields(client):
    _register_and_login(client, 'Pt', 'pt@gmail.com', 'x')
    res = client.post('/api/appointments/book', json={'doctor_id': 1})
    assert res.status_code == 400


def test_book_missing_symptoms(client):
    """Symptoms are required — booking without them returns 400."""
    _register_and_login(client, 'PtNoSym', 'ptnosym@gmail.com', 'x')
    res = client.post('/api/appointments/book', json={
        'doctor_id': 1, 'date': '2026-07-16', 'time_slot': '10:00'
    })
    assert res.status_code == 400
    assert 'symptoms' in res.get_json().get('error', '').lower()


def test_book_appointment_success(client):
    """Full booking flow using seeded doctor (id=1)."""
    _register_and_login(client, 'BookUser', 'book@gmail.com', 'x')
    res = client.post('/api/appointments/book', json={
        'doctor_id': 1, 'date': '2026-07-15', 'time_slot': '11:00',
        'symptoms': 'Headache and fever for 2 days'
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data['status'] == 'Pending'
    assert 'appointment_id' in data


def test_double_booking_same_slot(client):
    """Two patients cannot book the same doctor/date/slot."""
    for n, e in [('P1','p1@gmail.com'), ('P2','p2@gmail.com')]:
        _register_and_login(client, n, e, 'pass')
        res = client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-07-20', 'time_slot': '09:00',
            'symptoms': 'Test symptoms for conflict test'
        })
        if n == 'P1':
            assert res.status_code == 201
        else:
            assert res.status_code == 409


# ─── Cancellation ─────────────────────────────────────────────

def test_cancel_own_appointment(client):
    _register_and_login(client, 'CUser', 'c@gmail.com', 'x')
    book_res = client.post('/api/appointments/book', json={
        'doctor_id': 1, 'date': '2026-08-01', 'time_slot': '10:30',
        'symptoms': 'Stomach pain since yesterday'
    })
    appt_id = book_res.get_json()['appointment_id']
    cancel_res = client.put(f'/api/appointments/{appt_id}/cancel')
    assert cancel_res.status_code == 200


def test_cancel_nonexistent_appointment(client):
    _register_and_login(client, 'NUser', 'n@gmail.com', 'x')
    res = client.put('/api/appointments/99999/cancel')
    assert res.status_code == 404
