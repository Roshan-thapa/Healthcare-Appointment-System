from flask import Blueprint, request, jsonify
from ..database.db import get_db
from ..utils.security import role_required
from ..utils.helpers import rows_to_dict, row_to_dict
from werkzeug.security import generate_password_hash

admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')


@admin_bp.route('/dashboard-stats', methods=['GET'])
@role_required('admin')
def dashboard_stats():
    db = get_db()
    total_patients = db.execute("SELECT COUNT(*) as c FROM patients").fetchone()['c']
    total_doctors  = db.execute("SELECT COUNT(*) as c FROM doctors").fetchone()['c']
    total_appts    = db.execute("SELECT COUNT(*) as c FROM appointments").fetchone()['c']
    today_appts    = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE appointment_date=date('now')"
    ).fetchone()['c']
    pending = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE status='Booked'"
    ).fetchone()['c']
    completed = db.execute(
        "SELECT COUNT(*) as c FROM appointments WHERE status='Completed'"
    ).fetchone()['c']
    pending_registrations = db.execute(
        "SELECT COUNT(*) as c FROM users WHERE is_approved=0 AND role='doctor'"
    ).fetchone()['c']
    return jsonify({
        'total_patients':       total_patients,
        'total_doctors':        total_doctors,
        'total_appointments':   total_appts,
        'today_appointments':   today_appts,
        'pending':              pending,
        'completed':            completed,
        'pending_registrations': pending_registrations
    })


@admin_bp.route('/doctors', methods=['GET'])
@role_required('admin')
def list_all_doctors():
    db = get_db()
    rows = db.execute(
        """SELECT d.id, u.name, u.email, u.phone, d.specialization,
                  d.fee, d.experience_yrs, d.is_available, u.is_approved,
                  d.hospital_name, dep.name as department, dep.name as department_name
           FROM doctors d JOIN users u ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           ORDER BY u.name"""
    ).fetchall()
    return jsonify(rows_to_dict(rows))



@admin_bp.route('/doctors/<int:doc_id>/detail', methods=['GET'])
@role_required('admin')
def doctor_detail(doc_id):
    """Full profile + appointment history + stats for a doctor."""
    db = get_db()
    profile = db.execute(
        """SELECT d.id, u.name, u.email, u.phone, d.specialization,
                  d.fee, d.experience_yrs, d.is_available,
                  d.hospital_name, d.max_daily_slots,
                  d.certification_pdf,
                  CASE WHEN d.certification_pdf IS NOT NULL AND d.certification_pdf != ''
                       THEN 1 ELSE 0 END as has_certification,
                  dep.name as department, u.created_at, u.is_approved
           FROM doctors d
           JOIN users u ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE d.id=?""",
        (doc_id,)
    ).fetchone()
    if not profile:
        return jsonify({'error': 'Doctor not found'}), 404

    appointments = db.execute(
        """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                  a.symptoms, a.notes,
                  u.name as patient_name, p.age, p.blood_group,
                  r.diagnosis, r.prescription
           FROM appointments a
           JOIN patients p ON p.id=a.patient_id
           JOIN users u    ON u.id=p.user_id
           LEFT JOIN appointment_reviews r ON r.appointment_id=a.id
           WHERE a.doctor_id=?
           ORDER BY a.appointment_date DESC""",
        (doc_id,)
    ).fetchall()

    stats = db.execute(
        """SELECT
             COUNT(*) as total_appointments,
             SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) as completed,
             SUM(CASE WHEN status='Cancelled' THEN 1 ELSE 0 END) as cancelled,
             SUM(CASE WHEN status IN ('Booked','Confirmed','Pending') THEN 1 ELSE 0 END) as upcoming,
             COUNT(DISTINCT patient_id) as unique_patients
           FROM appointments WHERE doctor_id=?""",
        (doc_id,)
    ).fetchone()

    schedules = db.execute(
        "SELECT day_of_week, start_time, end_time, slot_duration FROM doctor_schedules WHERE doctor_id=? ORDER BY day_of_week",
        (doc_id,)
    ).fetchall()

    return jsonify({
        'profile':      row_to_dict(profile),
        'appointments': rows_to_dict(appointments),
        'stats':        row_to_dict(stats),
        'schedules':    rows_to_dict(schedules)
    })


