"""Email OTP service for user registration verification."""
import os
import random
import string
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime, timedelta, timezone
from ..config.settings import EmailConfig

def _utcnow():
    """Return current UTC time as a naive datetime (for SQLite storage compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_otp(length=6):
    """Generate a numeric OTP."""
    return ''.join(random.choices(string.digits, k=length))


def send_otp_email(to_email: str, otp: str, name: str = '') -> bool:
    """
    Send OTP email. Returns True on success, False on failure.
    Falls back gracefully if email credentials are not configured.
    """
    username = EmailConfig.MAIL_USERNAME
    password = EmailConfig.MAIL_PASSWORD

    if not username or not password:
        # Dev mode: print OTP to console instead of failing
        print(f"\n[DEV MODE] OTP for {to_email}: {otp}\n")
        return True

    greeting = f"Hi {name}," if name else "Hello,"
    html_body = f"""
    <div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;
                border:1px solid #e5e7eb;border-radius:10px;overflow:hidden">
      <div style="background:#198754;padding:24px;text-align:center">
        <h2 style="color:#fff;margin:0">&#x1F3E5; AI Smart Healthcare</h2>
      </div>
      <div style="padding:28px 32px">
        <p style="color:#374151">{greeting}</p>
        <p style="color:#374151">
          Use the verification code below to complete your registration.
          This code is valid for <strong>{EmailConfig.OTP_EXPIRY_MINUTES} minutes</strong>.
        </p>
        <div style="background:#f0fdf4;border:2px dashed #86efac;border-radius:8px;
                    padding:20px;text-align:center;margin:20px 0">
          <span style="font-size:36px;font-weight:700;letter-spacing:10px;color:#166534">
            {otp}
          </span>
        </div>
        <p style="color:#6b7280;font-size:13px">
          If you did not request this, please ignore this email.
        </p>
      </div>
      <div style="background:#f9fafb;padding:14px;text-align:center;
                  color:#9ca3af;font-size:12px">
        &copy; AI Smart Healthcare System
      </div>
    </div>
    """

    msg = MIMEMultipart('alternative')
    msg['Subject'] = 'Your Registration OTP – AI Smart Healthcare'
    msg['From']    = EmailConfig.MAIL_FROM or username
    msg['To']      = to_email
    msg.attach(MIMEText(html_body, 'html'))

    try:
        with smtplib.SMTP(EmailConfig.MAIL_SERVER, EmailConfig.MAIL_PORT, timeout=10) as server:
            if EmailConfig.MAIL_USE_TLS:
                server.starttls()
            server.login(username, password)
            server.sendmail(msg['From'], [to_email], msg.as_string())
        return True
    except Exception as exc:
        print(f"[EMAIL ERROR] Failed to send OTP to {to_email}: {exc}")
        return False


def send_reset_otp_email(to_email: str, otp: str, name: str = '') -> bool:
    """Send Password Reset OTP email."""
    username = EmailConfig.MAIL_USERNAME
    password = EmailConfig.MAIL_PASSWORD

    if not username or not password:
        print(f"\n[DEV MODE] Password Reset OTP for {to_email}: {otp}\n")
        return True

    greeting = f"Hi {name}," if name else "Hello,"
    html_body = f"""
    <div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;
                border:1px solid #e5e7eb;border-radius:10px;overflow:hidden">
      <div style="background:#0284c7;padding:24px;text-align:center">
        <h2 style="color:#fff;margin:0">&#x1F511; Password Reset Request</h2>
      </div>
      <div style="padding:28px 32px">
        <p style="color:#374151">{greeting}</p>
        <p style="color:#374151">
          Use the 6-digit verification code below to reset your Smart Healthcare account password.
          This code is valid for <strong>{EmailConfig.OTP_EXPIRY_MINUTES} minutes</strong>.
        </p>
        <div style="background:#f0f9ff;border:2px dashed #38bdf8;border-radius:8px;
                    padding:20px;text-align:center;margin:20px 0">
          <span style="font-size:36px;font-weight:700;letter-spacing:10px;color:#0369a1">
            {otp}
          </span>
        </div>
        <p style="color:#6b7280;font-size:13px">
          If you did not request a password reset, please ignore this email or contact support.
        </p>
      </div>
      <div style="background:#f9fafb;padding:14px;text-align:center;color:#9ca3af;font-size:12px">
        &copy; AI Smart Healthcare System
      </div>
    </div>
    """

    msg = MIMEMultipart('alternative')
    msg['Subject'] = 'Password Reset Code – AI Smart Healthcare'
    msg['From']    = EmailConfig.MAIL_FROM or username
    msg['To']      = to_email
    msg.attach(MIMEText(html_body, 'html'))

    try:
        with smtplib.SMTP(EmailConfig.MAIL_SERVER, EmailConfig.MAIL_PORT, timeout=10) as server:
            if EmailConfig.MAIL_USE_TLS:
                server.starttls()
            server.login(username, password)
            server.sendmail(msg['From'], [to_email], msg.as_string())
        return True
    except Exception as exc:
        print(f"[EMAIL ERROR] Failed to send reset OTP to {to_email}: {exc}")
        return False


def store_otp(db, email: str, otp: str):
    """Store OTP in DB, invalidating any previous ones for this email."""
    db.execute("UPDATE email_otps SET used=1 WHERE email=? AND used=0", (email,))
    expires = _utcnow() + timedelta(minutes=EmailConfig.OTP_EXPIRY_MINUTES)
    db.execute(
        "INSERT INTO email_otps (email, otp, expires_at) VALUES (?,?,?)",
        (email, otp, expires.strftime('%Y-%m-%d %H:%M:%S'))
    )
    db.commit()


def verify_otp(db, email: str, otp: str) -> tuple[bool, str]:
    """
    Verify OTP. Returns (success: bool, error_message: str).
    Marks the OTP as used if valid.
    """
    row = db.execute(
        """SELECT id, otp, expires_at, used
           FROM email_otps
           WHERE email=? AND used=0
           ORDER BY id DESC LIMIT 1""",
        (email,)
    ).fetchone()

    if not row:
        return False, "No OTP found for this email. Please request a new one."

    if row['used']:
        return False, "OTP has already been used. Please request a new one."

    try:
        expires = datetime.strptime(row['expires_at'], '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return False, "Invalid OTP record."

    if _utcnow() > expires:
        return False, "OTP has expired. Please request a new one."

    if row['otp'] != otp.strip():
        return False, "Incorrect OTP. Please try again."

    # Mark as used
    db.execute("UPDATE email_otps SET used=1 WHERE id=?", (row['id'],))
    db.commit()
    return True, ""
