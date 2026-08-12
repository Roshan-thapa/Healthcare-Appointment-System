"""
tests/test_reminders.py
Tests for the AI reminder generator and notification system.
Run: python -m pytest tests/test_reminders.py -v
"""
import pytest


# ─── Reminder Generator unit tests ────────────────────────────

class TestReminderGenerator:
    """Test fallback reminder generation (no Gemini key required)."""

    def _gen(self, rtype='appointment'):
        from backend.app.ai.reminder_generator import _generate_fallback
        return _generate_fallback(
            patient_name='Hari Bahadur',
            doctor_name='Dr. Ramesh Sharma',
            department='General Physician',
            date='2026-06-15',
            time='10:00',
            reminder_type=rtype
        )

    def test_reminder_contains_patient_name(self):
        msg = self._gen()
        assert 'Hari Bahadur' in msg

    def test_reminder_contains_doctor_name(self):
        msg = self._gen()
        assert 'Dr. Ramesh Sharma' in msg

    def test_reminder_contains_date(self):
        msg = self._gen()
        assert '2026-06-15' in msg

    def test_reminder_contains_time(self):
        msg = self._gen()
        assert '10:00' in msg

    def test_reminder_type_appointment(self):
        msg = self._gen('appointment')
        assert 'appointment' in msg.lower()

    def test_reminder_type_followup(self):
        msg = self._gen('followup')
        assert 'followup' in msg.lower()

    def test_reminder_type_medication(self):
        msg = self._gen('medication')
        assert 'medication' in msg.lower()

    def test_reminder_is_non_empty_string(self):
        msg = self._gen()
        assert isinstance(msg, str) and len(msg) > 20

    def test_generate_reminder_uses_fallback_without_key(self):
        """Without GEMINI_API_KEY set, generate_reminder must still return text."""
        import os
        os.environ.pop('GEMINI_API_KEY', None)
        from backend.app.ai.reminder_generator import generate_reminder
        msg = generate_reminder(
            'Maya Devi', 'Dr. Sita Thapa', 'ENT', '2026-07-01', '11:30'
        )
        assert isinstance(msg, str) and len(msg) > 10


# ─── AI Summary unit tests ────────────────────────────────────

class TestAISummaryService:

    def test_empty_appointments_returns_message(self):
        from backend.app.ai.ai_summary_service import generate_daily_summary
        result = generate_daily_summary('Dr. Test', '2026-06-01', [])
        assert 'No appointments' in result

    def test_summary_mentions_doctor_name(self):
        from backend.app.ai.ai_summary_service import _generate_fallback
        result = _generate_fallback('Ramesh', '2026-06-01', 5, ['General'])
        assert 'Ramesh' in result

    def test_summary_mentions_appointment_count(self):
        from backend.app.ai.ai_summary_service import _generate_fallback
        result = _generate_fallback('Test', '2026-06-01', 7, ['ENT'])
        assert '7' in result

    def test_empty_patient_history_message(self):
        from backend.app.ai.ai_summary_service import generate_patient_summary
        result = generate_patient_summary('Test Patient', [])
        assert 'no appointment' in result.lower()

    def test_patient_summary_mentions_name(self):
        from backend.app.ai.ai_summary_service import generate_patient_summary
        appointments = [
            {'appointment_date': '2026-05-01', 'doctor_name': 'Dr. A'},
            {'appointment_date': '2026-04-01', 'doctor_name': 'Dr. B'},
        ]
        result = generate_patient_summary('Suman KC', appointments)
        assert 'Suman KC' in result

    def test_patient_summary_mentions_visit_count(self):
        from backend.app.ai.ai_summary_service import generate_patient_summary
        appts = [{'appointment_date': f'2026-0{i}-01', 'doctor_name': 'Dr. X'}
                 for i in range(1, 6)]
        result = generate_patient_summary('Patient', appts)
        assert '5' in result


# ─── Notification API tests ───────────────────────────────────

class TestNotificationAPI:

    def test_booking_creates_notification(self, patient_client):
        patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-12-01', 'symptoms': 'Test symptoms', 'time_slot': '10:00'
        })
        res   = patient_client.get('/api/ai/notifications')
        notifs = res.get_json()
        assert any('Appointment' in n['title'] or 'Request' in n['title'] for n in notifs)

    def test_cancellation_creates_notification(self, patient_client):
        book = patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-12-02', 'symptoms': 'Test symptoms', 'time_slot': '11:00'
        })
        if book.status_code != 201:
            pytest.skip('Booking failed')
        appt_id = book.get_json()['appointment_id']
        patient_client.put(f'/api/appointments/{appt_id}/cancel')
        notifs = patient_client.get('/api/ai/notifications').get_json()
        assert any('Cancel' in n['title'] for n in notifs)

    def test_ai_reminder_endpoint_creates_notification(self, patient_client):
        book = patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-12-03', 'symptoms': 'Test symptoms', 'time_slot': '14:00'
        })
        if book.status_code != 201:
            pytest.skip('Booking failed')
        appt_id = book.get_json()['appointment_id']
        res = patient_client.get(f'/api/ai/reminder/{appt_id}')
        assert res.status_code == 200
        assert 'reminder' in res.get_json()

        notifs = patient_client.get('/api/ai/notifications').get_json()
        assert any('Reminder' in n['title'] for n in notifs)

    def test_unread_count_decreases_after_mark_read(self, patient_client):
        # Create notification via booking
        patient_client.post('/api/appointments/book', json={
            'doctor_id': 1, 'date': '2026-12-04', 'symptoms': 'Test symptoms', 'time_slot': '15:00'
        })
        notifs = patient_client.get('/api/ai/notifications').get_json()
        unread_before = sum(1 for n in notifs if not n['is_read'])

        if unread_before > 0:
            nid = next(n['id'] for n in notifs if not n['is_read'])
            patient_client.put(f'/api/ai/notifications/{nid}/read')
            notifs_after = patient_client.get('/api/ai/notifications').get_json()
            unread_after = sum(1 for n in notifs_after if not n['is_read'])
            assert unread_after == unread_before - 1

    def test_mark_all_read_clears_unread(self, patient_client):
        # Create notifications
        for slot in ['09:00', '09:15']:
            patient_client.post('/api/appointments/book', json={
                'doctor_id': 1, 'date': '2026-12-05', 'symptoms': 'Test symptoms', 'time_slot': slot
            })
        patient_client.put('/api/ai/notifications/read-all')
        notifs = patient_client.get('/api/ai/notifications').get_json()
        assert all(n['is_read'] for n in notifs)
