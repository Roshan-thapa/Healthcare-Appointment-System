"""
AI-Powered Smart Healthcare Appointment System
Entry point - run this file to start the application.

Setup:
    1. Copy .env.example to .env and fill in your API keys
    2. pip install -r requirements.txt
    3. python run.py

The app will be available at: http://localhost:5000
"""

import sys
import os

# Add backend directory to path so imports work
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backend'))

from app import create_app

app = create_app()

if __name__ == '__main__':
    print("=" * 60)
    print("  AI-Powered Smart Healthcare Appointment System")
    print("  Running at: http://localhost:5000")
    print("=" * 60)
    app.run(debug=True, port=5000, host='0.0.0.0')
