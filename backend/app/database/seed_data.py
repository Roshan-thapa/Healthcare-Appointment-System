import sqlite3
import os


def seed_database(app):
    """Seed demo data if the database is empty or missing department doctors."""
    db_path = app.config['DATABASE_PATH']
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    c = conn.cursor()

    from werkzeug.security import generate_password_hash

    # ── Departments ──────────────────────────────────────────────────────────
    departments = [
        (1, 'General Physician',  'Primary healthcare and general consultations', 'fa-stethoscope'),
        (2, 'ENT',                'Ear, Nose and Throat specialist care',          'fa-ear-listen'),
        (3, 'Orthopedic',         'Bone, joint and muscle care',                  'fa-bone'),
        (4, 'Cardiology',         'Heart and cardiovascular care',                'fa-heart-pulse'),
        (5, 'Gynecology',         'Women health and reproductive care',           'fa-venus'),
        (6, 'Pediatrics',         'Child healthcare and development',             'fa-baby'),
        (7, 'Dermatology',        'Skin, hair and nail care',                     'fa-hand-dots'),
        (8, 'Dental',             'Oral and dental care',                         'fa-tooth'),
        (9, 'Neurology',          'Brain and nervous system care',                'fa-brain'),
        (10,'Ophthalmology',      'Eye care and vision',                          'fa-eye'),
    ]

    for d_id, d_name, d_desc, d_icon in departments:
        existing = c.execute("SELECT id FROM departments WHERE id=?", (d_id,)).fetchone()
        if not existing:
            c.execute(
                "INSERT INTO departments (id, name, description, icon) VALUES (?,?,?,?)",
                (d_id, d_name, d_desc, d_icon)
            )

    # ── Admin user ───────────────────────────────────────────────────────────
    if c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 0:
        c.execute(
            "INSERT INTO users (name, email, password, role, phone, is_approved) VALUES (?,?,?,?,?,1)",
            ('Admin User', 'admin@healthcare.np',
             generate_password_hash('admin123'), 'admin', '9800000000')
        )

    # ── Demo doctors (at least 2 per department) ──────────────────────────────
    # (name, email, pwd, phone, dept_id, spec, exp_yr, fee, hospital_name)
    doctor_data = [
        # Dept 1: General Physician
        ('Dr. Ramesh Sharma',    'ramesh@healthcare.np',   'ramesh123',  '9801111111', 1,  'MBBS, MD (General Medicine)', 12, 700.0, 'Bir Hospital'),
        ('Dr. Aarav Mehta',      'aarav@healthcare.np',    'aarav123',   '9801111112', 1,  'MBBS, FCPS',                 9,  650.0, 'Teaching Hospital'),
        
        # Dept 2: ENT
        ('Dr. Sita Thapa',       'sita@healthcare.np',     'sita123',    '9802222222', 2,  'MBBS, MS (ENT)',             8,  600.0, 'Teaching Hospital'),
        ('Dr. Pradeep Adhikari', 'pradeep@healthcare.np',  'pradeep123', '9802222223', 2,  'MBBS, DLO (ENT Specialist)', 11, 750.0, 'Patan Hospital'),

        # Dept 3: Orthopedic
        ('Dr. Bikash Poudel',    'bikash@healthcare.np',   'bikash123',  '9803333333', 3,  'MBBS, MS (Ortho Surgery)',   15, 800.0, 'Kathmandu Medical College'),
        ('Dr. Nabina Joshi',     'nabina@healthcare.np',   'nabina123',  '9803333334', 3,  'MBBS, MS (Joint Specialist)',10, 850.0, 'Norvic Hospital'),

        # Dept 4: Cardiology
        ('Dr. Anita Gurung',     'anita@healthcare.np',    'anita123',   '9804444444', 4,  'MBBS, DM (Cardiology)',      10, 900.0, 'Shahid Gangalal Hospital'),
        ('Dr. Roshan Subedi',    'roshan@healthcare.np',   'roshan123',  '9804444445', 4,  'MBBS, MD, FACC',             14, 1000.0,'Grande International Hospital'),

        # Dept 5: Gynecology
        ('Dr. Priya Shrestha',   'priya@healthcare.np',    'priya123',   '9805555555', 5,  'MBBS, MD (Gynae & Obst)',    7,  750.0, 'Paropakar Maternity Hospital'),
        ('Dr. Sunita Koirala',   'sunita@healthcare.np',   'sunita123',  '9805555556', 5,  'MBBS, MS (Reproductive Care)',12,800.0, 'Nepal Mediciti Hospital'),

        # Dept 6: Pediatrics
        ('Dr. Suresh Karki',     'suresh@healthcare.np',   'suresh123',  '9806666666', 6,  'MBBS, MD (Paediatrics)',     9,  650.0, 'Kanti Children Hospital'),
        ('Dr. Anjana Bhattarai', 'anjana@healthcare.np',   'anjana123',  '9806666667', 6,  'MBBS, DCH (Child Care)',     11, 700.0, 'Teaching Hospital'),

        # Dept 7: Dermatology
        ('Dr. Milan Rijal',      'milan@healthcare.np',    'milan123',   '9807777771', 7,  'MBBS, MD (Dermatology & Skin)',8, 850.0, 'Skin Care Center'),
        ('Dr. Archana Maharjan', 'archana@healthcare.np',  'archana123', '9807777772', 7,  'MBBS, DDV Specialist',       10, 900.0, 'City Health Clinic'),

        # Dept 8: Dental
        ('Dr. Dipesh Dahal',     'dipesh@healthcare.np',   'dipesh123',  '9808888881', 8,  'BDS, MDS (Orthodontics)',    6,  500.0, 'Dental Care Hospital'),
        ('Dr. Sabina Tamang',    'sabina@healthcare.np',   'sabina123',  '9808888882', 8,  'BDS (Oral Surgery)',         9,  550.0, 'Smile Care Clinic'),

        # Dept 9: Neurology
        ('Dr. Nitesh Regmi',     'nitesh@healthcare.np',   'nitesh123',  '9809999991', 9,  'MBBS, DM (Neurology)',       16, 1100.0,'Annapurna Neurological Institute'),
        ('Dr. Reena Tuladhar',   'reena@healthcare.np',    'reena123',   '9809999992', 9,  'MBBS, MD (Brain & Nerve)',   13, 1050.0,'Bir Hospital'),

        # Dept 10: Ophthalmology
        ('Dr. Bishnu Khadka',    'bishnu@healthcare.np',   'bishnu123',  '9801234561', 10, 'MBBS, MD (Ophthalmology)',   14, 600.0, 'Tilganga Eye Hospital'),
        ('Dr. Manisha Giri',     'manisha@healthcare.np',  'manisha123', '9801234562', 10, 'MBBS, MS (Cornea & Vision)', 10, 650.0, 'Nepal Eye Hospital')
    ]

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

    for name, email, pwd, phone, dept_id, spec, exp_yr, fee, hospital in doctor_data:
        user_row = c.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if not user_row:
            c.execute(
                "INSERT INTO users (name, email, password, role, phone, is_approved) VALUES (?,?,?,?,?,1)",
                (name, email, generate_password_hash(pwd), 'doctor', phone)
            )
            user_id = c.lastrowid
            c.execute(
                """INSERT INTO doctors
                   (user_id, name, specialization, department_id, fee, experience_yrs,
                    hospital_name, is_available, max_daily_slots)
                   VALUES (?,?,?,?,?,?,?,1,20)""",
                (user_id, name, spec, dept_id, fee, exp_yr, hospital)
            )
            doc_id = c.lastrowid
            for day in days:
                c.execute(
                    "INSERT INTO doctor_schedules (doctor_id, day_of_week, start_time, end_time) VALUES (?,?,?,?)",
                    (doc_id, day, '09:00', '17:00')
                )

    # ── Demo patients ────────────────────────────────────────────────────────
    demo_patients = [
        ('Hari Bahadur',  'hari@gmail.com',   'hari123',   '9807777777', 35, 'B+',  'Kathmandu'),
        ('Maya Devi',     'maya@gmail.com',   'maya123',   '9808888888', 28, 'O+',  'Pokhara'),
        ('Suman KC',      'suman@gmail.com',  'suman123',  '9809999999', 42, 'A+',  'Chitwan'),
    ]
    for name, email, pwd, phone, age, bg, addr in demo_patients:
        if c.execute("SELECT COUNT(*) FROM users WHERE email=?", (email,)).fetchone()[0] == 0:
            c.execute(
                "INSERT INTO users (name, email, password, role, phone, is_approved) VALUES (?,?,?,?,?,1)",
                (name, email, generate_password_hash(pwd), 'patient', phone)
            )
            user_id = c.lastrowid
            c.execute(
                "INSERT INTO patients (user_id, name, age, blood_group, address) VALUES (?,?,?,?,?)",
                (user_id, name, age, bg, addr)
            )

    conn.commit()
    conn.close()
    print("[INFO] Database seeded with complete multi-department doctor directory.")
