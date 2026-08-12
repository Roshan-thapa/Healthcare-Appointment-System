"""
backend/app/models/queue_model.py
Data-access helpers for the queue_tokens table.
"""
from ..database.db import get_db
from ..utils.helpers import row_to_dict, rows_to_dict


def get_queue_token(appointment_id: int) -> dict:
    db  = get_db()
    row = db.execute(
        "SELECT * FROM queue_tokens WHERE appointment_id=?", (appointment_id,)
    ).fetchone()
    return row_to_dict(row)


def get_doctor_queue_today(doctor_id: int, date: str = None) -> list:
    db = get_db()
    if date:
        date_clause = "a.appointment_date=?"
        args = (doctor_id, date)
    else:
        date_clause = "a.appointment_date=date('now')"
        args = (doctor_id,)
    rows = db.execute(
        f"""SELECT qt.*, a.time_slot, u.name as patient_name
            FROM queue_tokens qt
            JOIN appointments a ON a.id = qt.appointment_id
            JOIN patients p ON p.id = a.patient_id
            JOIN users u ON u.id = p.user_id
            WHERE a.doctor_id=? AND {date_clause}
            AND a.status NOT IN ('Cancelled','No-Show')
            ORDER BY qt.queue_position""",
        args
    ).fetchall()
    return rows_to_dict(rows)


def update_queue_status(token_id: int, status: str) -> None:
    db = get_db()
    db.execute("UPDATE queue_tokens SET status=? WHERE id=?", (status, token_id))
    db.commit()
