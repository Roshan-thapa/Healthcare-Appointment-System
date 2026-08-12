"""
AI Reminder Generator – compatible with google-genai SDK.
Works on Python 3.9–3.14.
"""
import os

try:
    from google import genai
    _GEMINI_OK = True
except Exception:
    _GEMINI_OK = False


def _get_client():
    api_key = os.getenv('GEMINI_API_KEY', '')
    if not api_key or not _GEMINI_OK:
        return None
    return genai.Client(api_key=api_key)


def generate_reminder(patient_name: str, doctor_name: str,
                      department: str, date: str, time: str,
                      reminder_type: str = 'appointment') -> str:
    """
    Generate a personalized reminder message.
    reminder_type: 'appointment' | 'followup' | 'medication'
    """
    client = _get_client()
    if client:
        return _generate_with_gemini(
            client, patient_name, doctor_name,
            department, date, time, reminder_type
        )
    return _generate_fallback(
        patient_name, doctor_name, department, date, time, reminder_type
    )


def _generate_with_gemini(client, patient_name, doctor_name,
                           department, date, time, reminder_type) -> str:
    type_ctx = {
        'appointment': 'upcoming medical appointment',
        'followup':    'follow-up consultation',
        'medication':  'medication schedule reminder',
    }.get(reminder_type, 'appointment')

    prompt = f"""Write a short, friendly, professional {type_ctx} reminder message for:
Patient: {patient_name}
Doctor: {doctor_name}
Department: {department}
Date: {date}
Time: {time}

Include:
1. A warm greeting
2. Appointment details
3. One preparation tip (e.g. bring previous reports, fast if required)
4. A brief note to contact the hospital if they need to reschedule

Keep it under 100 words. Plain text only, no markdown."""

    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash',
            contents=prompt
        )
        return response.text.strip()
    except Exception:
        return _generate_fallback(
            patient_name, doctor_name, department, date, time, reminder_type
        )


def _generate_fallback(patient_name, doctor_name, department,
                        date, time, reminder_type) -> str:
    return (
        f"Dear {patient_name}, this is a reminder for your {reminder_type} "
        f"with {doctor_name} ({department}) on {date} at {time}. "
        f"Please bring your previous medical reports and arrive 10 minutes early. "
        f"Contact us at 01-XXXXXXX to reschedule if needed."
    )
