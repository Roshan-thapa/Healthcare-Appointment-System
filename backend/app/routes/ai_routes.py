from flask import Blueprint, request, jsonify, session
from ..database.db import get_db
from ..utils.security import login_required, role_required
from ..utils.helpers import rows_to_dict
from ..ai.symptom_checker import analyze_symptoms
from ..ai.reminder_generator import generate_reminder
from ..ai.ai_summary_service import generate_daily_summary, generate_patient_summary

ai_bp = Blueprint('ai', __name__, url_prefix='/api/ai')


@ai_bp.route('/status', methods=['GET'])
def ai_status():
    """Let the frontend know whether the Gemini AI is configured and active."""
    import os
    has_key = bool(os.getenv('GEMINI_API_KEY', '').strip())
    from ..ai.symptom_checker import _GEMINI_OK
    return jsonify({
        'ai_available': has_key and _GEMINI_OK,
        'mode': 'gemini' if (has_key and _GEMINI_OK) else 'fallback',
        'message': 'AI-powered analysis active' if (has_key and _GEMINI_OK)
                   else 'No GEMINI_API_KEY set — using rule-based analysis'
    })


@ai_bp.route('/symptom-check', methods=['POST'])
@login_required
def symptom_check():
    data     = request.json or {}
    symptoms = data.get('symptoms', '').strip()
    if not symptoms:
        return jsonify({'error': 'Symptoms are required'}), 400

    # Get patient age if available
    age = None
    db  = get_db()
    if session.get('role') == 'patient':
        row = db.execute(
            "SELECT age FROM patients WHERE user_id=?", (session['user_id'],)
        ).fetchone()
        age = row['age'] if row else None

    result = analyze_symptoms(symptoms, age)

    # Save analysis — only when we have a valid patient profile_id
    if session.get('role') == 'patient' and session.get('profile_id'):
        pid = session.get('profile_id')
        db.execute(
            """INSERT INTO ai_symptom_analyses
               (patient_id, symptoms, department_suggestion, urgency_level, advice, full_response)
               VALUES (?,?,?,?,?,?)""",
            (pid, symptoms, result.get('department'),
             result.get('urgency'), result.get('advice'), result.get('full_response'))
        )
        db.commit()

    return jsonify(result)


@ai_bp.route('/reminder/<int:appt_id>', methods=['GET'])
@login_required
def get_reminder(appt_id):
    db  = get_db()
    row = db.execute(
        """SELECT a.appointment_date, a.time_slot, a.patient_id, a.doctor_id,
                  u_d.name as doctor_name, dep.name as department,
                  u_p.name as patient_name
           FROM appointments a
           JOIN doctors d ON d.id=a.doctor_id
           JOIN users u_d ON u_d.id=d.user_id
           JOIN patients p ON p.id=a.patient_id
           JOIN users u_p ON u_p.id=p.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE a.id=?""",
        (appt_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Appointment not found'}), 404

    # Only the owning patient, the assigned doctor, or an admin may view it.
    role        = session.get('role')
    profile_id  = session.get('profile_id')
    is_owner    = (role == 'patient' and row['patient_id'] == profile_id) or \
                  (role == 'doctor'  and row['doctor_id']  == profile_id)
    if not (is_owner or role == 'admin'):
        return jsonify({'error': 'Permission denied'}), 403

    msg = generate_reminder(
        row['patient_name'], row['doctor_name'], row['department'] or 'General',
        row['appointment_date'], row['time_slot']
    )
    # Store as notification
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (session['user_id'], 'Appointment Reminder', msg, 'reminder')
    )
    db.commit()
    return jsonify({'reminder': msg})


@ai_bp.route('/doctor-summary', methods=['GET'])
@role_required('doctor')
def doctor_summary():
    db   = get_db()
    did  = session.get('profile_id')
    date = request.args.get('date', 'today')

    if date == 'today':
        from datetime import datetime
        date = datetime.now().strftime('%Y-%m-%d')

    rows = db.execute(
        """SELECT a.symptoms, dep.name as department
           FROM appointments a
           JOIN doctors d ON d.id=a.doctor_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE a.doctor_id=? AND a.appointment_date=?""",
        (did, date)
    ).fetchall()

    doc_row = db.execute(
        "SELECT u.name FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?",
        (did,)
    ).fetchone()
    doc_name = doc_row['name'] if doc_row else 'Doctor'

    summary = generate_daily_summary(doc_name, date,
                                     [dict(r) for r in rows])
    return jsonify({'summary': summary, 'date': date, 'total': len(rows)})


@ai_bp.route('/patient-summary/<int:patient_id>', methods=['GET'])
@role_required('doctor', 'admin')
def patient_summary(patient_id):
    db   = get_db()
    rows = db.execute(
        """SELECT a.appointment_date, u.name as doctor_name
           FROM appointments a
           JOIN doctors d ON d.id=a.doctor_id
           JOIN users u ON u.id=d.user_id
           WHERE a.patient_id=? ORDER BY a.appointment_date DESC""",
        (patient_id,)
    ).fetchall()
    patient_row = db.execute(
        "SELECT u.name FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
        (patient_id,)
    ).fetchone()
    name    = patient_row['name'] if patient_row else 'Patient'
    summary = generate_patient_summary(name, [dict(r) for r in rows])
    return jsonify({'summary': summary})


@ai_bp.route('/symptom-history', methods=['GET'])
@role_required('patient')
def symptom_history():
    db  = get_db()
    pid = session.get('profile_id')
    rows = db.execute(
        """SELECT symptoms, department_suggestion, urgency_level, advice, created_at
           FROM ai_symptom_analyses WHERE patient_id=?
           ORDER BY created_at DESC LIMIT 10""",
        (pid,)
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@ai_bp.route('/departments', methods=['GET'])
def list_departments():
    db   = get_db()
    rows = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    return jsonify(rows_to_dict(rows))


@ai_bp.route('/notifications', methods=['GET'])
@login_required
def get_notifications():
    db   = get_db()
    rows = db.execute(
        "SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 20",
        (session['user_id'],)
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@ai_bp.route('/notifications/<int:nid>/read', methods=['PUT'])
@login_required
def mark_read(nid):
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",
               (nid, session['user_id']))
    db.commit()
    return jsonify({'message': 'Marked as read'})


@ai_bp.route('/notifications/read-all', methods=['PUT'])
@login_required
def mark_all_read():
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",
               (session['user_id'],))
    db.commit()
    return jsonify({'message': 'All marked as read'})
