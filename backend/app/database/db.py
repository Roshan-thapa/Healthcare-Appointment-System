import sqlite3
import os
from flask import g, current_app


def get_db():
    """Get database connection, reuse within request context."""
    if 'db' not in g:
        g.db = sqlite3.connect(
            current_app.config['DATABASE_PATH'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    """Close database connection at end of request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def _run_migrations(conn):
    """Add any new columns to existing databases safely."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(doctors)").fetchall()]

    # name column added to doctors in v5
    if 'name' not in cols:
        conn.execute("ALTER TABLE doctors ADD COLUMN name TEXT DEFAULT ''")
        conn.execute("UPDATE doctors SET name = (SELECT name FROM users WHERE users.id = doctors.user_id)")
        conn.commit()
        print("[MIGRATION] Added name column to doctors table.")

    # name column added to patients in v5
    patient_cols = [r[1] for r in conn.execute("PRAGMA table_info(patients)").fetchall()]
    if 'name' not in patient_cols:
        conn.execute("ALTER TABLE patients ADD COLUMN name TEXT DEFAULT ''")
        conn.execute("UPDATE patients SET name = (SELECT name FROM users WHERE users.id = patients.user_id)")
        conn.commit()
        print("[MIGRATION] Added name column to patients table.")

    # hospital_name column added in v2
    if 'hospital_name' not in cols:
        conn.execute("ALTER TABLE doctors ADD COLUMN hospital_name TEXT DEFAULT ''")
        conn.commit()
        print("[MIGRATION] Added hospital_name column to doctors table.")

    # certification_pdf column added in v3
    if 'certification_pdf' not in cols:
        conn.execute("ALTER TABLE doctors ADD COLUMN certification_pdf TEXT")
        conn.commit()
        print("[MIGRATION] Added certification_pdf column to doctors table.")

    # Convenience views added in v4 (for SQLite Viewer — show names instead of IDs)
    existing_views = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='view'"
    ).fetchall()}
    for view in ('patients_view', 'doctors_view', 'appointments_view'):
        if view not in existing_views:
            schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
            with open(schema_path) as f:
                schema_sql = f.read()
            # Extract and run just the CREATE VIEW block for this view
            import re
            pattern = rf"(CREATE VIEW IF NOT EXISTS {view}\b.*?;)"
            match = re.search(pattern, schema_sql, re.DOTALL)
            if match:
                conn.execute(match.group(1))
                conn.commit()
                print(f"[MIGRATION] Created {view} view.")


def init_db(app):
    """Initialize the database with schema and seed data."""
    with app.app_context():
        db_path = app.config['DATABASE_PATH']
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
        with open(schema_path, 'r') as f:
            conn.executescript(f.read())

        conn.commit()
        _run_migrations(conn)
        conn.close()

        # Seed only if empty
        from .seed_data import seed_database
        seed_database(app)
