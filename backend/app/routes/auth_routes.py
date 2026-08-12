from flask import Blueprint, request, jsonify, session, current_app
from ..database.db import get_db
from ..utils.security import hash_password, verify_password, validate_strong_password
from ..utils.helpers import row_to_dict
from ..services.email_service import (
    generate_otp, send_otp_email, send_reset_otp_email, store_otp, verify_otp
)

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')



def _is_allowed_email(email: str) -> tuple[bool, str]:
    """Check email against ALLOWED_EMAIL_DOMAINS config.
    Returns (allowed: bool, error_message: str).
    If ALLOWED_EMAIL_DOMAINS is empty, any domain is accepted.
    """
    raw = current_app.config.get('ALLOWED_EMAIL_DOMAINS', '').strip()
    if not raw:
        return True, ''
    allowed = [d.strip().lower() for d in raw.split(',') if d.strip()]
    domain = email.split('@')[-1].lower() if '@' in email else ''
    if domain in allowed:
        return True, ''
    if len(allowed) == 1:
        return False, f'Only @{allowed[0]} email addresses are accepted for registration.'
    return False, f'Only these email domains are accepted: {", ".join("@" + d for d in allowed)}'


# ── Step 1: Send OTP ──────────────────────────────────────────────────────────
@auth_bp.route('/send-otp', methods=['POST'])
def send_otp():
    """
    Send a 6-digit OTP to the given email before registration.
    Validates that the email is not already registered.
    """
    data  = request.json or {}
    email = data.get('email', '').strip().lower()
    name  = data.get('name', '').strip()

    if not email:
        return jsonify({'error': 'Email is required'}), 400

    allowed, domain_err = _is_allowed_email(email)
    if not allowed:
        return jsonify({'error': domain_err}), 400

    db = get_db()
    if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
        return jsonify({'error': 'Email already registered'}), 409

    otp = generate_otp()
    store_otp(db, email, otp)

    sent = send_otp_email(email, otp, name)
    if not sent:
        return jsonify({'error': 'Failed to send OTP email. Please try again.'}), 500

    return jsonify({'message': 'OTP sent to your email address. It is valid for 10 minutes.'}), 200


