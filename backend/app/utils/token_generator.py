import random
import string
from datetime import datetime


def generate_queue_token() -> str:
    """Generate a queue token like Q-4A7."""
    letters = random.choices(string.ascii_uppercase, k=2)
    digits  = random.choices(string.digits, k=2)
    return 'Q-' + ''.join(letters) + ''.join(digits)


def generate_token_for_date(doctor_id: int, date: str, position: int) -> str:
    """Generate a predictable token based on doctor/date/position."""
    return f"Q{doctor_id:02d}-{position:03d}"
