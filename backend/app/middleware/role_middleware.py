"""
backend/app/middleware/role_middleware.py
Role-based access helpers used in route decorators.
"""
from flask import session, jsonify
from functools import wraps


ROLE_REDIRECT = {
    'patient': '/pages/patient/dashboard.html',
    'doctor':  '/pages/doctor/dashboard.html',
    'admin':   '/pages/admin/dashboard.html',
}


def require_role(*allowed_roles):
    """
    Decorator factory that restricts a route to specific roles.
    Returns 401 if not authenticated, 403 if wrong role.

    Usage:
        @require_role('admin', 'doctor')
        def my_route(): ...
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if 'user_id' not in session:
                return jsonify({'error': 'Authentication required',
                                'redirect': '/pages/auth/login.html'}), 401
            if session.get('role') not in allowed_roles:
                return jsonify({'error': 'Permission denied',
                                'your_role': session.get('role'),
                                'required': list(allowed_roles)}), 403
            return f(*args, **kwargs)
        return wrapped
    return decorator
