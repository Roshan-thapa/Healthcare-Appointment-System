"""
backend/app/services/report_service.py
Generates structured appointment and analytics reports.
"""
from ..database.db import get_db
from ..utils.helpers import rows_to_dict
from datetime import datetime, timedelta


def get_appointment_report(doctor_id: int = None, date: str = None,
                            status: str = None) -> dict:
    """
    Flexible appointment report with optional filters.
    Returns summary stats + rows.
    """
    db   = get_db()
    sql  = """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                     a.symptoms, a.notes, a.created_at,
                     u_p.name as patient_name, p.age, p.blood_group,
                     u_d.name as doctor_name, dep.name as department,
                     qt.token_number
              FROM appointments a
              JOIN patients p  ON p.id  = a.patient_id
              JOIN users u_p   ON u_p.id = p.user_id
              JOIN doctors d   ON d.id  = a.doctor_id
              JOIN users u_d   ON u_d.id = d.user_id
              LEFT JOIN departments dep ON dep.id = d.department_id
              LEFT JOIN queue_tokens qt ON qt.appointment_id = a.id
              WHERE 1=1"""
    args = []
    if doctor_id:
        sql += " AND a.doctor_id = ?";  args.append(doctor_id)
    if date:
        sql += " AND a.appointment_date = ?";  args.append(date)
    if status:
        sql += " AND a.status = ?";  args.append(status)
    sql += " ORDER BY a.appointment_date DESC, a.time_slot"

    rows = rows_to_dict(db.execute(sql, args).fetchall())

    # Summary counts
    summary = {
        'total':     len(rows),
        'booked':    sum(1 for r in rows if r['status'] == 'Booked'),
        'confirmed': sum(1 for r in rows if r['status'] == 'Confirmed'),
        'completed': sum(1 for r in rows if r['status'] == 'Completed'),
        'cancelled': sum(1 for r in rows if r['status'] == 'Cancelled'),
        'no_show':   sum(1 for r in rows if r['status'] == 'No-Show'),
    }
    return {'summary': summary, 'rows': rows}


def get_weekly_report(doctor_id: int = None) -> dict:
    """Report for the last 7 days."""
    db = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')

    sql  = """SELECT appointment_date as date, COUNT(*) as total,
                     SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) as completed,
                     SUM(CASE WHEN status='Cancelled' THEN 1 ELSE 0 END) as cancelled
              FROM appointments
              WHERE appointment_date BETWEEN ? AND ?"""
    args = [week_ago, today]
    if doctor_id:
        sql += " AND doctor_id = ?";  args.append(doctor_id)
    sql += " GROUP BY appointment_date ORDER BY appointment_date"

    rows = rows_to_dict(db.execute(sql, args).fetchall())
    return {
        'period': f"{week_ago} to {today}",
        'days': rows,
        'totals': {
            'appointments': sum(r['total'] for r in rows),
            'completed':    sum(r['completed'] for r in rows),
            'cancelled':    sum(r['cancelled'] for r in rows),
        }
    }


def get_department_report() -> list:
    """Appointments grouped by department."""
    db   = get_db()
    rows = db.execute(
        """SELECT dep.name as department, dep.icon,
                  COUNT(*) as total,
                  SUM(CASE WHEN a.status='Completed' THEN 1 ELSE 0 END) as completed,
                  SUM(CASE WHEN a.status='Cancelled' THEN 1 ELSE 0 END) as cancelled,
                  COUNT(DISTINCT d.id) as doctor_count
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           LEFT JOIN departments dep ON dep.id = d.department_id
           GROUP BY dep.id ORDER BY total DESC"""
    ).fetchall()
    return rows_to_dict(rows)
