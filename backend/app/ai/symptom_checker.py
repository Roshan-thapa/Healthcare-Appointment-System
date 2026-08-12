"""
AI Symptom Checker – powered by Google Gemini API.
Compatible with Python 3.9–3.14 using google-genai SDK.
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


DEPARTMENTS = [
    'General Physician', 'ENT', 'Orthopedic', 'Cardiology',
    'Gynecology', 'Pediatrics', 'Dermatology', 'Dental',
    'Neurology', 'Ophthalmology'
]


def analyze_symptoms(symptoms: str, patient_age: int = None) -> dict:
    """
    Analyze symptoms and return structured AI response.
    Falls back to rule-based logic if Gemini is unavailable.
    """
    client = _get_client()
    if client:
        return _analyze_with_gemini(client, symptoms, patient_age)
    return _analyze_fallback(symptoms)


def _analyze_with_gemini(client, symptoms: str, patient_age: int) -> dict:
    age_ctx   = f"Patient age: {patient_age}. " if patient_age else ""
    dept_list = ', '.join(DEPARTMENTS)

    prompt = f"""You are a medical triage assistant for a hospital in Nepal.
{age_ctx}Patient symptoms: {symptoms}

Available departments: {dept_list}

Provide a structured analysis in EXACTLY this format (do not add extra sections):
DEPARTMENT: <one department from the list above>
URGENCY: <Low / Medium / High / Emergency>
ADVICE: <2-3 practical sentences of advice>
DOCTOR_TYPE: <type of specialist to see>
WARNING: <one sentence about when to seek emergency care, or "None" if not applicable>

Keep the response concise and beginner-friendly. Do NOT provide diagnosis."""

    try:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=prompt
        )
        return _parse_gemini_response(response.text, symptoms)
    except Exception as e:
        return _analyze_fallback(symptoms, error=str(e))


def _parse_gemini_response(text: str, symptoms: str) -> dict:
    result = {
        'symptoms':      symptoms,
        'department':    'General Physician',
        'urgency':       'Medium',
        'advice':        text,
        'doctor_type':   'General Physician',
        'warning':       '',
        'full_response': text,
        'source':        'gemini'
    }
    for line in text.strip().split('\n'):
        if line.startswith('DEPARTMENT:'):
            result['department']  = line.split(':', 1)[1].strip()
        elif line.startswith('URGENCY:'):
            result['urgency']     = line.split(':', 1)[1].strip()
        elif line.startswith('ADVICE:'):
            result['advice']      = line.split(':', 1)[1].strip()
        elif line.startswith('DOCTOR_TYPE:'):
            result['doctor_type'] = line.split(':', 1)[1].strip()
        elif line.startswith('WARNING:'):
            w = line.split(':', 1)[1].strip()
            result['warning'] = '' if w.lower() == 'none' else w
    return result


def _analyze_fallback(symptoms: str, error: str = '') -> dict:
    """Rule-based fallback when Gemini is unavailable."""
    s       = symptoms.lower()
    dept    = 'General Physician'
    urgency = 'Medium'
    advice  = 'Please consult a doctor for proper diagnosis and treatment.'

    if any(w in s for w in ['chest pain', 'heart', 'palpitation']):
        dept, urgency = 'Cardiology', 'High'
        advice = 'Chest pain requires urgent attention. Avoid strenuous activity.'
    elif any(w in s for w in ['ear', 'nose', 'throat', 'sinus', 'tonsil']):
        dept   = 'ENT'
        advice = 'Rest and stay hydrated. Avoid cold drinks.'
    elif any(w in s for w in ['bone', 'joint', 'fracture', 'knee', 'back pain']):
        dept   = 'Orthopedic'
        advice = 'Avoid putting weight on affected area. Apply ice for swelling.'
    elif any(w in s for w in ['skin', 'rash', 'acne', 'itch', 'hair']):
        dept   = 'Dermatology'
        advice = 'Avoid scratching the affected area. Keep skin clean and dry.'
    elif any(w in s for w in ['tooth', 'teeth', 'gum', 'dental', 'mouth']):
        dept   = 'Dental'
        advice = 'Rinse with warm salt water. Avoid very hot or cold food.'
    elif any(w in s for w in ['child', 'baby', 'infant', 'pediatric']):
        dept   = 'Pediatrics'
        advice = 'Monitor temperature and hydration. Consult a pediatrician promptly.'
    elif any(w in s for w in ['eye', 'vision', 'blind']):
        dept   = 'Ophthalmology'
        advice = 'Avoid rubbing your eyes. Keep them clean.'
    elif any(w in s for w in ['headache', 'migraine', 'seizure', 'numbness']):
        dept    = 'Neurology'
        urgency = 'High' if 'seizure' in s else 'Medium'
        advice  = 'Rest in a quiet, dark room. Stay hydrated.'

    msg = f'Note: AI service unavailable ({error}). ' if error else ''
    return {
        'symptoms':      symptoms,
        'department':    dept,
        'urgency':       urgency,
        'advice':        msg + advice,
        'doctor_type':   dept + ' Specialist',
        'warning':       'Seek emergency care if symptoms worsen rapidly.',
        'full_response': advice,
        'source':        'fallback'
    }
