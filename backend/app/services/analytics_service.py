"""
backend/app/services/analytics_service.py
Analytics and reporting business logic.
"""
from ..database.db import get_db
from ..utils.helpers import rows_to_dict


def get_system_analytics() -> dict:
    """Return full analytics data for the admin dashboard."""
    db = get_db()

    by_dept = db.execute(
        """SELECT dep.name as department, COUNT(*) as count
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           LEFT JOIN departments dep ON dep.id = d.department_id
           GROUP BY dep.name ORDER BY count DESC"""
    ).fetchall()

    by_status = db.execute(
        "SELECT status, COUNT(*) as count FROM appointments GROUP BY status"
    ).fetchall()

    by_date = db.execute(
        """SELECT appointment_date as date, COUNT(*) as count
           FROM appointments GROUP BY appointment_date
           ORDER BY appointment_date DESC LIMIT 14"""
    ).fetchall()

    top_doctors = db.execute(
        """SELECT u.name, COUNT(*) as total
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           JOIN users u ON u.id = d.user_id
           GROUP BY d.id ORDER BY total DESC LIMIT 5"""
    ).fetchall()

    return {
        'by_department': rows_to_dict(by_dept),
        'by_status':     rows_to_dict(by_status),
        'by_date':       rows_to_dict(by_date),
        'top_doctors':   rows_to_dict(top_doctors),
    }


def get_doctor_report(doctor_id: int) -> dict:
    """Per-doctor appointment report."""
    db = get_db()

    total = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE doctor_id=?",
        (doctor_id,)
    ).fetchone()['c']

    by_status = db.execute(
        """SELECT status, COUNT(*) as count FROM appointments
           WHERE doctor_id=? GROUP BY status""",
        (doctor_id,)
    ).fetchall()

    by_date = db.execute(
        """SELECT appointment_date as date, COUNT(*) as count
           FROM appointments WHERE doctor_id=?
           GROUP BY appointment_date ORDER BY appointment_date DESC LIMIT 7""",
        (doctor_id,)
    ).fetchall()

    return {
        'total':     total,
        'by_status': rows_to_dict(by_status),
        'by_date':   rows_to_dict(by_date),
    }
