"""
backend/app/models/user_model.py
Data-access helpers for the users table.
"""
from ..database.db import get_db
from ..utils.helpers import row_to_dict, rows_to_dict


def find_by_email(email: str) -> dict:
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    return row_to_dict(row)


def find_by_id(user_id: int) -> dict:
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return row_to_dict(row)


def create_user(name: str, email: str, hashed_password: str,
                role: str, phone: str = '') -> int:
    db = get_db()
    db.execute(
        "INSERT INTO users (name, email, password, role, phone) VALUES (?,?,?,?,?)",
        (name, email, hashed_password, role, phone)
    )
    db.commit()
    return db.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_all_users(role: str = None) -> list:
    db  = get_db()
    sql = "SELECT id, name, email, role, phone, created_at FROM users"
    if role:
        sql += " WHERE role=?"
        return rows_to_dict(db.execute(sql, (role,)).fetchall())
    return rows_to_dict(db.execute(sql).fetchall())
