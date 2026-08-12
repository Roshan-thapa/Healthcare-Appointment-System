from datetime import datetime
from flask import Blueprint, request, jsonify, session
from ..database.db import get_db
from ..utils.security import login_required, role_required
from ..utils.helpers import row_to_dict, get_time_slots, is_past_slot, is_valid_date
from ..utils.token_generator import generate_token_for_date
from ..ai.slot_recommender import recommend_best_slot

appointment_bp = Blueprint('appointment', __name__, url_prefix='/api/appointments')


@appointment_bp.route('/available-slots', methods=['GET'])
@login_required
def available_slots():
    """Return free time slots for a doctor on a date."""
    doc_id = request.args.get('doctor_id')
    date   = request.args.get('date')
    if not doc_id or not date:
        return jsonify({'error': 'doctor_id and date required'}), 400
    if not is_valid_date(date):
        return jsonify({'error': 'date must be a valid date in YYYY-MM-DD format'}), 400

    db  = get_db()
    # Get doctor info including hospital_name
    doctor_info = db.execute(
        """SELECT u.name, d.hospital_name, dep.name as department
               FROM doctors d
               JOIN users u ON u.id=d.user_id
               LEFT JOIN departments dep ON dep.id=d.department_id
               WHERE d.id=?""",
        (doc_id,)
    ).fetchone()

    # Get doctor schedule for that day
    day_name = datetime.strptime(date, '%Y-%m-%d').strftime('%A')
    sched = db.execute(
        "SELECT * FROM doctor_schedules WHERE doctor_id=? AND day_of_week=?",
        (doc_id, day_name)
    ).fetchone()

    if not sched:
        return jsonify({
            'slots':        [],
            'booked':       [],
            'message':      'Doctor not available on this day',
            'doctor_name':  doctor_info['name']         if doctor_info else '',
            'hospital_name': doctor_info['hospital_name'] if doctor_info else '',
            'department':   doctor_info['department']   if doctor_info else '',
        })

    all_slots = get_time_slots(sched['start_time'], sched['end_time'],
                                sched['slot_duration'])
    # Get already booked slots
    booked_rows = db.execute(
        "SELECT time_slot FROM appointments WHERE doctor_id=? AND appointment_date=? AND status NOT IN ('Cancelled','No-Show')",
        (doc_id, date)
    ).fetchall()
    booked = {r['time_slot'] for r in booked_rows}

    free = [s for s in all_slots if s not in booked and not is_past_slot(date, s)]
    rec  = recommend_best_slot(free, list(booked))
    doctor_name   = doctor_info['name']        if doctor_info else ''
    hospital_name = doctor_info['hospital_name'] if doctor_info else ''
    department    = doctor_info['department']   if doctor_info else ''

    message = None
    if not free:
        unbooked = [s for s in all_slots if s not in booked]
        if not unbooked:
            message = 'All slots are booked for this date'
        elif all(is_past_slot(date, s) for s in unbooked):
            message = "All of today's slots have already passed"
        else:
            message = 'No slots available for this date'

    return jsonify({
        'slots':                free,
        'booked':               list(booked),
        'message':              message,
        'recommended':          rec.get('slot'),
        'recommendation_reason': rec.get('reason'),
        'doctor_name':          doctor_name,
        'hospital_name':        hospital_name,
        'department':           department,
    })


@appointment_bp.route('/book', methods=['POST'])
@role_required('patient')
def book_appointment():
    data      = request.json or {}
    doc_id    = data.get('doctor_id')
    date      = data.get('date')
    time_slot = data.get('time_slot')
    symptoms  = (data.get('symptoms') or '').strip()

    if not all([doc_id, date, time_slot]):
        return jsonify({'error': 'doctor_id, date, and time_slot are required'}), 400
    if not symptoms:
        return jsonify({'error': 'Symptoms are required. Please describe your symptoms before booking.'}), 400
    if not is_valid_date(date):
        return jsonify({'error': 'date must be a valid date in YYYY-MM-DD format'}), 400
    if is_past_slot(date, time_slot):
        return jsonify({'error': 'Cannot book an appointment time that has already passed'}), 400

    db  = get_db()
    pid = session.get('profile_id')

    # Slot is held once a Pending request exists
    existing = db.execute(
        """SELECT id FROM appointments WHERE doctor_id=? AND appointment_date=?
           AND time_slot=? AND status NOT IN ('Cancelled','No-Show')""",
        (doc_id, date, time_slot)
    ).fetchone()
    if existing:
        return jsonify({'error': 'This slot is already booked or pending approval'}), 409

    # Create appointment as Pending — queue token is assigned on doctor approval
    db.execute(
        """INSERT INTO appointments
           (patient_id, doctor_id, appointment_date, time_slot, status, symptoms)
           VALUES (?,?,?,?,?,?)""",
        (pid, doc_id, date, time_slot, 'Pending', symptoms)
    )
    appt_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Notify the doctor
    doctor_info = db.execute(
        "SELECT u.name, d.user_id FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?",
        (doc_id,)
    ).fetchone()
    doc_name    = doctor_info['name']    if doctor_info else 'Doctor'
    doc_user_id = doctor_info['user_id'] if doctor_info else None

    patient_info = db.execute(
        "SELECT u.name FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
        (pid,)
    ).fetchone()
    patient_name = patient_info['name'] if patient_info else 'Patient'

    if doc_user_id:
        db.execute(
            "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
            (doc_user_id,
             'New Appointment Request',
             f'{patient_name} has requested an appointment on {date} at {time_slot}. '
             f'Symptoms: {symptoms[:100]}{"…" if len(symptoms) > 100 else ""}',
             'info')
        )

    # Notify patient their request is pending
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (session['user_id'],
         'Appointment Request Sent',
         f'Your appointment request with {doc_name} on {date} at {time_slot} '
         f'is awaiting doctor approval.',
         'info')
    )
    db.commit()
    return jsonify({
        'message':        'Appointment request sent. Awaiting doctor approval.',
        'appointment_id': appt_id,
        'status':         'Pending'
    }), 201


