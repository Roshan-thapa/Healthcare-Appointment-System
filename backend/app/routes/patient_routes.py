from flask import Blueprint, request, jsonify, session
from ..database.db import get_db
from ..utils.security import role_required
from ..utils.helpers import rows_to_dict, row_to_dict

patient_bp = Blueprint('patient', __name__, url_prefix='/api/patient')


@patient_bp.route('/profile', methods=['GET'])
@role_required('patient')
def get_profile():
    db = get_db()
    row = db.execute(
        """SELECT u.id, u.name, u.email, u.phone, u.created_at,
                  p.id as patient_id, p.age, p.blood_group, p.address,
                  p.emergency_contact, p.medical_history
           FROM users u JOIN patients p ON p.user_id=u.id
           WHERE u.id=?""",
        (session['user_id'],)
    ).fetchone()
    return jsonify(row_to_dict(row))


@patient_bp.route('/profile', methods=['PUT'])
@role_required('patient')
def update_profile():
    data = request.json or {}
    db   = get_db()
    # COALESCE keeps each column's existing value when a field isn't
    # included in the request, instead of silently wiping it with NULL.
    db.execute(
        "UPDATE users SET phone=COALESCE(?, phone) WHERE id=?",
        (data.get('phone'), session['user_id'])
    )
    db.execute(
        """UPDATE patients SET
               age=COALESCE(?, age),
               blood_group=COALESCE(?, blood_group),
               address=COALESCE(?, address),
               emergency_contact=COALESCE(?, emergency_contact),
               medical_history=COALESCE(?, medical_history)
           WHERE user_id=?""",
        (data.get('age'), data.get('blood_group'), data.get('address'),
         data.get('emergency_contact'), data.get('medical_history'),
         session['user_id'])
    )
    db.commit()
    return jsonify({'message': 'Profile updated'})


@patient_bp.route('/appointments', methods=['GET'])
@role_required('patient')
def my_appointments():
    db  = get_db()
    pid = session.get('profile_id')
    rows = db.execute(
        """SELECT a.id, a.appointment_date, a.time_slot, a.status, a.symptoms,
                  a.created_at, d.id as doctor_id,
                  u.name as doctor_name, d.hospital_name,
                  dep.name as department,
                  qt.token_number, qt.queue_position, qt.estimated_wait, qt.status as queue_status
           FROM appointments a
           JOIN doctors d ON d.id=a.doctor_id
           JOIN users u ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           LEFT JOIN queue_tokens qt ON qt.appointment_id=a.id
           WHERE a.patient_id=?
           ORDER BY a.appointment_date DESC, a.time_slot DESC""",
        (pid,)
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@patient_bp.route('/dashboard-stats', methods=['GET'])
@role_required('patient')
def dashboard_stats():
    db  = get_db()
    pid = session.get('profile_id')
    total = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE patient_id=?", (pid,)
    ).fetchone()['c']
    upcoming = db.execute(
        """SELECT COUNT(*) as c FROM appointments
           WHERE patient_id=? AND status IN ('Booked','Confirmed')
           AND appointment_date >= date('now')""", (pid,)
    ).fetchone()['c']
    completed = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE patient_id=? AND status='Completed'",
        (pid,)
    ).fetchone()['c']
    unread = db.execute(
        "SELECT COUNT(*) as c FROM notifications WHERE user_id=? AND is_read=0",
        (session['user_id'],)
    ).fetchone()['c']
    return jsonify({
        'total': total, 'upcoming': upcoming,
        'completed': completed, 'unread_notifications': unread
    })
