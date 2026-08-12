"""
AI Slot Recommender – suggests best appointment slots
based on availability, peak hours, and patient preference.
"""
from datetime import datetime


PEAK_HOURS = {'09:00', '09:15', '09:30', '10:00', '10:15',
              '16:30', '16:45', '17:00'}

PREFERRED_HOURS = {'10:30', '10:45', '11:00', '11:15',
                   '14:00', '14:15', '14:30', '14:45'}


def recommend_best_slot(available_slots: list, booked_slots: list = None) -> dict:
    """
    Recommend the best slot from available_slots.
    Prefers mid-morning and early-afternoon, avoids peak times.
    Returns dict with recommended slot and reasoning.
    """
    booked = set(booked_slots or [])
    free = [s for s in available_slots if s not in booked]

    if not free:
        return {'slot': None, 'reason': 'No available slots for this date.'}

    # Score each slot
    def score(slot):
        if slot in PEAK_HOURS:
            return 0
        if slot in PREFERRED_HOURS:
            return 3
        try:
            t = datetime.strptime(slot, '%H:%M')
            if 10 <= t.hour < 12:
                return 2
            if 14 <= t.hour < 16:
                return 2
            return 1
        except Exception:
            return 1

    best = max(free, key=score)
    s = score(best)
    reason = (
        'Mid-morning slot recommended – typically low wait time.'
        if s == 2 else
        'Optimal slot with minimal expected crowding.'
        if s == 3 else
        'Best available slot based on current schedule.'
    )
    return {'slot': best, 'reason': reason, 'all_free': free}