# ── Step 2: Verify OTP + Complete Registration ────────────────────────────────
@auth_bp.route('/register', methods=['POST'])
def register():
    """
    Verify OTP, then create the user account.
    - Patients: approved immediately (is_approved=1), can log in right away.
    - Doctors:  pending admin approval (is_approved=0).
    """
    data  = request.json or {}
    name  = data.get('name', '').strip()
    email = data.get('email', '').strip().lower()
    pwd   = data.get('password', '')
    role  = data.get('role', 'patient')
    phone = data.get('phone', '').strip()
    otp   = data.get('otp', '').strip()

    if not all([name, email, pwd, otp]):
        return jsonify({'error': 'Name, email, password and OTP are required'}), 400

    allowed, domain_err = _is_allowed_email(email)
    if not allowed:
        return jsonify({'error': domain_err}), 400

    if role not in ('patient', 'doctor'):
        role = 'patient'

    db = get_db()

    # Double-check email uniqueness
    if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
        return jsonify({'error': 'Email already registered'}), 409

    # Verify OTP
    ok, err = verify_otp(db, email, otp)
    if not ok:
        return jsonify({'error': err}), 400

    # Validate strong password
    is_valid_pwd, pwd_err = validate_strong_password(pwd)
    if not is_valid_pwd:
        return jsonify({'error': pwd_err}), 400

    hashed = hash_password(pwd)

    # Patients are auto-approved; doctors need admin review
    approval = 1 if role == 'patient' else 0

    db.execute(
        "INSERT INTO users (name, email, password, role, phone, is_approved) VALUES (?,?,?,?,?,?)",
        (name, email, hashed, role, phone, approval)
    )
    db.commit()
    user_id = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()['id']

    # Create role-specific profile record
    if role == 'patient':
        age = data.get('age')
        db.execute(
            "INSERT INTO patients (user_id, name, age, blood_group, address) VALUES (?,?,?,?,?)",
            (user_id, name, age, data.get('blood_group'), data.get('address'))
        )
    elif role == 'doctor':
        dept_id  = data.get('department_id', 1)
        spec     = data.get('specialization', 'General')
        hospital = data.get('hospital_name', '')
        db.execute(
            "INSERT INTO doctors (user_id, name, specialization, department_id, hospital_name, is_available) VALUES (?,?,?,?,?,0)",
            (user_id, name, spec, dept_id, hospital)
        )

    # Notify admin only for doctor registrations
    if role == 'doctor':
        admin = db.execute("SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone()
        if admin:
            db.execute(
                "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
                (admin['id'],
                 'New Doctor Registration Pending Approval',
                 f'Dr. {name} has registered and is awaiting credential verification.',
                 'info')
            )

    db.commit()

    if role == 'patient':
        return jsonify({
            'message': 'Registration successful! Your account is ready. You can now log in.',
            'user_id': user_id,
            'status':  'approved',
            'role':    'patient'
        }), 201
    else:
        return jsonify({
            'message': 'Registration submitted. Your doctor account is pending admin approval. '
                       'You will be notified once approved.',
            'user_id': user_id,
            'status':  'pending',
            'role':    'doctor'
        }), 201


# ── Login ─────────────────────────────────────────────────────────────────────
@auth_bp.route('/login', methods=['POST'])
def login():
    data  = request.json or {}
    email = data.get('email', '').strip().lower()
    pwd   = data.get('password', '')

    if not email or not pwd:
        return jsonify({'error': 'Email and password required'}), 400

    db   = get_db()
    user = row_to_dict(
        db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    )
    if not user or not verify_password(pwd, user['password']):
        return jsonify({'error': 'Invalid email or password'}), 401

    # Admins are always allowed; patients are auto-approved; only doctors can be pending/rejected
    if user['role'] not in ('admin', 'patient'):
        status = user.get('is_approved', 0)
        if status == 0:
            return jsonify({
                'error': 'Your doctor account is pending admin approval. '
                         'Please wait for an administrator to verify your credentials.'
            }), 403
        if status == 2:
            return jsonify({
                'error': 'Your registration has been rejected. '
                         'Please contact the administrator for more information.'
            }), 403

    # Fetch role-specific profile id
    profile_id = None
    if user['role'] == 'patient':
        row = db.execute("SELECT id FROM patients WHERE user_id=?", (user['id'],)).fetchone()
        profile_id = row['id'] if row else None
    elif user['role'] == 'doctor':
        row = db.execute("SELECT id FROM doctors WHERE user_id=?", (user['id'],)).fetchone()
        profile_id = row['id'] if row else None

    session.clear()
    session['user_id']    = user['id']
    session['user_name']  = user['name']
    session['role']       = user['role']
    session['email']      = user['email']
    session['profile_id'] = profile_id

    return jsonify({
        'message':    'Login successful',
        'user_id':    user['id'],
        'name':       user['name'],
        'role':       user['role'],
        'profile_id': profile_id
    })


@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out successfully'})


@auth_bp.route('/me', methods=['GET'])
def me():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    return jsonify({
        'user_id':    session['user_id'],
        'name':       session['user_name'],
        'role':       session['role'],
        'email':      session['email'],
        'profile_id': session.get('profile_id')
    })


@auth_bp.route('/upload-certification-pending', methods=['POST'])
def upload_certification_pending():
    """
    Upload certification PDF for a pending (not-yet-approved) doctor.
    No session required — authenticates via email + password in the multipart form.
    Called automatically after registration, before admin approval.
    """
    import os
    from datetime import datetime as _dt
    from werkzeug.utils import secure_filename

    email    = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '').strip()

    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400

    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    f = request.files['file']
    if not f or f.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else ''
    if ext != 'pdf':
        return jsonify({'error': 'Only PDF files are accepted'}), 400

    data = f.read()
    if len(data) > 10 * 1024 * 1024:
        return jsonify({'error': 'File too large. Max 10 MB.'}), 400
    f.seek(0)

    db = get_db()

    # Verify credentials — allow pending doctors (is_approved=0)
    from ..utils.security import verify_password as _vp
    user = db.execute(
        "SELECT id, password, role FROM users WHERE email=?", (email,)
    ).fetchone()
    if not user or not _vp(password, user['password']):
        return jsonify({'error': 'Invalid email or password'}), 401
    if user['role'] != 'doctor':
        return jsonify({'error': 'Only doctor accounts can upload certification'}), 403

    # Get the doctor row (works even while is_approved=0)
    doc = db.execute(
        "SELECT id, certification_pdf FROM doctors WHERE user_id=?", (user['id'],)
    ).fetchone()
    if not doc:
        return jsonify({'error': 'Doctor profile not found'}), 404

    did = doc['id']

    # Remove old file if any
    cert_dir = os.path.abspath(os.path.join(
        os.path.dirname(__file__), '..', '..', '..', 'backend', 'uploads', 'certifications'
    ))
    os.makedirs(cert_dir, exist_ok=True)

    if doc['certification_pdf']:
        old = os.path.join(cert_dir, doc['certification_pdf'])
        if os.path.isfile(old):
            os.remove(old)

    filename = f"cert_{did}_{_dt.now().strftime('%Y%m%d%H%M%S')}.pdf"
    f.save(os.path.join(cert_dir, filename))

    db.execute(
        "UPDATE doctors SET certification_pdf=? WHERE id=?", (filename, did)
    )
    db.commit()

    return jsonify({'message': 'Certification uploaded successfully.', 'filename': filename}), 201


