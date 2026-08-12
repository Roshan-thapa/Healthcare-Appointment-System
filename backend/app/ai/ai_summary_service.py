"""
AI Summary Service – compatible with google-genai SDK.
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


def generate_daily_summary(doctor_name: str, date: str,
                            appointments: list) -> str:
    """Generate an AI daily summary for a doctor."""
    total = len(appointments)
    if total == 0:
        return f"No appointments scheduled for {date}."

    client       = _get_client()
    departments  = list({a.get('department', 'General') for a in appointments})
    symptom_list = [a.get('symptoms', '') for a in appointments if a.get('symptoms')]

    if client:
        return _generate_summary_with_gemini(
            client, doctor_name, date, total, departments, symptom_list
        )
    return _generate_fallback(doctor_name, date, total, departments)


def _generate_summary_with_gemini(client, doctor_name, date, total,
                                   departments, symptom_list) -> str:
    symptoms_str = '; '.join(symptom_list[:5]) if symptom_list else 'Not specified'
    prompt = f"""Generate a brief daily briefing for:
Doctor: {doctor_name}
Date: {date}
Total Appointments: {total}
Common symptoms/complaints: {symptoms_str}

Include:
1. Quick overview of the day
2. Peak hour prediction (morning/afternoon)
3. One general preparation tip

Keep it under 80 words. Plain text only."""

    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash',
            contents=prompt
        )
        return response.text.strip()
    except Exception:
        return _generate_fallback(doctor_name, date, total, departments)


def _generate_fallback(doctor_name, date, total, departments) -> str:
    peak = 'morning (9–11 AM)' if total > 10 else 'spread throughout the day'
    return (
        f"Dr. {doctor_name}, you have {total} appointment(s) on {date}. "
        f"Patient load is expected to peak in the {peak}. "
        f"Please review pending reports before starting your session."
    )


def generate_patient_summary(patient_name: str, appointments: list) -> str:
    """Generate a summary of a patient's visit history."""
    total = len(appointments)
    if total == 0:
        return f"{patient_name} has no appointment history."

    client  = _get_client()
    recent  = appointments[:3]
    history = '; '.join(
        f"{a.get('appointment_date', '')} with {a.get('doctor_name', 'Doctor')}"
        for a in recent
    )

    if client:
        prompt = f"""Summarize this patient's healthcare history briefly:
Patient: {patient_name}
Total visits: {total}
Recent visits: {history}

Write 2-3 sentences. Plain text, no markdown."""
        try:
            response = client.models.generate_content(
                model='gemini-3.5-flash',
                contents=prompt
            )
            return response.text.strip()
        except Exception:
            pass

    return (
        f"{patient_name} has had {total} visit(s). "
        f"Most recent: {history}."
    )