@admin_bp.route('/doctors', methods=['POST'])
@role_required('admin')
def add_doctor():
    data = request.json or {}
    required = ('name', 'email', 'password', 'specialization', 'department_id', 'hospital_name')
    if not all(data.get(k) for k in required):
        return jsonify({'error': 'Missing required fields: name, email, password, specialization, department_id, hospital_name'}), 400

    email = data['email'].strip().lower()
    if '@' not in email or '.' not in email.split('@')[-1]:
        return jsonify({'error': 'Invalid email address format'}), 400

    password = data['password']
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    db = get_db()
    if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
        return jsonify({'error': 'Email already exists'}), 409

    db.execute(
        "INSERT INTO users (name, email, password, role, phone, is_approved) VALUES (?,?,?,?,?,1)",
        (data['name'].strip(), email, generate_password_hash(password),
         'doctor', data.get('phone', '').strip())
    )

    uid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """INSERT INTO doctors (user_id, name, specialization, department_id, fee, experience_yrs, hospital_name)
           VALUES (?,?,?,?,?,?,?)""",
        (uid, data['name'].strip(), data['specialization'], data['department_id'],
         data.get('fee', 500), data.get('experience_yrs', 0),
         data.get('hospital_name', ''))
    )
    db.commit()
    return jsonify({'message': 'Doctor added successfully'}), 201


@admin_bp.route('/doctors/<int:doc_id>', methods=['PUT'])
@role_required('admin')
def update_doctor(doc_id):
    data = request.json or {}
    db   = get_db()
    # COALESCE keeps each column's existing value when a field isn't
    # included in the request, instead of overwriting it with NULL
    # (which would crash on NOT NULL columns like specialization).
    db.execute(
        """UPDATE doctors SET
               name=COALESCE(?, name),
               specialization=COALESCE(?, specialization),
               department_id=COALESCE(?, department_id),
               fee=COALESCE(?, fee),
               experience_yrs=COALESCE(?, experience_yrs),
               is_available=COALESCE(?, is_available),
               hospital_name=COALESCE(?, hospital_name)
           WHERE id=?""",
        (data.get('name'), data.get('specialization'), data.get('department_id'),
         data.get('fee'), data.get('experience_yrs'),
         data.get('is_available'), data.get('hospital_name'), doc_id)
    )
    db.commit()
    return jsonify({'message': 'Doctor updated'})


@admin_bp.route('/doctors/<int:doc_id>', methods=['DELETE'])
@role_required('admin')
def delete_doctor(doc_id):
    db  = get_db()
    row = db.execute("SELECT user_id FROM doctors WHERE id=?", (doc_id,)).fetchone()
    if not row:
        return jsonify({'error': 'Doctor not found'}), 404
    db.execute("DELETE FROM users WHERE id=?", (row['user_id'],))
    db.commit()
    return jsonify({'message': 'Doctor removed'})


