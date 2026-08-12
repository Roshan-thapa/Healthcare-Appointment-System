"""
AI Symptom Checker – powered by Google Gemini API.
Compatible with Python 3.9–3.14 using google-genai SDK.
"""
import os
import re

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
    'Neurology', 'Ophthalmology', 'Gastroenterology', 'Pulmonology',
    'Urology', 'Psychiatry', 'Endocrinology'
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

Respond in PLAIN TEXT ONLY (no markdown, no asterisks, no bold, no bullet points).
Use EXACTLY this format with these exact labels on separate lines:

DEPARTMENT: <one department from the list above that best matches the symptoms>
URGENCY: <Low / Medium / High / Emergency>
ADVICE: <2-3 practical sentences of advice>
DOCTOR_TYPE: <type of specialist to see>
WARNING: <one sentence about when to seek emergency care, or None if not applicable>

Important rules:
- Choose the most specific department that matches the symptoms (e.g. fever+cough = Pulmonology or General Physician, chest pain = Cardiology, skin rash = Dermatology, stomach pain = Gastroenterology, etc.)
- Do NOT always default to General Physician unless symptoms are truly non-specific
- Do NOT provide a diagnosis
- Keep response concise and beginner-friendly"""

    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash',
            contents=prompt
        )
        return _parse_gemini_response(response.text, symptoms)
    except Exception as e:
        return _analyze_fallback(symptoms, error=str(e))


def _parse_gemini_response(text: str, symptoms: str) -> dict:
    """Parse Gemini response, handling markdown formatting and variations."""
    result = {
        'symptoms':      symptoms,
        'department':    '',
        'urgency':       'Medium',
        'advice':        '',
        'doctor_type':   '',
        'warning':       '',
        'full_response': text,
        'source':        'gemini'
    }

    # Strip markdown asterisks/bold from lines before parsing
    clean_text = re.sub(r'\*+', '', text)

    for line in clean_text.strip().split('\n'):
        line = line.strip()
        # Match labels case-insensitively
        lower_line = line.lower()
        if lower_line.startswith('department:'):
            val = line.split(':', 1)[1].strip()
            # Validate against known departments (case-insensitive)
            matched = next(
                (d for d in DEPARTMENTS if d.lower() == val.lower()), val
            )
            result['department'] = matched
        elif lower_line.startswith('urgency:'):
            result['urgency'] = line.split(':', 1)[1].strip()
        elif lower_line.startswith('advice:'):
            result['advice'] = line.split(':', 1)[1].strip()
        elif lower_line.startswith('doctor_type:'):
            result['doctor_type'] = line.split(':', 1)[1].strip()
        elif lower_line.startswith('warning:'):
            w = line.split(':', 1)[1].strip()
            result['warning'] = '' if w.lower() == 'none' else w

    # If department was not parsed properly, fall back to rule-based
    if not result['department']:
        fallback = _analyze_fallback(symptoms)
        result['department'] = fallback['department']
        result['doctor_type'] = result['doctor_type'] or fallback['doctor_type']

    if not result['doctor_type']:
        result['doctor_type'] = result['department'] + ' Specialist'

    if not result['advice']:
        result['advice'] = 'Please consult a doctor for proper diagnosis and treatment.'

    return result


def _analyze_fallback(symptoms: str, error: str = '') -> dict:
    """Rule-based fallback when Gemini is unavailable."""
    s       = symptoms.lower()
    dept    = 'General Physician'
    urgency = 'Medium'
    advice  = 'Please consult a doctor for proper diagnosis and treatment.'

    # ── Cardiology ────────────────────────────────────────────────
    if any(w in s for w in ['chest pain', 'heart attack', 'palpitation',
                             'heart pain', 'heart racing', 'irregular heartbeat',
                             'shortness of breath', 'breathlessness']):
        dept, urgency = 'Cardiology', 'High'
        advice = 'Chest/heart symptoms require urgent attention. Rest and avoid strenuous activity. Seek emergency care immediately if pain is severe.'

    # ── ENT ───────────────────────────────────────────────────────
    elif any(w in s for w in ['ear', 'nose', 'throat', 'sinus', 'tonsil',
                               'hearing loss', 'runny nose', 'nasal', 'sneezing',
                               'ear pain', 'earache', 'nosebleed', 'congestion',
                               'sore throat', 'hoarse', 'voice']):
        dept   = 'ENT'
        urgency = 'Low'
        advice = 'Rest, stay hydrated, and avoid cold drinks. Use steam inhalation for nasal congestion.'

    # ── Orthopedic ────────────────────────────────────────────────
    elif any(w in s for w in ['bone', 'joint', 'fracture', 'knee', 'back pain',
                               'spine', 'shoulder pain', 'ankle', 'wrist pain',
                               'neck pain', 'hip pain', 'muscle pain', 'sprain',
                               'arthritis', 'swollen joint', 'limb pain']):
        dept   = 'Orthopedic'
        urgency = 'Medium'
        advice = 'Avoid putting weight on the affected area. Apply ice for swelling and elevate the limb if possible.'

    # ── Dermatology ───────────────────────────────────────────────
    elif any(w in s for w in ['skin', 'rash', 'acne', 'itch', 'itching',
                               'hair loss', 'hives', 'eczema', 'psoriasis',
                               'wound', 'burn', 'blister', 'pimple', 'allergy rash',
                               'fungal', 'dry skin', 'scaling', 'pigmentation']):
        dept   = 'Dermatology'
        urgency = 'Low'
        advice = 'Avoid scratching the affected area. Keep skin clean and dry. Avoid harsh soaps or chemicals.'

    # ── Dental ────────────────────────────────────────────────────
    elif any(w in s for w in ['tooth', 'teeth', 'gum', 'dental', 'mouth pain',
                               'toothache', 'cavity', 'jaw pain', 'bleeding gum',
                               'wisdom tooth', 'oral', 'mouth sore', 'bad breath']):
        dept   = 'Dental'
        urgency = 'Low'
        advice = 'Rinse with warm salt water. Avoid very hot or cold food. Schedule a dental appointment soon.'

    # ── Pediatrics ────────────────────────────────────────────────
    elif any(w in s for w in ['child', 'baby', 'infant', 'pediatric',
                               'toddler', 'newborn', 'kid', 'children']):
        dept   = 'Pediatrics'
        urgency = 'Medium'
        advice = 'Monitor temperature and hydration carefully. Consult a pediatrician promptly for young children.'

    # ── Ophthalmology ─────────────────────────────────────────────
    elif any(w in s for w in ['eye', 'vision', 'blind', 'blurry vision',
                               'eye pain', 'red eye', 'conjunctivitis', 'eye infection',
                               'watery eyes', 'double vision', 'eye discharge']):
        dept   = 'Ophthalmology'
        urgency = 'Medium'
        advice = 'Avoid rubbing your eyes. Keep them clean. Do not share eye drops or towels.'

    # ── Neurology ─────────────────────────────────────────────────
    elif any(w in s for w in ['headache', 'migraine', 'seizure', 'numbness',
                               'dizziness', 'vertigo', 'fainting', 'blackout',
                               'memory loss', 'confusion', 'tremor', 'paralysis',
                               'tingling', 'stroke', 'balance problem']):
        dept    = 'Neurology'
        urgency = 'High' if any(w in s for w in ['seizure', 'stroke', 'paralysis', 'blackout', 'fainting']) else 'Medium'
        advice  = 'Rest in a quiet, dark room. Stay hydrated. Avoid screens. Seek emergency care for sudden severe headache or loss of consciousness.'

    # ── Gastroenterology ─────────────────────────────────────────
    elif any(w in s for w in ['stomach', 'abdomen', 'abdominal', 'nausea',
                               'vomiting', 'diarrhea', 'constipation', 'bloating',
                               'gas', 'indigestion', 'heartburn', 'acidity',
                               'stomach pain', 'stomach ache', 'bowel', 'rectal',
                               'liver', 'jaundice', 'gastric', 'ulcer', 'food poisoning']):
        dept   = 'Gastroenterology'
        urgency = 'High' if any(w in s for w in ['blood in stool', 'black stool', 'severe vomiting']) else 'Medium'
        advice = 'Stay hydrated with oral rehydration solution. Eat light, bland foods. Avoid spicy or oily food.'

    # ── Pulmonology ───────────────────────────────────────────────
    elif any(w in s for w in ['cough', 'cold', 'flu', 'fever', 'pneumonia',
                               'bronchitis', 'asthma', 'breathing difficulty',
                               'wheezing', 'phlegm', 'mucus', 'chest congestion',
                               'respiratory', 'tuberculosis', 'tb', 'lung']):
        dept    = 'Pulmonology'
        urgency = 'High' if any(w in s for w in ['breathing difficulty', 'wheezing', 'pneumonia', 'tuberculosis', 'tb']) else 'Medium'
        advice  = 'Rest well and stay hydrated. Drink warm fluids. Avoid cold environments and smoke.'

    # ── Gynecology ────────────────────────────────────────────────
    elif any(w in s for w in ['menstrual', 'period', 'pregnancy', 'vaginal',
                               'ovarian', 'uterus', 'pcos', 'pcod', 'menopause',
                               'breast pain', 'pelvic pain', 'fertility',
                               'irregular period', 'heavy bleeding']):
        dept   = 'Gynecology'
        urgency = 'Medium'
        advice = 'Track your symptoms and menstrual cycle. Rest and maintain hydration. Consult a gynecologist for persistent issues.'

    # ── Urology ───────────────────────────────────────────────────
    elif any(w in s for w in ['urine', 'urination', 'kidney', 'bladder',
                               'urinary', 'uti', 'burning urine', 'frequent urination',
                               'kidney stone', 'prostate', 'blood in urine']):
        dept   = 'Urology'
        urgency = 'Medium'
        advice = 'Drink plenty of water. Avoid caffeine and alcohol. Seek care promptly for blood in urine or severe pain.'

    # ── Psychiatry ────────────────────────────────────────────────
    elif any(w in s for w in ['anxiety', 'depression', 'stress', 'mental health',
                               'panic attack', 'insomnia', 'sleep problem',
                               'suicidal', 'mood swings', 'hallucination', 'phobia',
                               'ocd', 'bipolar', 'ptsd', 'eating disorder']):
        dept   = 'Psychiatry'
        urgency = 'High' if 'suicidal' in s else 'Medium'
        advice = 'Talk to someone you trust. Practice deep breathing and mindfulness. A mental health professional can provide proper support.'

    # ── Endocrinology ─────────────────────────────────────────────
    elif any(w in s for w in ['diabetes', 'thyroid', 'hormonal', 'weight gain',
                               'weight loss', 'blood sugar', 'insulin', 'hyperthyroid',
                               'hypothyroid', 'adrenal', 'obesity', 'fatigue']):
        dept   = 'Endocrinology'
        urgency = 'Medium'
        advice = 'Monitor your diet and maintain a healthy lifestyle. Regular blood tests are important. Follow your doctor\'s medication plan.'

    msg = f'Note: AI service unavailable ({error}). ' if error else ''
    return {
        'symptoms':      symptoms,
        'department':    dept,
        'urgency':       urgency,
        'advice':        msg + advice,
        'doctor_type':   dept + ' Specialist' if dept != 'General Physician' else 'General Physician',
        'warning':       'Seek emergency care if symptoms worsen rapidly or become severe.',
        'full_response': advice,
        'source':        'fallback'
    }
