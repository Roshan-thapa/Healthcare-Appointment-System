# AI-Powered Smart Healthcare Appointment System

A full-stack web application for managing hospital appointments with AI-powered features
including symptom analysis, smart slot recommendations, queue token management, and
personalized reminders — built for the Nepalese healthcare context.

**Project by:** Avishek Paudel · Bibek Thapa · Roshan Thapa Chhetri · Sabin Tiwari  
**Institution:** Pokhara University, School of Engineering — May 2026

---

## Features

| Feature | Description |
|---|---|
| AI Symptom Checker | Analyzes symptoms via Gemini API → suggests department & urgency |
| AI Slot Recommendation | Recommends best time slot to minimize wait |
| Queue Token System | Digital token + real-time wait time prediction |
| Smart Reminders | AI-generated personalized appointment reminders |
| Doctor AI Briefing | Daily AI summary for doctors |
| Role-based Dashboards | Separate views for Patient, Doctor, and Admin |
| Rural-friendly UI | Lightweight, mobile-first, low-bandwidth compatible |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, Flask 3.0 |
| Database | SQLite (via sqlite3) |
| AI | Google Gemini 1.5 Flash API |
| Frontend | HTML5, CSS3, Vanilla JS |
| UI Icons | Font Awesome 6 |
| Charts | Chart.js 4 |
| Auth | Flask Sessions + Werkzeug password hashing |

---

## Quick Setup

### 1 — Clone / Download
```bash
git clone https://github.com/your-repo/ai-smart-healthcare-system.git
cd ai-smart-healthcare-system
```

### 2 — Create & activate virtual environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3 — Install dependencies
```bash
pip install -r requirements.txt
```

### 4 — Configure environment
```bash
# Copy the example file
cp .env.example .env

# Open .env and set:
#   SECRET_KEY=any_random_string
#   GEMINI_API_KEY=your_key_from_aistudio.google.com
```

### 5 — Run the application
```bash
python run.py
```

Open your browser at **http://localhost:5000**

---

## Demo Accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@healthcare.np | admin123 |
| Doctor | ramesh@healthcare.np | ramesh123 |
| Doctor | sita@healthcare.np | sita123 |
| Patient | hari@gmail.com | hari123 |
| Patient | maya@gmail.com | maya123 |

---

## Project Structure

```
ai-smart-healthcare-system/
├── run.py                          # Entry point
├── requirements.txt
├── .env.example
├── backend/
│   └── app/
│       ├── __init__.py             # Flask app factory
│       ├── config/settings.py
│       ├── database/
│       │   ├── db.py
│       │   ├── schema.sql
│       │   └── seed_data.py
│       ├── routes/                 # All API endpoints
│       ├── ai/                     # Gemini AI modules
│       ├── utils/                  # Helpers, security, tokens
│       └── static/
├── frontend/
│   ├── index.html                  # Landing page
│   ├── assets/css/ & js/
│   └── pages/
│       ├── auth/   (login, register)
│       ├── patient/ (dashboard, booking, appointments, queue, symptom checker)
│       ├── doctor/  (dashboard, appointments, schedule, patients, reports)
│       └── admin/   (dashboard, doctors, patients, reports, analytics)
└── tests/
```

---

## Getting a Free Gemini API Key

1. Visit https://aistudio.google.com/
2. Sign in with a Google account
3. Click **Get API Key** → **Create API key**
4. Copy the key into your `.env` file as `GEMINI_API_KEY=...`

The system works without a Gemini key using rule-based fallback logic.

---

## API Endpoints Summary

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/auth/register | Register new user |
| POST | /api/auth/login | Login |
| POST | /api/auth/logout | Logout |
| GET | /api/doctor/list | List all available doctors |
| GET | /api/appointments/available-slots | Get free slots |
| POST | /api/appointments/book | Book appointment |
| PUT | /api/appointments/:id/cancel | Cancel appointment |
| GET | /api/queue/status/:appt_id | Get queue status |
| POST | /api/ai/symptom-check | AI symptom analysis |
| GET | /api/ai/reminder/:appt_id | Generate AI reminder |
| GET | /api/ai/doctor-summary | Doctor daily AI briefing |
| GET | /api/admin/analytics | Analytics data |