# ── Step 1: Forgot Password - Send OTP ───────────────────────────────────────
@auth_bp.route('/forgot-password/send-otp', methods=['POST'])
def forgot_password_send_otp():
    """
    Send a 6-digit OTP to user for password reset.
    Validates that the email is registered in the database.
    """
    data  = request.json or {}
    email = data.get('email', '').strip().lower()

    if not email:
        return jsonify({'error': 'Email address is required'}), 400

    db = get_db()
    user = db.execute("SELECT id, name FROM users WHERE email=?", (email,)).fetchone()
    if not user:
        return jsonify({'error': 'No user account found with this email address.'}), 404

    otp = generate_otp()
    store_otp(db, email, otp)

    sent = send_reset_otp_email(email, otp, user['name'])
    if not sent:
        return jsonify({'error': 'Failed to send reset email. Please try again.'}), 500

    return jsonify({'message': 'Password reset OTP code sent to your email address.'}), 200


# ── Step 2: Forgot Password - Verify OTP & Reset Password ────────────────────
@auth_bp.route('/forgot-password/reset', methods=['POST'])
def forgot_password_reset():
    """
    Verify OTP code and reset user password.
    Enforces strong password rules.
    """
    data     = request.json or {}
    email    = data.get('email', '').strip().lower()
    otp      = data.get('otp', '').strip()
    new_pass = data.get('new_password', '')

    if not email or not otp or not new_pass:
        return jsonify({'error': 'Email, OTP code, and new password are required'}), 400

    db = get_db()
    user = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    if not user:
        return jsonify({'error': 'Account not found'}), 404

    # Enforce strong password policy
    is_valid, pwd_err = validate_strong_password(new_pass)
    if not is_valid:
        return jsonify({'error': pwd_err}), 400

    # Verify OTP
    ok, err = verify_otp(db, email, otp)
    if not ok:
        return jsonify({'error': err}), 400

    hashed = hash_password(new_pass)
    db.execute("UPDATE users SET password=? WHERE id=?", (hashed, user['id']))
    db.commit()

    return jsonify({'message': 'Password reset successfully! You can now log in with your new password.'}), 200