@appointment_bp.route('/<int:appt_id>/cancel', methods=['PUT'])
@role_required('patient')
def cancel_appointment(appt_id):
    db  = get_db()
    pid = session.get('profile_id')

    if not pid:
        return jsonify({'error': 'Patient profile not found in session. Please log out and log in again.'}), 400

    try:
        row = db.execute(
            "SELECT * FROM appointments WHERE id=? AND patient_id=?",
            (appt_id, pid)
        ).fetchone()
        if not row:
            return jsonify({'error': 'Appointment not found or does not belong to your account.'}), 404
        if row['status'] in ('Completed', 'Cancelled'):
            return jsonify({'error': f'Cannot cancel a {row["status"]} appointment'}), 400

        db.execute("UPDATE appointments SET status='Cancelled' WHERE id=?", (appt_id,))
        db.execute("UPDATE queue_tokens SET status='Skipped' WHERE appointment_id=?", (appt_id,))

        # Fetch doctor's user_id and patient name to send cancellation notification to doctor
        doctor_info = db.execute(
            "SELECT d.user_id FROM doctors d WHERE d.id=?",
            (row['doctor_id'],)
        ).fetchone()
        patient_info = db.execute(
            "SELECT u.name FROM patients p JOIN users u ON u.id=p.user_id WHERE p.id=?",
            (pid,)
        ).fetchone()
        patient_name = patient_info['name'] if patient_info else 'Patient'

        # Notify patient
        db.execute(
            "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
            (session['user_id'], 'Appointment Cancelled',
             f'Your appointment on {row["appointment_date"]} at {row["time_slot"]} has been cancelled.',
             'info')
        )

        # Notify assigned doctor
        if doctor_info and doctor_info['user_id']:
            db.execute(
                "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
                (doctor_info['user_id'], 'Appointment Cancelled by Patient',
                 f'{patient_name} has cancelled their appointment scheduled for {row["appointment_date"]} at {row["time_slot"]}.',
                 'alert')
            )

        db.commit()
        return jsonify({'message': 'Appointment cancelled'})

    except Exception as e:
        db.rollback()
        return jsonify({'error': f'Failed to cancel appointment: {str(e)}'}), 500



