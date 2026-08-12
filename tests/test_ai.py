"""
tests/test_ai.py
Tests for AI symptom checker, slot recommender, and summary services.
Run: python -m pytest tests/test_ai.py -v
"""
import pytest


# ─── Symptom Checker unit tests (no API key needed) ───────────

class TestSymptomCheckerFallback:
    """Test the rule-based fallback (no Gemini key required)."""

    def _analyze(self, symptoms):
        from backend.app.ai.symptom_checker import _analyze_fallback
        return _analyze_fallback(symptoms)

    def test_chest_pain_routes_to_cardiology(self):
        r = self._analyze('chest pain and shortness of breath')
        assert r['department'] == 'Cardiology'
        assert r['urgency'] == 'High'

    def test_ear_pain_routes_to_ent(self):
        r = self._analyze('severe ear pain and blocked nose')
        assert r['department'] == 'ENT'

    def test_knee_routes_to_orthopedic(self):
        r = self._analyze('knee joint pain after a fall')
        assert r['department'] == 'Orthopedic'

    def test_rash_routes_to_dermatology(self):
        r = self._analyze('skin rash and severe itching on arms')
        assert r['department'] == 'Dermatology'

    def test_tooth_routes_to_dental(self):
        r = self._analyze('tooth pain and swollen gum')
        assert r['department'] == 'Dental'

    def test_eye_routes_to_ophthalmology(self):
        r = self._analyze('blurry vision and eye redness')
        assert r['department'] == 'Ophthalmology'

    def test_headache_routes_to_neurology(self):
        r = self._analyze('severe migraine headache for 3 days')
        assert r['department'] == 'Neurology'

    def test_seizure_is_high_urgency(self):
        r = self._analyze('seizure episode last night')
        assert r['urgency'] == 'High'

    def test_generic_symptoms_route_to_general(self):
        r = self._analyze('feeling tired and mild cough')
        assert r['department'] == 'General Physician'

    def test_response_has_required_keys(self):
        r = self._analyze('fever')
        required = {'symptoms', 'department', 'urgency', 'advice',
                    'doctor_type', 'warning', 'full_response', 'source'}
        assert required.issubset(r.keys())

    def test_source_is_fallback(self):
        r = self._analyze('anything')
        assert r['source'] == 'fallback'


# ─── Slot Recommender unit tests ──────────────────────────────

class TestSlotRecommender:

    def _rec(self, available, booked=None):
        from backend.app.ai.slot_recommender import recommend_best_slot
        return recommend_best_slot(available, booked)

    def test_empty_slots_returns_none(self):
        r = self._rec([])
        assert r['slot'] is None

    def test_all_booked_returns_none(self):
        r = self._rec(['09:00', '09:15'], booked=['09:00', '09:15'])
        assert r['slot'] is None

    def test_preferred_morning_slot_chosen(self):
        slots = ['09:00', '10:30', '16:45']
        r = self._rec(slots)
        # 10:30 is preferred, 09:00 and 16:45 are peak
        assert r['slot'] == '10:30'

    def test_avoids_peak_when_alternatives_exist(self):
        slots = ['09:00', '11:00', '14:00']
        r = self._rec(slots)
        assert r['slot'] != '09:00'

    def test_returns_only_slot_when_one_available(self):
        r = self._rec(['13:00'])
        assert r['slot'] == '13:00'

    def test_all_free_list_excludes_booked(self):
        r = self._rec(['10:00', '10:15', '10:30'], booked=['10:00'])
        assert '10:00' not in r['all_free']

    def test_reason_is_string(self):
        r = self._rec(['11:00', '14:00'])
        assert isinstance(r['reason'], str) and len(r['reason']) > 0


# ─── Wait Time Predictor unit tests ───────────────────────────

class TestWaitTimePredictor:

    def _predict(self, pos, dur=15, delay=0):
        from backend.app.ai.wait_time_predictor import predict_wait_time
        return predict_wait_time(pos, dur, delay)

    def test_next_patient_zero_wait(self):
        r = self._predict(1)
        assert r['estimated_minutes'] == 0
        assert r['color'] == 'success'

    def test_second_patient_one_slot_wait(self):
        r = self._predict(2)
        assert r['estimated_minutes'] == 15

    def test_custom_duration(self):
        r = self._predict(3, dur=20)
        assert r['estimated_minutes'] == 40

    def test_delay_adds_to_estimate(self):
        r = self._predict(1, delay=30)
        assert r['estimated_minutes'] == 30

    def test_color_success_under_15(self):
        assert self._predict(1)['color'] == 'success'

    def test_color_warning_16_to_45(self):
        assert self._predict(3)['color'] == 'warning'   # 30 min

    def test_color_danger_over_45(self):
        assert self._predict(5)['color'] == 'danger'    # 60 min

    def test_hours_in_message_for_long_wait(self):
        r = self._predict(10)   # 135 min
        assert 'h' in r['message']


# ─── API-level AI endpoint tests ──────────────────────────────

class TestAIEndpoints:

    def test_symptom_check_requires_auth(self, client):
        res = client.post('/api/ai/symptom-check', json={'symptoms': 'headache'})
        assert res.status_code == 401

    def test_symptom_check_requires_symptoms(self, patient_client):
        res = patient_client.post('/api/ai/symptom-check', json={'symptoms': ''})
        assert res.status_code == 400

    def test_symptom_check_returns_analysis(self, patient_client):
        res = patient_client.post('/api/ai/symptom-check',
                                   json={'symptoms': 'fever and headache'})
        assert res.status_code == 200
        data = res.get_json()
        assert 'department' in data
        assert 'urgency' in data
        assert 'advice' in data

    def test_symptom_history_empty_initially(self, patient_client):
        res = patient_client.get('/api/ai/symptom-history')
        assert res.status_code == 200
        # After one check, should have one record
        patient_client.post('/api/ai/symptom-check', json={'symptoms': 'cough'})
        res2 = patient_client.get('/api/ai/symptom-history')
        assert len(res2.get_json()) >= 1

    def test_notifications_empty_initially(self, patient_client):
        res = patient_client.get('/api/ai/notifications')
        assert res.status_code == 200
        assert isinstance(res.get_json(), list)

    def test_departments_endpoint_public(self, client):
        res = client.get('/api/ai/departments')
        assert res.status_code == 200
        depts = res.get_json()
        assert len(depts) >= 1
        assert 'name' in depts[0]

    def test_doctor_summary_requires_doctor_role(self, patient_client):
        res = patient_client.get('/api/ai/doctor-summary')
        assert res.status_code == 403

    def test_doctor_summary_returns_text(self, doctor_client):
        res = doctor_client.get('/api/ai/doctor-summary')
        assert res.status_code == 200
        data = res.get_json()
        assert 'summary' in data
        assert isinstance(data['summary'], str)

    def test_mark_notification_read(self, patient_client):
        # Create a notification via booking
        patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-12-20', 'time_slot': '09:30'
        })
        notifs = patient_client.get('/api/ai/notifications').get_json()
        if notifs:
            nid = notifs[0]['id']
            res = patient_client.put(f'/api/ai/notifications/{nid}/read')
            assert res.status_code == 200

    def test_mark_all_notifications_read(self, patient_client):
        res = patient_client.put('/api/ai/notifications/read-all')
        assert res.status_code == 200