@admin_bp.route('/patients', methods=['GET'])
@role_required('admin')
def list_all_patients():
    db = get_db()
    rows = db.execute(
        """SELECT p.id, u.name, u.email, u.phone, p.age, p.blood_group, p.address, u.created_at
           FROM patients p JOIN users u ON u.id=p.user_id ORDER BY u.name"""
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@admin_bp.route('/patients/<int:patient_id>/detail', methods=['GET'])
@role_required('admin')
def patient_detail(patient_id):
    """Full profile + appointment history + stats for a patient."""
    db = get_db()
    profile = db.execute(
        """SELECT p.id, u.name, u.email, u.phone, p.age, p.blood_group,
                  p.address, p.emergency_contact, p.medical_history, u.created_at
           FROM patients p JOIN users u ON u.id=p.user_id
           WHERE p.id=?""",
        (patient_id,)
    ).fetchone()
    if not profile:
        return jsonify({'error': 'Patient not found'}), 404

    appointments = db.execute(
        """SELECT a.id, a.appointment_date, a.time_slot, a.status, a.symptoms, a.notes,
                  u.name as doctor_name, dep.name as department,
                  r.diagnosis, r.prescription, r.follow_up_date
           FROM appointments a
           JOIN doctors d  ON d.id=a.doctor_id
           JOIN users u    ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           LEFT JOIN appointment_reviews r ON r.appointment_id=a.id
           WHERE a.patient_id=?
           ORDER BY a.appointment_date DESC""",
        (patient_id,)
    ).fetchall()

    stats = db.execute(
        """SELECT
             COUNT(*) as total,
             SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) as completed,
             SUM(CASE WHEN status='Cancelled' THEN 1 ELSE 0 END) as cancelled,
             SUM(CASE WHEN status IN ('Booked','Confirmed','Pending') THEN 1 ELSE 0 END) as upcoming
           FROM appointments WHERE patient_id=?""",
        (patient_id,)
    ).fetchone()

    return jsonify({
        'profile':      row_to_dict(profile),
        'appointments': rows_to_dict(appointments),
        'stats':        row_to_dict(stats)
    })


@admin_bp.route('/patients/<int:patient_id>', methods=['DELETE'])
@role_required('admin')
def delete_patient(patient_id):
    db  = get_db()
    row = db.execute("SELECT user_id FROM patients WHERE id=?", (patient_id,)).fetchone()
    if not row:
        return jsonify({'error': 'Patient not found'}), 404
    # Deleting the users row cascades through patients → appointments →
    # queue_tokens and notifications, as defined in the schema.
    db.execute("DELETE FROM users WHERE id=?", (row['user_id'],))
    db.commit()
    return jsonify({'message': 'Patient removed successfully'})


@admin_bp.route('/appointments', methods=['GET'])
@role_required('admin')
def all_appointments():
    db     = get_db()
    date   = request.args.get('date')
    status = request.args.get('status')
    sql    = """SELECT a.id, a.appointment_date, a.time_slot, a.status,
                       u_p.name as patient_name, u_d.name as doctor_name,
                       dep.name as department, qt.token_number
                FROM appointments a
                JOIN patients p ON p.id=a.patient_id
                JOIN users u_p ON u_p.id=p.user_id
                JOIN doctors d ON d.id=a.doctor_id
                JOIN users u_d ON u_d.id=d.user_id
                LEFT JOIN departments dep ON dep.id=d.department_id
                LEFT JOIN queue_tokens qt ON qt.appointment_id=a.id
                WHERE 1=1"""
    args = []
    if date:
        sql += " AND a.appointment_date=?"; args.append(date)
    if status:
        sql += " AND a.status=?"; args.append(status)
    sql += " ORDER BY a.appointment_date DESC, a.time_slot"
    return jsonify(rows_to_dict(db.execute(sql, args).fetchall()))


@admin_bp.route('/departments', methods=['GET'])
@role_required('admin')
def list_departments():
    db = get_db()
    rows = db.execute(
        """SELECT dep.*, COUNT(d.id) as doctor_count
           FROM departments dep
           LEFT JOIN doctors d ON d.department_id=dep.id
           GROUP BY dep.id
           ORDER BY dep.name"""
    ).fetchall()
    return jsonify(rows_to_dict(rows))



@admin_bp.route('/departments', methods=['POST'])
@role_required('admin')
def add_department():
    data = request.json or {}
    name = data.get('name')
    if not name or not str(name).strip():
        return jsonify({'error': 'name is required'}), 400
    db   = get_db()
    db.execute("INSERT INTO departments (name, description) VALUES (?,?)",
               (name, data.get('description', '')))
    db.commit()
    return jsonify({'message': 'Department added'}), 201


@admin_bp.route('/analytics', methods=['GET'])
@role_required('admin')
def analytics():
    db = get_db()
    by_dept = db.execute(
        """SELECT dep.name as department, COUNT(*) as count
           FROM appointments a JOIN doctors d ON d.id=a.doctor_id
           LEFT JOIN departments dep ON dep.id=d.department_id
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
    return jsonify({
        'by_department': rows_to_dict(by_dept),
        'by_status':     rows_to_dict(by_status),
        'by_date':       rows_to_dict(by_date)
    })

@admin_bp.route('/pending-registrations', methods=['GET'])
@role_required('admin')
def pending_registrations():
    """List all accounts awaiting admin approval."""
    db = get_db()
    rows = db.execute(
        """SELECT u.id, u.name, u.email, u.role, u.phone, u.created_at,
                  d.id as doctor_id, d.specialization, d.hospital_name,
                  d.certification_pdf,
                  CASE WHEN d.certification_pdf IS NOT NULL AND d.certification_pdf != ''
                       THEN 1 ELSE 0 END as has_certification,
                  dep.name as department
           FROM users u
           LEFT JOIN doctors  d   ON d.user_id=u.id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE u.is_approved=0 AND u.role='doctor'
           ORDER BY u.created_at DESC"""
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@admin_bp.route('/approve-user/<int:user_id>', methods=['PUT'])
@role_required('admin')
def approve_user(user_id):
    """Approve a pending registration."""
    db  = get_db()
    row = db.execute(
        "SELECT * FROM users WHERE id=? AND is_approved=0", (user_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Pending user not found'}), 404

    db.execute("UPDATE users SET is_approved=1 WHERE id=?", (user_id,))
    # If doctor, mark them as available
    db.execute("UPDATE doctors SET is_available=1 WHERE user_id=?", (user_id,))
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (user_id,
         'Account Approved',
         'Your account has been approved by the administrator. You can now log in.',
         'success')
    )
    db.commit()
    return jsonify({'message': f'{row["name"]} has been approved'})


@admin_bp.route('/reject-user/<int:user_id>', methods=['PUT'])
@role_required('admin')
def reject_user(user_id):
    """Reject a pending registration."""
    db   = get_db()
    data = request.json or {}
    row  = db.execute(
        "SELECT * FROM users WHERE id=? AND is_approved=0", (user_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Pending user not found'}), 404

    reason = (data.get('reason') or '').strip() or 'No reason provided'
    db.execute("UPDATE users SET is_approved=2 WHERE id=?", (user_id,))
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (user_id,
         'Account Registration Rejected',
         f'Your registration has been rejected. Reason: {reason}. '
         f'Please contact the administrator for assistance.',
         'info')
    )
    db.commit()
    return jsonify({'message': f'{row["name"]}\'s registration has been rejected'})


@admin_bp.route('/doctors/<int:doc_id>/certification', methods=['GET'])
@role_required('admin')
def view_certification(doc_id):
    """Serve the certification PDF for a doctor (admin only)."""
    import os
    from flask import send_file, current_app

    db  = get_db()
    row = db.execute(
        "SELECT certification_pdf FROM doctors WHERE id=?", (doc_id,)
    ).fetchone()

    if not row or not row['certification_pdf']:
        return jsonify({'error': 'No certification document uploaded for this doctor.'}), 404

    # Resolve the certifications folder the same way doctor_routes does
    root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', '..')
    )
    cert_path = os.path.join(root, 'backend', 'uploads', 'certifications',
                              row['certification_pdf'])

    if not os.path.isfile(cert_path):
        return jsonify({'error': 'Certification file not found on server.'}), 404

    return send_file(
        cert_path,
        mimetype='application/pdf',
        as_attachment=False,          # open inline in browser
        download_name=f"certification_dr_{doc_id}.pdf"
    )


# ── Database Viewer ────────────────────────────────────────────────────────────

@admin_bp.route('/db-view/tables', methods=['GET'])
@role_required('admin')
def db_view_tables():
    """Return list of viewable table names."""
    return jsonify(['users', 'patients', 'doctors', 'departments',
                    'appointments', 'queue_tokens', 'appointment_reviews',
                    'notifications', 'doctor_schedules'])


@admin_bp.route('/db-view/<string:table_name>', methods=['GET'])
@role_required('admin')
def db_view_table(table_name):
    """
    Return rows for a table with all FK numeric IDs resolved to human-readable names.
    Supports ?page=1&per_page=50&search=<text>
    """
    ALLOWED = {
        'users', 'patients', 'doctors', 'departments',
        'appointments', 'queue_tokens', 'appointment_reviews',
        'notifications', 'doctor_schedules'
    }
    if table_name not in ALLOWED:
        return jsonify({'error': 'Table not accessible.'}), 403

    db       = get_db()
    page     = max(1, int(request.args.get('page', 1)))
    per_page = min(100, max(10, int(request.args.get('per_page', 50))))
    search   = (request.args.get('search', '') or '').strip().lower()
    offset   = (page - 1) * per_page

    # ── Table-specific queries that resolve FKs to names ──────────────────────
    QUERIES = {
        'users': """
            SELECT u.id,
                   u.name,
                   u.email,
                   u.phone,
                   u.role,
                   CASE u.is_approved WHEN 1 THEN 'Yes' ELSE 'Pending' END as approved,
                   u.created_at
            FROM users u
            {where}
            ORDER BY u.created_at DESC""",

        'patients': """
            SELECT p.id,
                   u.name        as patient_name,
                   u.email,
                   u.phone,
                   p.age,
                   p.blood_group,
                   p.address,
                   p.emergency_contact,
                   p.medical_history,
                   u.created_at  as registered_at
            FROM patients p
            JOIN users u ON u.id = p.user_id
            {where}
            ORDER BY u.name""",

        'doctors': """
            SELECT d.id,
                   u.name             as doctor_name,
                   u.email,
                   u.phone,
                   d.specialization,
                   dep.name           as department,
                   d.hospital_name,
                   d.fee,
                   d.experience_yrs,
                   CASE WHEN d.certification_pdf IS NOT NULL AND d.certification_pdf != ''
                        THEN 'Yes' ELSE 'No' END as has_certification,
                   CASE u.is_approved WHEN 1 THEN 'Approved' ELSE 'Pending' END as status
            FROM doctors d
            JOIN users u ON u.id = d.user_id
            LEFT JOIN departments dep ON dep.id = d.department_id
            {where}
            ORDER BY u.name""",

        'departments': """
            SELECT dep.id,
                   dep.name,
                   dep.description,
                   COUNT(d.id) as doctor_count
            FROM departments dep
            LEFT JOIN doctors d ON d.department_id = dep.id
            {where_dept}
            GROUP BY dep.id
            ORDER BY dep.name""",

        'appointments': """
            SELECT a.id,
                   a.appointment_date,
                   a.time_slot,
                   u_p.name      as patient_name,
                   u_d.name      as doctor_name,
                   dep.name      as department,
                   a.status,
                   a.symptoms,
                   qt.token_number,
                   a.created_at
            FROM appointments a
            JOIN patients p   ON p.id  = a.patient_id
            JOIN users u_p    ON u_p.id = p.user_id
            JOIN doctors d    ON d.id  = a.doctor_id
            JOIN users u_d    ON u_d.id = d.user_id
            LEFT JOIN departments dep ON dep.id = d.department_id
            LEFT JOIN queue_tokens qt ON qt.appointment_id = a.id
            {where}
            ORDER BY a.appointment_date DESC, a.time_slot""",

        'queue_tokens': """
            SELECT qt.id,
                   qt.token_number,
                   qt.queue_position,
                   qt.estimated_wait,
                   qt.status,
                   a.appointment_date,
                   a.time_slot,
                   u_p.name as patient_name,
                   u_d.name as doctor_name,
                   qt.created_at
            FROM queue_tokens qt
            JOIN appointments a ON a.id = qt.appointment_id
            JOIN patients p     ON p.id = a.patient_id
            JOIN users u_p      ON u_p.id = p.user_id
            JOIN doctors d      ON d.id = a.doctor_id
            JOIN users u_d      ON u_d.id = d.user_id
            {where}
            ORDER BY qt.created_at DESC""",

        'appointment_reviews': """
            SELECT r.id,
                   a.appointment_date,
                   u_p.name  as patient_name,
                   u_d.name  as doctor_name,
                   r.diagnosis,
                   r.prescription,
                   r.follow_up_date,
                   r.follow_up_notes,
                   r.general_notes,
                   r.updated_at
            FROM appointment_reviews r
            JOIN appointments a ON a.id = r.appointment_id
            JOIN patients p     ON p.id = a.patient_id
            JOIN users u_p      ON u_p.id = p.user_id
            JOIN doctors d      ON d.id = a.doctor_id
            JOIN users u_d      ON u_d.id = d.user_id
            {where}
            ORDER BY r.updated_at DESC""",

        'notifications': """
            SELECT n.id,
                   u.name  as recipient_name,
                   u.role  as recipient_role,
                   n.title,
                   n.message,
                   n.type,
                   CASE n.is_read WHEN 1 THEN 'Read' ELSE 'Unread' END as read_status,
                   n.created_at
            FROM notifications n
            JOIN users u ON u.id = n.user_id
            {where}
            ORDER BY n.created_at DESC""",

        'doctor_schedules': """
            SELECT ds.id,
                   u.name       as doctor_name,
                   dep.name     as department,
                   ds.day_of_week,
                   ds.start_time,
                   ds.end_time,
                   ds.slot_duration,
                   CASE ds.is_active WHEN 1 THEN 'Active' ELSE 'Inactive' END as active
            FROM doctor_schedules ds
            JOIN doctors d ON d.id = ds.doctor_id
            JOIN users u   ON u.id = d.user_id
            LEFT JOIN departments dep ON dep.id = d.department_id
            {where}
            ORDER BY u.name, ds.day_of_week""",
    }

    sql_template = QUERIES[table_name]

    # Build WHERE clause for search
    # Search against all text-like columns by using a sub-select trick:
    # wrap the main query and filter on CAST(* AS TEXT) is fragile in SQLite,
    # so instead we build a simple LIKE on the most useful searchable columns.
    SEARCH_COLS = {
        'users':               ['u.name', 'u.email', 'u.role'],
        'patients':            ['u.name', 'u.email', 'p.blood_group'],
        'doctors':             ['u.name', 'u.email', 'd.specialization', 'dep.name'],
        'departments':         ['dep.name', 'dep.description'],
        'appointments':        ['u_p.name', 'u_d.name', 'a.status', 'dep.name'],
        'queue_tokens':        ['u_p.name', 'u_d.name', 'qt.status'],
        'appointment_reviews': ['u_p.name', 'u_d.name', 'r.diagnosis'],
        'notifications':       ['u.name', 'n.title', 'n.message', 'n.type'],
        'doctor_schedules':    ['u.name', 'ds.day_of_week', 'dep.name'],
    }

    where_parts = []
    args = []
    if search:
        cols = SEARCH_COLS.get(table_name, [])
        if cols:
            clause = ' OR '.join(f"LOWER({c}) LIKE ?" for c in cols)
            where_parts.append(f'({clause})')
            args.extend([f'%{search}%'] * len(cols))

    where_str      = ('WHERE ' + ' AND '.join(where_parts)) if where_parts else ''
    where_dept_str = ('WHERE ' + ' AND '.join(where_parts)) if where_parts else ''

    # Departments table uses a different placeholder name in the template
    if table_name == 'departments':
        sql_body = sql_template.replace('{where_dept}', where_dept_str)
    else:
        sql_body = sql_template.replace('{where}', where_str)

    # Count total for pagination
    count_sql = f"SELECT COUNT(*) as n FROM ({sql_body})"
    total = db.execute(count_sql, args + args if table_name == 'departments' and args else args).fetchone()['n']

    # Fetch page
    paged_sql = sql_body + f" LIMIT {per_page} OFFSET {offset}"
    rows = db.execute(paged_sql, args + args if table_name == 'departments' and args else args).fetchall()

    return jsonify({
        'table':    table_name,
        'columns':  list(rows[0].keys()) if rows else [],
        'rows':     rows_to_dict(rows),
        'total':    total,
        'page':     page,
        'per_page': per_page,
        'pages':    max(1, -(-total // per_page)),  # ceiling division
    })
