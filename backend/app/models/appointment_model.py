"""
backend/app/models/appointment_model.py
Data-access helpers for the appointments table.
"""
from ..database.db import get_db
from ..utils.helpers import row_to_dict, rows_to_dict


def get_appointment(appt_id: int) -> dict:
    db  = get_db()
    row = db.execute(
        """SELECT a.*, u_d.name as doctor_name, dep.name as department,
                  u_p.name as patient_name, qt.token_number,
                  qt.queue_position, qt.estimated_wait, qt.status as queue_status
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           JOIN users u_d ON u_d.id = d.user_id
           JOIN patients p ON p.id = a.patient_id
           JOIN users u_p ON u_p.id = p.user_id
           LEFT JOIN departments dep ON dep.id = d.department_id
           LEFT JOIN queue_tokens qt ON qt.appointment_id = a.id
           WHERE a.id = ?""",
        (appt_id,)
    ).fetchone()
    return row_to_dict(row)


def get_patient_appointments(patient_id: int) -> list:
    db   = get_db()
    rows = db.execute(
        """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                  a.symptoms, a.created_at, u.name as doctor_name,
                  dep.name as department, qt.token_number, qt.queue_position
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           JOIN users u ON u.id = d.user_id
           LEFT JOIN departments dep ON dep.id = d.department_id
           LEFT JOIN queue_tokens qt ON qt.appointment_id = a.id
           WHERE a.patient_id = ?
           ORDER BY a.appointment_date DESC, a.time_slot DESC""",
        (patient_id,)
    ).fetchall()
    return rows_to_dict(rows)


def get_doctor_appointments(doctor_id: int, date: str = None) -> list:
    db   = get_db()
    sql  = """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                     a.symptoms, a.notes, u.name as patient_name,
                     p.age, p.blood_group, qt.token_number, qt.queue_position
              FROM appointments a
              JOIN patients p ON p.id = a.patient_id
              JOIN users u ON u.id = p.user_id
              LEFT JOIN queue_tokens qt ON qt.appointment_id = a.id
              WHERE a.doctor_id = ?"""
    args = [doctor_id]
    if date:
        sql  += " AND a.appointment_date = ?"
        args.append(date)
    sql += " ORDER BY a.appointment_date, a.time_slot"
    return rows_to_dict(db.execute(sql, args).fetchall())


def update_status(appt_id: int, status: str, notes: str = None) -> None:
    """Update an appointment's status. Existing notes are preserved unless
    new notes are explicitly provided."""
    db = get_db()
    if notes is not None:
        db.execute(
            "UPDATE appointments SET status=?, notes=? WHERE id=?",
            (status, notes, appt_id)
        )
    else:
        db.execute(
            "UPDATE appointments SET status=? WHERE id=?",
            (status, appt_id)
        )
    db.commit()
