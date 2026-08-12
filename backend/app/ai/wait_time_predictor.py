"""
AI Wait-Time Predictor
Estimates patient wait time based on queue position, consultation duration, etc.
"""

AVG_CONSULTATION_MINUTES = 15


def predict_wait_time(queue_position: int,
                      avg_duration: int = AVG_CONSULTATION_MINUTES,
                      current_delay_minutes: int = 0) -> dict:
    """
    Estimate wait time for a given queue position.
    Returns dict with estimated_minutes, message, and urgency color.
    """
    patients_before = max(0, queue_position - 1)
    estimated = (patients_before * avg_duration) + current_delay_minutes

    if estimated <= 0:
        msg   = "You are next! Please proceed to the consultation room."
        color = "success"
    elif estimated <= 15:
        msg   = f"Approximately {estimated} minutes. Please stay nearby."
        color = "success"
    elif estimated <= 45:
        msg   = f"Approximately {estimated} minutes. You may wait comfortably."
        color = "warning"
    else:
        hours = estimated // 60
        mins  = estimated % 60
        time_str = f"{hours}h {mins}m" if hours else f"{mins} minutes"
        msg   = f"Approximately {time_str}. You may briefly leave but return 15 min before."
        color = "danger"

    return {
        'estimated_minutes': estimated,
        'message': msg,
        'color': color,
        'queue_position': queue_position
    }


def estimate_queue_length(doctor_id: int, date: str, db) -> int:
    """Count active patients in queue for a doctor on a given date."""
    row = db.execute(
        """SELECT COUNT(*) as cnt
           FROM appointments a
           JOIN queue_tokens q ON q.appointment_id = a.id
           WHERE a.doctor_id=? AND a.appointment_date=?
           AND a.status IN ('Booked','Confirmed')
           AND q.status='Waiting'""",
        (doctor_id, date)
    ).fetchone()
    return row['cnt'] if row else 0
