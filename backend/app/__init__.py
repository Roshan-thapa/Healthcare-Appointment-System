import os
from flask import Flask, send_from_directory, jsonify
from .config.settings import config
from .database.db import close_db, init_db


def create_app(config_name: str = None) -> Flask:
    config_name = config_name or os.getenv('FLASK_ENV', 'development')

    # Resolve the project root (2 levels up from backend/app/)
    root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..')
    )
    frontend_folder = os.path.join(root, 'frontend')

    app = Flask(
        __name__,
        static_folder=frontend_folder,
        static_url_path=''
    )

    app.config.from_object(config.get(config_name, config['default']))

    # Ensure required directories exist
    for d in ['backend/app/static/temp', 'backend/app/static/uploads',
              'backend/app/static/reports', 'backend/uploads', 'backend/logs']:
        os.makedirs(os.path.join(root, d), exist_ok=True)

    # ── Teardown ─────────────────────────────────────────────────────────────
    app.teardown_appcontext(close_db)

    # ── Middleware ────────────────────────────────────────────────────────────
    from .middleware.auth_middleware import register_middleware
    register_middleware(app)

    # ── Blueprints ───────────────────────────────────────────────────────────
    from .routes import (auth_bp, patient_bp, doctor_bp, appointment_bp,
                         admin_bp, queue_bp, ai_bp)
    for bp in (auth_bp, patient_bp, doctor_bp, appointment_bp,
               admin_bp, queue_bp, ai_bp):
        app.register_blueprint(bp)

    # ── Frontend serving ─────────────────────────────────────────────────────
    @app.route('/')
    def index():
        return send_from_directory(frontend_folder, 'index.html')

    @app.route('/pages/<path:filename>')
    def pages(filename):
        return send_from_directory(os.path.join(frontend_folder, 'pages'), filename)

    @app.route('/assets/<path:filename>')
    def assets(filename):
        return send_from_directory(os.path.join(frontend_folder, 'assets'), filename)


    @app.route('/favicon.ico')
    def favicon():
        return send_from_directory(frontend_folder, 'favicon.ico',
                                   mimetype='image/vnd.microsoft.icon')

    # ── Health check ─────────────────────────────────────────────────────────
    @app.route('/api/health')
    def health():
        return jsonify({'status': 'ok', 'message': 'Smart Healthcare System Running'})

    # ── Error handlers ───────────────────────────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'error': 'Resource not found'}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({'error': 'Internal server error'}), 500

    # ── Init DB ──────────────────────────────────────────────────────────────
    init_db(app)

    return app
