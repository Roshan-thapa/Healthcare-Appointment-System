# Models Layer

This directory contains reusable data-access helper functions for each entity
(appointments, doctors, patients, etc.).

## Status

These modules are **defined but not yet imported** by the route files — all
routes currently perform DB queries inline. The model functions here are
correct and tested; wiring them in is a planned refactor to reduce duplication.

## How to use

Instead of writing raw SQL in a route:

```python
# ❌ Inline SQL in a route file
rows = db.execute("SELECT ... FROM appointments WHERE patient_id=?", (pid,)).fetchall()
```

Import the model helper:

```python
# ✅ Use the model layer
from ..models.appointment_model import get_patient_appointments
rows = get_patient_appointments(patient_id)
```

## Files

| File | Entity |
|------|--------|
| `appointment_model.py` | Appointments CRUD helpers |
| `doctor_model.py` | Doctor profile helpers |
| `patient_model.py` | Patient profile helpers |
| `user_model.py` | User auth helpers |
| `notification_model.py` | Notification helpers |
| `queue_model.py` | Queue token helpers |
