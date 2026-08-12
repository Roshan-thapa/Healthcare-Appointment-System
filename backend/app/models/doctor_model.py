"""
backend/app/models/doctor_model.py
Data-access helpers for the doctors table.
"""
from ..database.db import get_db
from ..utils.helpers import row_to_dict, rows_to_dict


def get_all_available(department_id: int = None) -> list:
    db   = get_db()
    sql  = """SELECT d.id, u.name, d.specialization, d.fee, d.experience_yrs,
                     d.is_available, d.hospital_name, dep.name as department, dep.id as department_id
              FROM doctors d
              JOIN users u ON u.id = d.user_id
              LEFT JOIN departments dep ON dep.id = d.department_id
              WHERE d.is_available = 1"""
    args = ()
    if department_id:
        sql  += " AND d.department_id = ?"
        args  = (department_id,)
    return rows_to_dict(db.execute(sql, args).fetchall())


def get_doctor_by_user_id(user_id: int) -> dict:
    db  = get_db()
    row = db.execute(
        "SELECT * FROM doctors WHERE user_id = ?", (user_id,)
    ).fetchone()
    return row_to_dict(row)


def get_doctor_by_id(doctor_id: int) -> dict:
    db  = get_db()
    row = db.execute(
        """SELECT d.*, u.name, u.email, u.phone,
                  dep.name as department
           FROM doctors d
           JOIN users u ON u.id = d.user_id
           LEFT JOIN departments dep ON dep.id = d.department_id
           WHERE d.id = ?""",
        (doctor_id,)
    ).fetchone()
    return row_to_dict(row)
