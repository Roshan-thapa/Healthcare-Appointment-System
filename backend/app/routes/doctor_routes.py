import os
from datetime import datetime
from flask import Blueprint, request, jsonify, session, send_file
from werkzeug.utils import secure_filename
from ..database.db import get_db
from ..utils.security import role_required, login_required
from ..utils.helpers import rows_to_dict, row_to_dict
from ..utils.constants import DAYS_OF_WEEK

doctor_bp = Blueprint('doctor', __name__, url_prefix='/api/doctor')

ALLOWED_CERT_EXTENSIONS = {'pdf'}
MAX_CERT_SIZE_MB = 10


def _cert_upload_dir():
    root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', '..')
    )
    folder = os.path.join(root, 'backend', 'uploads', 'certifications')
    os.makedirs(folder, exist_ok=True)
    return folder


@doctor_bp.route('/upload-certification', methods=['POST'])
@role_required('doctor')
def upload_certification():
    """Upload a PDF certification document. Replaces any previous upload."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided. Send a PDF as multipart field "file".'}), 400

    f = request.files['file']
    if not f or f.filename == '':
        return jsonify({'error': 'No file selected.'}), 400

    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else ''
    if ext not in ALLOWED_CERT_EXTENSIONS:
        return jsonify({'error': 'Only PDF files are accepted for certification.'}), 400

    data = f.read()
    if len(data) > MAX_CERT_SIZE_MB * 1024 * 1024:
        return jsonify({'error': f'File too large. Maximum size is {MAX_CERT_SIZE_MB} MB.'}), 400
    f.seek(0)

    db  = get_db()
    did = session.get('profile_id')

    existing = db.execute(
        "SELECT certification_pdf FROM doctors WHERE id=?", (did,)
    ).fetchone()
    if existing and existing['certification_pdf']:
        old_path = os.path.join(_cert_upload_dir(), existing['certification_pdf'])
        if os.path.isfile(old_path):
            os.remove(old_path)

    filename = f"cert_{did}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
    save_path = os.path.join(_cert_upload_dir(), filename)
    f.save(save_path)

    db.execute(
        "UPDATE doctors SET certification_pdf=? WHERE id=?", (filename, did)
    )
    db.commit()
    return jsonify({'message': 'Certification uploaded successfully.', 'filename': filename}), 201


@doctor_bp.route('/certification-status', methods=['GET'])
@role_required('doctor')
def certification_status():
    """Return whether the logged-in doctor has a certification on file."""
    db  = get_db()
    did = session.get('profile_id')
    row = db.execute(
        "SELECT certification_pdf FROM doctors WHERE id=?", (did,)
    ).fetchone()
    has_cert = bool(row and row['certification_pdf'])
    return jsonify({'has_certification': has_cert,
                    'filename': (row['certification_pdf'] if has_cert else None)})


@doctor_bp.route('/list', methods=['GET'])
def list_doctors():
    """Public endpoint – list all available doctors."""
    db   = get_db()
    # Accept both 'department_id' and 'dept_id' for flexibility
    dept = request.args.get('department_id') or request.args.get('dept_id')
    sql  = """SELECT d.id, u.name, d.specialization, d.fee, d.experience_yrs,
                     d.is_available, d.hospital_name,
                     dep.name as department, dep.id as department_id
              FROM doctors d
              JOIN users u ON u.id=d.user_id
              LEFT JOIN departments dep ON dep.id=d.department_id
              WHERE d.is_available=1"""
    args = ()
    if dept:
        sql += " AND d.department_id=?"
        args = (dept,)
    rows = db.execute(sql, args).fetchall()
    return jsonify(rows_to_dict(rows))


@doctor_bp.route('/<int:doc_id>', methods=['GET'])
def get_doctor(doc_id):
    db  = get_db()
    row = db.execute(
        """SELECT d.id, u.name, u.email, u.phone, d.specialization, d.fee,
                  d.experience_yrs, d.bio, d.is_available, d.max_daily_slots,
                  d.hospital_name, dep.name as department
           FROM doctors d
           JOIN users u ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE d.id=?""",
        (doc_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Doctor not found'}), 404
    return jsonify(row_to_dict(row))


@doctor_bp.route('/profile', methods=['GET'])
@role_required('doctor')
def doctor_profile():
    db  = get_db()
    row = db.execute(
        """SELECT d.id, u.name, u.email, u.phone, d.specialization, d.fee,
                  d.experience_yrs, d.bio, d.is_available, d.max_daily_slots,
                  d.hospital_name, dep.name as department, dep.id as department_id
           FROM doctors d JOIN users u ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE u.id=?""",
        (session['user_id'],)
    ).fetchone()
    return jsonify(row_to_dict(row))


@doctor_bp.route('/profile', methods=['PUT'])
@role_required('doctor')
def update_doctor_profile():
    data = request.json or {}
    db   = get_db()
    db.execute("UPDATE users SET phone=? WHERE id=?",
               (data.get('phone'), session['user_id']))
    db.execute(
        "UPDATE doctors SET bio=?, fee=?, max_daily_slots=?, hospital_name=? WHERE user_id=?",
        (data.get('bio'), data.get('fee'), data.get('max_daily_slots'),
         data.get('hospital_name', ''), session['user_id'])
    )
    db.commit()
    return jsonify({'message': 'Profile updated'})


@doctor_bp.route('/appointments', methods=['GET'])
@role_required('doctor')
def doctor_appointments():
    """Active queue for today — excludes Completed and Cancelled appointments."""
    db  = get_db()
    did = session.get('profile_id')
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    rows = db.execute(
        """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                  a.symptoms, a.notes, a.created_at,
                  u.name as patient_name, p.id as patient_id,
                  p.age, p.blood_group, u.phone,
                  qt.token_number, qt.queue_position, qt.status as queue_status
           FROM appointments a
           JOIN patients p ON p.id=a.patient_id
           JOIN users u ON u.id=p.user_id
           LEFT JOIN queue_tokens qt ON qt.appointment_id=a.id
           WHERE a.doctor_id=?
             AND a.appointment_date=?
             AND a.status NOT IN ('Completed', 'Cancelled', 'Rejected', 'No-Show')
           ORDER BY qt.queue_position ASC, a.time_slot ASC""",
        (did, date)
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@doctor_bp.route('/appointments/history', methods=['GET'])
@role_required('doctor')
def appointment_history():
    """Completed appointment history with optional date and patient name search."""
    db   = get_db()
    did  = session.get('profile_id')
    date = request.args.get('date', '')
    search = (request.args.get('search', '') or '').strip().lower()

    sql  = """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                     a.symptoms, a.notes, a.created_at,
                     u.name as patient_name, p.id as patient_id,
                     p.age, p.blood_group, u.phone,
                     r.diagnosis, r.prescription, r.follow_up_date,
                     r.follow_up_notes, r.general_notes,
                     qt.token_number
              FROM appointments a
              JOIN patients p ON p.id=a.patient_id
              JOIN users u    ON u.id=p.user_id
              LEFT JOIN appointment_reviews r ON r.appointment_id=a.id
              LEFT JOIN queue_tokens qt ON qt.appointment_id=a.id
              WHERE a.doctor_id=?
                AND a.status='Completed'"""
    args = [did]
    if date:
        sql += " AND a.appointment_date=?"
        args.append(date)
    if search:
        sql += " AND LOWER(u.name) LIKE ?"
        args.append(f'%{search}%')
    sql += " ORDER BY a.appointment_date DESC, a.time_slot DESC"
    rows = db.execute(sql, args).fetchall()
    return jsonify(rows_to_dict(rows))




# NOTE: /appointments/pending MUST be registered before /appointments/<int:appt_id>/complete
# so Flask matches the literal string 'pending' first, not as an integer.

@doctor_bp.route('/appointments/pending', methods=['GET'])
@role_required('doctor')
def pending_appointments():
    """List all Pending appointment requests for this doctor."""
    db  = get_db()
    did = session.get('profile_id')
    rows = db.execute(
        """SELECT a.id, a.appointment_date, a.time_slot, a.symptoms, a.created_at,
                  u.name as patient_name, p.age, p.blood_group
           FROM appointments a
           JOIN patients p ON p.id=a.patient_id
           JOIN users u ON u.id=p.user_id
           WHERE a.doctor_id=? AND a.status='Pending'
           ORDER BY a.appointment_date, a.time_slot""",
        (did,)
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@doctor_bp.route('/appointments/<int:appt_id>/accept', methods=['PUT'])
@role_required('doctor')
def accept_appointment(appt_id):
    """Doctor accepts a pending appointment — assigns a queue token."""
    from ..utils.token_generator import generate_token_for_date
    db  = get_db()
    did = session.get('profile_id')

    row = db.execute(
        "SELECT * FROM appointments WHERE id=? AND doctor_id=? AND status='Pending'",
        (appt_id, did)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Pending appointment not found'}), 404

    date, time_slot = row['appointment_date'], row['time_slot']
    db.execute("UPDATE appointments SET status='Booked' WHERE id=?", (appt_id,))

    # Assign queue position and token now that it's confirmed
    position = db.execute(
        """SELECT COUNT(*) as c FROM appointments
           WHERE doctor_id=? AND appointment_date=?
           AND status NOT IN ('Cancelled','No-Show','Pending')""",
        (did, date)
    ).fetchone()['c']
    token    = generate_token_for_date(int(did), date, position)
    est_wait = (position - 1) * 15

    db.execute(
        """INSERT INTO queue_tokens (appointment_id, token_number, queue_position, estimated_wait)
           VALUES (?,?,?,?)""",
        (appt_id, token, position, est_wait)
    )

    # Notify patient
    patient_info = db.execute(
        "SELECT u.id as user_id, u.name FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
        (row['patient_id'],)
    ).fetchone()
    doctor_info = db.execute(
        "SELECT u.name FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?", (did,)
    ).fetchone()
    doc_name = doctor_info['name'] if doctor_info else 'Doctor'

    if patient_info:
        db.execute(
            "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
            (patient_info['user_id'],
             'Appointment Confirmed',
             f'Your appointment with {doc_name} on {date} at {time_slot} has been approved. '
             f'Queue token: {token}, Position: #{position}',
             'success')
        )
    db.commit()
    return jsonify({
        'message':                'Appointment accepted',
        'queue_token':            token,
        'queue_position':         position,
        'estimated_wait_minutes': est_wait
    })


@doctor_bp.route('/appointments/<int:appt_id>/reject', methods=['PUT'])
@role_required('doctor')
def reject_appointment(appt_id):
    """Doctor rejects a pending appointment request."""
    db   = get_db()
    did  = session.get('profile_id')
    data = request.json or {}

    row = db.execute(
        "SELECT * FROM appointments WHERE id=? AND doctor_id=? AND status='Pending'",
        (appt_id, did)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Pending appointment not found'}), 404

    reason = (data.get('reason') or '').strip() or 'No reason given'
    db.execute(
        "UPDATE appointments SET status='Cancelled', notes=? WHERE id=?",
        (f'Rejected by doctor: {reason}', appt_id)
    )

    # Notify patient
    patient_info = db.execute(
        "SELECT u.id as user_id FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
        (row['patient_id'],)
    ).fetchone()
    doctor_info = db.execute(
        "SELECT u.name FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?", (did,)
    ).fetchone()
    doc_name = doctor_info['name'] if doctor_info else 'Doctor'

    if patient_info:
        db.execute(
            "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
            (patient_info['user_id'],
             'Appointment Request Declined',
             f'Your appointment request with {doc_name} on {row["appointment_date"]} '
             f'at {row["time_slot"]} was declined. Reason: {reason}. Please book a different slot.',
             'alert')
        )
    db.commit()
    return jsonify({'message': 'Appointment rejected'})


@doctor_bp.route('/appointments/<int:appt_id>/complete', methods=['PUT'])
@role_required('doctor')
def complete_appointment(appt_id):
    db   = get_db()
    did  = session.get('profile_id')
    data = request.json or {}

    row = db.execute(
        "SELECT * FROM appointments WHERE id=? AND doctor_id=?", (appt_id, did)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Appointment not found'}), 404
    if row['status'] == 'Pending':
        return jsonify({'error': 'Appointment must be accepted before it can be completed.'}), 400

    db.execute(
        "UPDATE appointments SET status='Completed', notes=? WHERE id=? AND doctor_id=?",
        (data.get('notes', ''), appt_id, did)
    )
    db.execute(
        "UPDATE queue_tokens SET status='Completed' WHERE appointment_id=?", (appt_id,)
    )

    # If review fields are provided, save them in the same call
    # Note: modal sends 'notes' which maps to general_notes; accept both
    general_notes = data.get('general_notes') or data.get('notes', '')
    has_review = any([
        data.get('diagnosis'), data.get('prescription'),
        data.get('follow_up_date'), data.get('follow_up_notes'), general_notes
    ])
    if has_review:
        pid = row['patient_id']
        db.execute(
            """INSERT INTO appointment_reviews
               (appointment_id, doctor_id, patient_id, diagnosis, prescription,
                follow_up_date, follow_up_notes, general_notes)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(appointment_id) DO UPDATE SET
                 diagnosis=excluded.diagnosis, prescription=excluded.prescription,
                 follow_up_date=excluded.follow_up_date,
                 follow_up_notes=excluded.follow_up_notes,
                 general_notes=excluded.general_notes,
                 updated_at=CURRENT_TIMESTAMP""",
            (appt_id, did, pid,
             data.get('diagnosis', ''), data.get('prescription', ''),
             data.get('follow_up_date', ''), data.get('follow_up_notes', ''),
             general_notes)
        )

        # Notify patient that a review is available
        patient_info = db.execute(
            "SELECT u.id as uid FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
            (pid,)
        ).fetchone()
        doctor_info = db.execute(
            "SELECT u.name FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?", (did,)
        ).fetchone()
        if patient_info:
            db.execute(
                "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
                (patient_info['uid'],
                 'Consultation Review Available',
                 f'Dr. {doctor_info["name"] if doctor_info else "your doctor"} has added a '
                 f'consultation review for your appointment on {row["appointment_date"]}.',
                 'info')
            )

    db.commit()
    return jsonify({'message': 'Appointment marked as completed'})


@doctor_bp.route('/appointments/<int:appt_id>/review', methods=['POST'])
@role_required('doctor')
def save_review(appt_id):
    """Create or update the consultation review for a completed appointment."""
    db   = get_db()
    did  = session.get('profile_id')
    data = request.json or {}

    row = db.execute(
        "SELECT * FROM appointments WHERE id=? AND doctor_id=? AND status='Completed'",
        (appt_id, did)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Completed appointment not found'}), 404

    pid = row['patient_id']

    # Check if a review already exists BEFORE the upsert so we only notify once
    already_exists = db.execute(
        "SELECT id FROM appointment_reviews WHERE appointment_id=?", (appt_id,)
    ).fetchone()

    db.execute(
        """INSERT INTO appointment_reviews
           (appointment_id, doctor_id, patient_id, diagnosis, prescription,
            follow_up_date, follow_up_notes, general_notes)
           VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(appointment_id) DO UPDATE SET
             diagnosis=excluded.diagnosis, prescription=excluded.prescription,
             follow_up_date=excluded.follow_up_date,
             follow_up_notes=excluded.follow_up_notes,
             general_notes=excluded.general_notes,
             updated_at=CURRENT_TIMESTAMP""",
        (appt_id, did, pid,
         data.get('diagnosis', ''), data.get('prescription', ''),
         data.get('follow_up_date', ''), data.get('follow_up_notes', ''),
         data.get('general_notes', ''))
    )

    # Only notify patient on first creation, not every subsequent update
    if not already_exists:
        patient_info = db.execute(
            "SELECT u.id as uid FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
            (pid,)
        ).fetchone()
        doctor_info = db.execute(
            "SELECT u.name FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?", (did,)
        ).fetchone()
        if patient_info:
            db.execute(
                "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
                (patient_info['uid'],
                 'Consultation Review Available',
                 f'Dr. {doctor_info["name"] if doctor_info else "your doctor"} has added a '
                 f'consultation review for your appointment on {row["appointment_date"]}.',
                 'info')
            )

    db.commit()
    return jsonify({'message': 'Review saved successfully'})


@doctor_bp.route('/dashboard-stats', methods=['GET'])
@role_required('doctor')
def doctor_stats():
    db  = get_db()
    did = session.get('profile_id')
    today_total = db.execute(
        """SELECT COUNT(*) as c FROM appointments
           WHERE doctor_id=? AND appointment_date=date('now')
           AND status NOT IN ('Cancelled','No-Show','Pending')""",
        (did,)
    ).fetchone()['c']
    today_completed = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE doctor_id=? AND appointment_date=date('now') AND status='Completed'",
        (did,)
    ).fetchone()['c']
    today_waiting = db.execute(
        """SELECT COUNT(*) as c FROM appointments a
           JOIN queue_tokens qt ON qt.appointment_id=a.id
           WHERE a.doctor_id=? AND a.appointment_date=date('now') AND qt.status='Waiting'""",
        (did,)
    ).fetchone()['c']
    total_patients = db.execute(
        "SELECT COUNT(DISTINCT patient_id) as c FROM appointments WHERE doctor_id=?", (did,)
    ).fetchone()['c']
    pending_requests = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE doctor_id=? AND status='Pending'", (did,)
    ).fetchone()['c']
    return jsonify({
        'today_total':       today_total,
        'today_completed':   today_completed,
        'today_waiting':     today_waiting,
        'total_patients':    total_patients,
        'pending_requests':  pending_requests
    })


@doctor_bp.route('/schedules', methods=['GET'])
@role_required('doctor')
def get_schedules():
    db  = get_db()
    did = session.get('profile_id')
    rows = db.execute(
        "SELECT * FROM doctor_schedules WHERE doctor_id=? ORDER BY id",
        (did,)
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@doctor_bp.route('/schedules', methods=['POST'])
@role_required('doctor')
def add_schedule():
    data = request.json or {}
    db   = get_db()
    did  = session.get('profile_id')

    day_of_week = data.get('day_of_week')
    start_time  = data.get('start_time')
    end_time    = data.get('end_time')
    slot_duration = data.get('slot_duration', 15)

    if not all([day_of_week, start_time, end_time]):
        return jsonify({'error': 'day_of_week, start_time, and end_time are required'}), 400
    if day_of_week not in DAYS_OF_WEEK:
        return jsonify({'error': f'day_of_week must be one of {", ".join(DAYS_OF_WEEK)}'}), 400

    try:
        start_dt = datetime.strptime(start_time, '%H:%M')
        end_dt   = datetime.strptime(end_time, '%H:%M')
    except (ValueError, TypeError):
        return jsonify({'error': 'start_time and end_time must be in HH:MM 24-hour format'}), 400
    if start_dt >= end_dt:
        return jsonify({'error': 'start_time must be earlier than end_time'}), 400

    try:
        slot_duration = int(slot_duration)
    except (ValueError, TypeError):
        return jsonify({'error': 'slot_duration must be a whole number of minutes'}), 400
    if slot_duration < 1:
        # A zero or negative duration would never advance the slot generator,
        # hanging the server on every future request for this schedule.
        return jsonify({'error': 'slot_duration must be at least 1 minute'}), 400

    db.execute(
        "INSERT INTO doctor_schedules (doctor_id, day_of_week, start_time, end_time, slot_duration) VALUES (?,?,?,?,?)",
        (did, day_of_week, start_time, end_time, slot_duration)
    )
    db.commit()
    return jsonify({'message': 'Schedule added'}), 201


@doctor_bp.route('/schedules/<int:sid>', methods=['DELETE'])
@role_required('doctor')
def delete_schedule(sid):
    db = get_db()
    db.execute("DELETE FROM doctor_schedules WHERE id=? AND doctor_id=?",
               (sid, session.get('profile_id')))
    db.commit()
    return jsonify({'message': 'Schedule removed'})
