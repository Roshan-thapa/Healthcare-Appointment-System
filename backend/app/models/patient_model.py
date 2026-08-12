"""
backend/app/models/patient_model.py
Data-access helpers for the patients table.
"""
from ..database.db import get_db
from ..utils.helpers import row_to_dict, rows_to_dict


def get_patient_by_user_id(user_id: int) -> dict:
    db  = get_db()
    row = db.execute(
        """SELECT p.*, u.name, u.email, u.phone
           FROM patients p JOIN users u ON u.id = p.user_id
           WHERE p.user_id = ?""",
        (user_id,)
    ).fetchone()
    return row_to_dict(row)


def get_patient_by_id(patient_id: int) -> dict:
    db  = get_db()
    row = db.execute(
        """SELECT p.*, u.name, u.email, u.phone
           FROM patients p JOIN users u ON u.id = p.user_id
           WHERE p.id = ?""",
        (patient_id,)
    ).fetchone()
    return row_to_dict(row)


def get_all_patients() -> list:
    db   = get_db()
    rows = db.execute(
        """SELECT p.id, u.name, u.email, u.phone, p.age,
                  p.blood_group, p.address, u.created_at
           FROM patients p JOIN users u ON u.id = p.user_id
           ORDER BY u.name"""
    ).fetchall()
    return rows_to_dict(rows)


def update_patient(user_id: int, age, blood_group: str,
                   address: str, emergency_contact: str,
                   medical_history: str) -> None:
    db = get_db()
    db.execute(
        """UPDATE patients SET age=?, blood_group=?, address=?,
           emergency_contact=?, medical_history=?
           WHERE user_id=?""",
        (age, blood_group, address, emergency_contact, medical_history, user_id)
    )
    db.commit()