@appointment_bp.route('/<int:appt_id>/reschedule', methods=['PUT'])
@role_required('patient')
def reschedule_appointment(appt_id):
    """Move an existing appointment to a new date/time with the same doctor."""
    data     = request.json or {}
    new_date = data.get('date')
    new_slot = data.get('time_slot')
    if not new_date or not new_slot:
        return jsonify({'error': 'date and time_slot are required'}), 400
    if not is_valid_date(new_date):
        return jsonify({'error': 'date must be a valid date in YYYY-MM-DD format'}), 400

    db  = get_db()
    pid = session.get('profile_id')

    row = db.execute(
        "SELECT * FROM appointments WHERE id=? AND patient_id=?",
        (appt_id, pid)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Appointment not found'}), 404
    if row['status'] in ('Completed', 'Cancelled', 'No-Show'):
        return jsonify({'error': f'Cannot reschedule a {row["status"]} appointment'}), 400

    if is_past_slot(new_date, new_slot):
        return jsonify({'error': 'Cannot reschedule to a time that has already passed'}), 400

    doctor_id = row['doctor_id']

    # Make sure the doctor actually works that day, and at that time.
    day_name = datetime.strptime(new_date, '%Y-%m-%d').strftime('%A')
    sched = db.execute(
        "SELECT * FROM doctor_schedules WHERE doctor_id=? AND day_of_week=?",
        (doctor_id, day_name)
    ).fetchone()
    if not sched:
        # Return the doctor's available days to help the patient pick correctly
        available_days = db.execute(
            "SELECT day_of_week FROM doctor_schedules WHERE doctor_id=? ORDER BY id",
            (doctor_id,)
        ).fetchall()
        days_str = ', '.join(r['day_of_week'] for r in available_days) if available_days else 'None'
        return jsonify({
            'error': f'Doctor is not available on {day_name}. '
                     f'Available days: {days_str}.'
        }), 400

    valid_slots = get_time_slots(sched['start_time'], sched['end_time'],
                                  sched['slot_duration'])
    if new_slot not in valid_slots:
        return jsonify({'error': 'Selected time is not a valid slot for this doctor'}), 400

    # Make sure nobody else already holds that slot (this appointment's own
    # current slot doesn't count as a conflict with itself).
    conflict = db.execute(
        """SELECT id FROM appointments WHERE doctor_id=? AND appointment_date=?
           AND time_slot=? AND status NOT IN ('Cancelled','No-Show') AND id != ?""",
        (doctor_id, new_date, new_slot, appt_id)
    ).fetchone()
    if conflict:
        return jsonify({'error': 'This slot is already booked'}), 409

    old_date, old_slot = row['appointment_date'], row['time_slot']

    db.execute(
        "UPDATE appointments SET appointment_date=?, time_slot=? WHERE id=?",
        (new_date, new_slot, appt_id)
    )

    # Recompute queue position/token for the new date (same logic as booking).
    position = db.execute(
        """SELECT COUNT(*) as c FROM appointments
           WHERE doctor_id=? AND appointment_date=? AND status NOT IN ('Cancelled','No-Show')""",
        (doctor_id, new_date)
    ).fetchone()['c']
    token    = generate_token_for_date(doctor_id, new_date, position)
    est_wait = (position - 1) * 15

    # Only update queue token if one already exists (Pending appointments have none yet)
    token_row = db.execute(
        "SELECT id FROM queue_tokens WHERE appointment_id=?", (appt_id,)
    ).fetchone()
    if token_row:
        db.execute(
            """UPDATE queue_tokens
               SET token_number=?, queue_position=?, estimated_wait=?, status='Waiting'
               WHERE appointment_id=?""",
            (token, position, est_wait, appt_id)
        )
    # If no token yet (appointment was still Pending), token info is returned in
    # the response but not persisted — it will be assigned when the doctor accepts.

    doctor_info = db.execute(
        "SELECT u.name FROM doctors d JOIN users u ON u.id=d.user_id WHERE d.id=?",
        (doctor_id,)
    ).fetchone()
    doc_name = doctor_info['name'] if doctor_info else 'Doctor'
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (session['user_id'], 'Appointment Rescheduled',
         f'Your appointment with {doc_name} has been moved from {old_date} at {old_slot} '
         f'to {new_date} at {new_slot}. New token: {token}', 'info')
    )

    db.commit()
    return jsonify({
        'message':                 'Appointment rescheduled successfully',
        'appointment_id':          appt_id,
        'date':                    new_date,
        'time_slot':               new_slot,
        'queue_token':             token,
        'queue_position':          position,
        'estimated_wait_minutes':  est_wait
    })


@appointment_bp.route('/<int:appt_id>', methods=['GET'])
@login_required
def get_appointment(appt_id):
    db  = get_db()
    row = db.execute(
        """SELECT a.*, u_d.name as doctor_name, dep.name as department,
                  u_p.name as patient_name, qt.token_number,
                  qt.queue_position, qt.estimated_wait, qt.status as queue_status
           FROM appointments a
           JOIN doctors d ON d.id=a.doctor_id
           JOIN users u_d ON u_d.id=d.user_id
           JOIN patients p ON p.id=a.patient_id
           JOIN users u_p ON u_p.id=p.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           LEFT JOIN queue_tokens qt ON qt.appointment_id=a.id
           WHERE a.id=?""",
        (appt_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404

    # Only the owning patient, the assigned doctor, or an admin may view it.
    role        = session.get('role')
    profile_id  = session.get('profile_id')
    is_owner    = (role == 'patient' and row['patient_id'] == profile_id) or \
                  (role == 'doctor'  and row['doctor_id']  == profile_id)
    if not (is_owner or role == 'admin'):
        return jsonify({'error': 'Permission denied'}), 403

    return jsonify(row_to_dict(row))


@appointment_bp.route('/<int:appt_id>/review', methods=['GET'])
@login_required
def get_review(appt_id):
    """Fetch the consultation review for an appointment.
    Accessible by the owning patient, the assigned doctor, or admin."""
    db   = get_db()
    role = session.get('role')
    pid  = session.get('profile_id')

    # First verify the requester has access to this appointment
    appt = db.execute(
        "SELECT patient_id, doctor_id FROM appointments WHERE id=?", (appt_id,)
    ).fetchone()
    if not appt:
        return jsonify({'error': 'Appointment not found'}), 404

    is_owner = (role == 'patient' and appt['patient_id'] == pid) or \
               (role == 'doctor'  and appt['doctor_id']  == pid)
    if not (is_owner or role == 'admin'):
        return jsonify({'error': 'Permission denied'}), 403

    review = db.execute(
        """SELECT r.*, u.name as doctor_name, u2.name as patient_name
           FROM appointment_reviews r
           JOIN doctors d ON d.id=r.doctor_id
           JOIN users u   ON u.id=d.user_id
           JOIN patients p ON p.id=r.patient_id
           JOIN users u2  ON u2.id=p.user_id
           WHERE r.appointment_id=?""",
        (appt_id,)
    ).fetchone()

    if not review:
        return jsonify({'review': None}), 200

    return jsonify({'review': row_to_dict(review)})
