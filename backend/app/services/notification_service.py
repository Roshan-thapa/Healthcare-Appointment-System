"""
backend/app/services/notification_service.py
Centralised notification creation with optional simulated email/SMS.

Usage (from any route file):
    from ..services.notification_service import send_notification
    send_notification(user_id, 'Title', 'Message body', 'info')

Prefer this over raw db.execute("INSERT INTO notifications ...") calls
so that delivery simulation (console log in dev, SMS/email in prod) is
handled in one place. The convenience wrappers below cover the most
common notification types.
"""
from ..database.db import get_db
import os


def send_notification(user_id: int, title: str, message: str,
                       notif_type: str = 'info') -> int:
    """Persist a notification and (optionally) simulate email/SMS."""
    db = get_db()
    db.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (?,?,?,?)",
        (user_id, title, message, notif_type)
    )
    db.commit()
    nid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    _simulate_delivery(title, message)
    return nid


def _simulate_delivery(title: str, message: str) -> None:
    """
    Placeholder for real SMS/email delivery.
    In production, integrate Twilio (SMS) or SendGrid (email).
    """
    if os.getenv('FLASK_ENV') == 'development':
        print(f"[NOTIFY] {title}: {message[:80]}…")


def send_appointment_confirmation(user_id: int, doctor_name: str,
                                   date: str, time_slot: str,
                                   token: str) -> None:
    send_notification(
        user_id,
        'Appointment Confirmed',
        f'Your appointment with {doctor_name} on {date} at {time_slot} '
        f'is confirmed. Queue token: {token}',
        'success'
    )


def send_cancellation_notice(user_id: int, date: str, time_slot: str) -> None:
    send_notification(
        user_id,
        'Appointment Cancelled',
        f'Your appointment on {date} at {time_slot} has been cancelled.',
        'info'
    )


def send_reminder(user_id: int, reminder_text: str) -> None:
    send_notification(user_id, 'Appointment Reminder', reminder_text, 'reminder')
