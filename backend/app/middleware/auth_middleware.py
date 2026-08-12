"""
backend/app/middleware/auth_middleware.py
Request-level authentication middleware helpers.
"""
from flask import request, jsonify, session, g


def load_current_user():
    """
    Before-request hook: load the current user from session into flask.g
    so any route can access g.current_user without hitting the DB.
    """
    g.current_user = None
    if 'user_id' in session:
        g.current_user = {
            'id':         session['user_id'],
            'name':       session.get('user_name'),
            'role':       session.get('role'),
            'email':      session.get('email'),
            'profile_id': session.get('profile_id'),
        }


def register_middleware(app):
    """Register all middleware hooks on the Flask app."""
    app.before_request(load_current_user)
