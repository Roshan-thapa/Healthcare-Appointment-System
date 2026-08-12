from datetime import datetime
from flask import Blueprint, request, jsonify
from ..database.db import get_db
from ..utils.security import login_required, role_required
from ..utils.helpers import rows_to_dict, row_to_dict
from ..ai.wait_time_predictor import predict_wait_time

queue_bp = Blueprint('queue', __name__, url_prefix='/api/queue')


@queue_bp.route('/status/<int:appt_id>', methods=['GET'])
@login_required
def queue_status(appt_id):
    db  = get_db()
    row = db.execute(
        """SELECT qt.*, a.appointment_date, a.time_slot, a.status as appt_status,
                  u.name as doctor_name, dep.name as department
           FROM queue_tokens qt
           JOIN appointments a ON a.id=qt.appointment_id
           JOIN doctors d ON d.id=a.doctor_id
           JOIN users u ON u.id=d.user_id
           LEFT JOIN departments dep ON dep.id=d.department_id
           WHERE qt.appointment_id=?""",
        (appt_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'Queue record not found'}), 404

    prediction = predict_wait_time(row['queue_position'] or 1)
    result = row_to_dict(row)
    result.update(prediction)
    return jsonify(result)


@queue_bp.route('/doctor/<int:doc_id>/today', methods=['GET'])
@login_required
def doctor_queue_today(doc_id):
    """Live queue for a doctor on a given date (defaults to today)."""
    db   = get_db()
    date = request.args.get('date')

    if date:
        # Validate format strictly so it can never be anything other than
        # a plain YYYY-MM-DD string before it touches the database.
        try:
            datetime.strptime(date, '%Y-%m-%d')
        except ValueError:
            return jsonify({'error': 'date must be in YYYY-MM-DD format'}), 400
        date_clause = "a.appointment_date=?"
        args = (doc_id, date)
    else:
        date_clause = "a.appointment_date=date('now')"
        args = (doc_id,)

    rows = db.execute(
        f"""SELECT qt.token_number, qt.queue_position, qt.status as queue_status,
                   a.time_slot, u.name as patient_name
            FROM queue_tokens qt
            JOIN appointments a ON a.id=qt.appointment_id
            JOIN patients p ON p.id=a.patient_id
            JOIN users u ON u.id=p.user_id
            WHERE a.doctor_id=? AND {date_clause}
            AND a.status NOT IN ('Cancelled','No-Show')
            ORDER BY qt.queue_position""",
        args
    ).fetchall()
    return jsonify(rows_to_dict(rows))


@queue_bp.route('/<int:token_id>/call', methods=['PUT'])
@role_required('doctor')
def call_patient(token_id):
    db = get_db()
    db.execute("UPDATE queue_tokens SET status='Called' WHERE id=?", (token_id,))
    db.commit()
    return jsonify({'message': 'Patient called'})


@queue_bp.route('/<int:token_id>/complete', methods=['PUT'])
@role_required('doctor')
def complete_token(token_id):
    db = get_db()
    db.execute("UPDATE queue_tokens SET status='Completed' WHERE id=?", (token_id,))
    db.commit()
    return jsonify({'message': 'Token marked complete'})
