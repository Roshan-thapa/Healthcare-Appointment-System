"""
backend/app/models/notification_model.py
Data-access helpers for the notifications table.
"""
from ..database.db import get_db
from ..utils.helpers import rows_to_dict


def create_notification(user_id: int, title: str, message: str,
                         notif_type: str = 'info') -> None:
    db = get_db()
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (user_id, title, message, notif_type)
    )
    db.commit()


def get_user_notifications(user_id: int, limit: int = 20) -> list:
    db   = get_db()
    rows = db.execute(
        """SELECT * FROM notifications WHERE user_id=?
           ORDER BY created_at DESC LIMIT ?""",
        (user_id, limit)
    ).fetchall()
    return rows_to_dict(rows)


def mark_as_read(notification_id: int, user_id: int) -> None:
    db = get_db()
    db.execute(
        "UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",
        (notification_id, user_id)
    )
    db.commit()


def mark_all_as_read(user_id: int) -> None:
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (user_id,))
    db.commit()


def count_unread(user_id: int) -> int:
    db  = get_db()
    row = db.execute(
        "SELECT COUNT(*) as c FROM notifications WHERE user_id=? AND is_read=0",
        (user_id,)
    ).fetchone()
    return row['c'] if row else 0
