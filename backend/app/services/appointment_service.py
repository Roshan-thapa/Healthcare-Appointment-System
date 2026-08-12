"""
backend/app/services/appointment_service.py
Business logic for appointment management.
"""
from ..database.db import get_db
from ..utils.token_generator import generate_token_for_date
from ..utils.helpers import get_time_slots, is_past_slot, is_valid_date
from ..ai.slot_recommender import recommend_best_slot
from datetime import datetime


def get_available_slots(doctor_id: int, date: str) -> dict:
    """Return free and booked slots for a doctor on a date."""
    if not is_valid_date(date):
        return {'slots': [], 'booked': [], 'error': 'date must be a valid date in YYYY-MM-DD format'}

    db       = get_db()
    day_name = datetime.strptime(date, '%Y-%m-%d').strftime('%A')

    sched = db.execute(
        "SELECT * FROM doctor_schedules WHERE doctor_id=? AND day_of_week=?",
        (doctor_id, day_name)
    ).fetchone()

    if not sched:
        return {'slots': [], 'booked': [], 'message': 'Doctor not available on this day'}

    all_slots   = get_time_slots(sched['start_time'], sched['end_time'],
                                  sched['slot_duration'])
    booked_rows = db.execute(
        """SELECT time_slot FROM appointments
           WHERE doctor_id=? AND appointment_date=?
           AND status NOT IN ('Cancelled','No-Show')""",
        (doctor_id, date)
    ).fetchall()
    booked = {r['time_slot'] for r in booked_rows}
    free   = [s for s in all_slots if s not in booked and not is_past_slot(date, s)]
    rec    = recommend_best_slot(free, list(booked))

    return {
        'slots': free, 'booked': list(booked),
        'recommended': rec.get('slot'),
        'recommendation_reason': rec.get('reason')
    }


def create_appointment(patient_id: int, doctor_id: int,
                        date: str, time_slot: str,
                        symptoms: str = '') -> dict:
    """Create appointment + queue token. Returns dict with token info."""
    db = get_db()

    if not is_valid_date(date):
        raise ValueError('date must be a valid date in YYYY-MM-DD format')
    if is_past_slot(date, time_slot):
        raise ValueError('Cannot book an appointment time that has already passed')

    # Check slot not taken
    existing = db.execute(
        """SELECT id FROM appointments WHERE doctor_id=? AND appointment_date=?
           AND time_slot=? AND status NOT IN ('Cancelled','No-Show')""",
        (doctor_id, date, time_slot)
    ).fetchone()
    if existing:
        raise ValueError('This slot is already booked')

    db.execute(
        """INSERT INTO appointments
           (patient_id, doctor_id, appointment_date, time_slot, status, symptoms)
           VALUES (?,?,?,?,?,?)""",
        (patient_id, doctor_id, date, time_slot, 'Booked', symptoms)
    )
    appt_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Queue position = total active bookings for that doctor/date
    position = db.execute(
        """SELECT COUNT(*) as c FROM appointments
           WHERE doctor_id=? AND appointment_date=?
           AND status NOT IN ('Cancelled','No-Show')""",
        (doctor_id, date)
    ).fetchone()['c']

    token    = generate_token_for_date(doctor_id, date, position)
    est_wait = (position - 1) * 15

    db.execute(
        """INSERT INTO queue_tokens
           (appointment_id, token_number, queue_position, estimated_wait)
           VALUES (?,?,?,?)""",
        (appt_id, token, position, est_wait)
    )
    db.commit()

    return {
        'appointment_id': appt_id,
        'queue_token': token,
        'queue_position': position,
        'estimated_wait_minutes': est_wait
    }


def cancel_appointment(appointment_id: int, patient_id: int) -> None:
    """Cancel an appointment owned by the given patient."""
    db  = get_db()
    row = db.execute(
        "SELECT * FROM appointments WHERE id=? AND patient_id=?",
        (appointment_id, patient_id)
    ).fetchone()
    if not row:
        raise LookupError('Appointment not found')
    if row['status'] in ('Completed', 'Cancelled'):
        raise ValueError(f'Cannot cancel a {row["status"]} appointment')

    db.execute("UPDATE appointments SET status='Cancelled' WHERE id=?",
               (appointment_id,))
    db.execute("UPDATE queue_tokens SET status='Skipped' WHERE appointment_id=?",
               (appointment_id,))
    db.commit()
