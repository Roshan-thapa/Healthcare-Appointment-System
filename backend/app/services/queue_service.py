"""
backend/app/services/queue_service.py
Business logic for queue management.
"""
from ..database.db import get_db
from ..ai.wait_time_predictor import predict_wait_time
from ..utils.helpers import row_to_dict, rows_to_dict


def get_queue_status(appointment_id: int) -> dict:
    """Get full queue status + wait time prediction for an appointment."""
    db  = get_db()
    row = db.execute(
        """SELECT qt.*, a.appointment_date, a.time_slot,
                  a.status as appt_status, u.name as doctor_name,
                  dep.name as department
           FROM queue_tokens qt
           JOIN appointments a ON a.id = qt.appointment_id
           JOIN doctors d ON d.id = a.doctor_id
           JOIN users u ON u.id = d.user_id
           LEFT JOIN departments dep ON dep.id = d.department_id
           WHERE qt.appointment_id = ?""",
        (appointment_id,)
    ).fetchone()

    if not row:
        raise LookupError('Queue record not found')

    result     = row_to_dict(row)
    prediction = predict_wait_time(row['queue_position'] or 1)
    result.update(prediction)
    return result


def get_doctor_live_queue(doctor_id: int, date: str = None) -> list:
    """All active queue entries for a doctor on a given date."""
    db = get_db()
    if date:
        date_clause = "a.appointment_date=?"
        args = (doctor_id, date)
    else:
        date_clause = "a.appointment_date=date('now')"
        args = (doctor_id,)
    rows = db.execute(
        f"""SELECT qt.token_number, qt.queue_position, qt.status as queue_status,
                   a.time_slot, u.name as patient_name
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
