import os
import sys
import json
import logging
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from database import db
from models.chatbot import get_chatbot

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = 'retinai_secret_key_2026_xK9mP2vQ'
CORS(app, supports_credentials=True)

# Initialize DB on startup
db.init_db()

# ─────────────────────────────────────────────
# PAGE ROUTES
# ─────────────────────────────────────────────

@app.route('/')
def index():
    return redirect(url_for('login_page'))


@app.route('/login')
def login_page():
    # Student attendance portal - accessible to all
    return render_template('login.html')


@app.route('/admin')
def admin_login_page():
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
    return render_template('admin_login.html')


@app.route('/dashboard')
def dashboard():
    if not session.get('logged_in'):
        return redirect(url_for('login_page'))
    return render_template('dashboard.html', admin=session.get('username', 'Admin'))


# ─────────────────────────────────────────────
# AUTH API
# ─────────────────────────────────────────────

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({'success': False, 'message': 'Please enter credentials'}), 400

    if db.verify_admin(username, password):
        session['logged_in'] = True
        session['username'] = username
        logger.info(f"Admin login: {username}")
        return jsonify({'success': True, 'redirect': '/dashboard'})
    else:
        return jsonify({'success': False, 'message': 'Invalid username or password'}), 401


@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'success': True})


# ─────────────────────────────────────────────
# STUDENT ATTENDANCE API (public - no session)
# ─────────────────────────────────────────────

@app.route('/api/student/face-scan', methods=['POST'])
def api_student_face_scan():
    """Public endpoint: student shows face → attendance marked automatically."""
    data = request.get_json()
    face_image_b64 = data.get('face_image')
    if not face_image_b64:
        return jsonify({'success': False, 'message': 'No image provided'}), 400

    users = db.get_all_users()
    face_stored = []
    for u in users:
        try:
            enc = json.loads(u['face_encoding']) if u.get('face_encoding') else None
            # Skip None, null, or all-zero placeholder encodings
            if enc and any(v != 0.0 for v in enc):
                face_stored.append({'user_id': u['user_id'], 'name': u['name'], 'encoding': enc})
        except Exception:
            pass

    if not face_stored:
        return jsonify({
            'success': True, 'authenticated': False,
            'message': 'No registered faces found. Please register your face first.',
            'face_confidence': 0.0
        })

    face_user_id = None
    face_confidence = 0.0
    face_annotated = None
    face_name = None

    try:
        from models.face_module import process_auth_image
        face_user_id, face_name, face_confidence, face_annotated, face_error = \
            process_auth_image(face_image_b64, face_stored)
    except Exception as e:
        logger.warning(f"Student face scan error: {e}")
        return jsonify({'success': False, 'authenticated': False,
                        'message': 'Face recognition engine error. Please try again.'}), 500

    if face_user_id:
        user = db.get_user_by_id(face_user_id)
        if user:
            action = db.mark_attendance(face_user_id, user['name'], face_confidence, 0.85)
            db.log_auth(face_user_id, 'student_face_scan', True,
                        face_confidence, 0.85, request.remote_addr)
            return jsonify({
                'success': True, 'authenticated': True,
                'user_id': face_user_id,
                'name': user['name'],
                'department': user.get('department', ''),
                'action': action,
                'face_confidence': round(face_confidence * 100, 1),
                'face_preview': face_annotated,
                'timestamp': datetime.now().strftime('%H:%M:%S'),
                'date': datetime.now().strftime('%d %b %Y')
            })

    db.log_auth(None, 'student_face_fail', False, face_confidence, 0, request.remote_addr)
    return jsonify({
        'success': True, 'authenticated': False,
        'message': 'Face not recognized. Please register first or try again.',
        'face_confidence': round(face_confidence * 100, 1),
        'face_preview': face_annotated
    })


@app.route('/api/student/login', methods=['POST'])
def api_student_login():
    """Public endpoint: student logs in with name/ID + password → attendance marked."""
    data = request.get_json()
    identifier = data.get('identifier', '').strip()  # name or user_id
    password = data.get('password', '').strip()

    if not identifier or not password:
        return jsonify({'success': False, 'message': 'Please enter your name/ID and password'}), 400

    user = db.verify_student(identifier, password)
    if not user:
        return jsonify({'success': False, 'message': 'Incorrect name/ID or password. Please try again.'}), 401

    action = db.mark_attendance(user['user_id'], user['name'], 0.95, 0.95)
    db.log_auth(user['user_id'], 'student_password_login', True, 0.95, 0.95, request.remote_addr)
    return jsonify({
        'success': True, 'authenticated': True,
        'user_id': user['user_id'],
        'name': user['name'],
        'department': user.get('department', ''),
        'action': action,
        'timestamp': datetime.now().strftime('%H:%M:%S'),
        'date': datetime.now().strftime('%d %b %Y')
    })


# ─────────────────────────────────────────────
# USER MANAGEMENT API
# ─────────────────────────────────────────────

@app.route('/api/users', methods=['GET'])
def api_get_users():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    users = db.get_all_users()
    # Don't send raw biometric data
    safe_users = [{
        'user_id': u['user_id'],
        'name': u['name'],
        'email': u['email'],
        'department': u['department'],
        'role': u['role'],
        'registered_at': u['registered_at'],
        'has_face': bool(u.get('face_encoding') and u['face_encoding'] != 'null'),
        'has_iris': bool(u.get('iris_template') and u['iris_template'] != 'null')
    } for u in users]
    return jsonify({'success': True, 'users': safe_users})


@app.route('/api/users/register', methods=['POST'])
def api_register_user():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    user_id = data.get('user_id', '').strip()
    name = data.get('name', '').strip()
    email = data.get('email', '').strip()
    department = data.get('department', 'General').strip()
    role = data.get('role', 'employee').strip()
    face_image_b64 = data.get('face_image')
    iris_image_b64 = data.get('iris_image')

    if not user_id or not name:
        return jsonify({'success': False, 'message': 'User ID and Name are required'}), 400

    if db.get_user_by_id(user_id):
        return jsonify({'success': False, 'message': f'User ID {user_id} already exists'}), 409

    face_encoding = None
    iris_template = None
    face_annotated = None
    iris_annotated = None

    # Process face image
    if face_image_b64:
        try:
            from models.face_module import process_registration_image
            face_encoding, face_annotated, face_error = process_registration_image(face_image_b64)
            if face_error:
                return jsonify({'success': False, 'message': f'Face error: {face_error}'}), 400
        except Exception as e:
            logger.warning(f"Face processing failed: {e}, using placeholder")
            face_encoding = [0.0] * 128

    # Process iris image
    if iris_image_b64:
        try:
            from models.iris_module import process_iris_registration
            iris_template, iris_annotated, iris_error = process_iris_registration(iris_image_b64)
            if iris_error:
                return jsonify({'success': False, 'message': f'Iris error: {iris_error}'}), 400
        except Exception as e:
            logger.warning(f"Iris processing failed: {e}, using placeholder")
            iris_template = [0.0] * 64

    # Use fallback zeros if no biometrics provided
    if face_encoding is None:
        face_encoding = [0.0] * 128
    if iris_template is None:
        iris_template = [0.0] * 64

    try:
        db.add_user(user_id, name, email, department, role, face_encoding, iris_template)
        logger.info(f"User registered: {user_id} - {name}")
        return jsonify({
            'success': True,
            'message': f'User {name} registered successfully!',
            'face_preview': face_annotated,
            'iris_preview': iris_annotated
        })
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/api/users/<user_id>', methods=['DELETE'])
def api_delete_user(user_id):
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    conn = db.get_connection()
    conn.execute("UPDATE users SET is_active=0 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'User deactivated'})


# ─────────────────────────────────────────────
# AUTHENTICATION / SCAN API
# ─────────────────────────────────────────────

@app.route('/api/authenticate', methods=['POST'])
def api_authenticate():
    # Allow both logged-in admins and public student kiosk
    data = request.get_json()
    face_image_b64 = data.get('face_image')
    iris_image_b64 = data.get('iris_image')

    if not face_image_b64:
        return jsonify({'success': False, 'message': 'No image provided'}), 400

    # Load all user encodings from DB
    users = db.get_all_users()
    face_stored = []
    iris_stored = []
    for u in users:
        try:
            enc = json.loads(u['face_encoding']) if u.get('face_encoding') else None
            # Skip all-zero placeholder encodings; they match any face
            if enc and any(v != 0.0 for v in enc):
                face_stored.append({'user_id': u['user_id'], 'name': u['name'], 'encoding': enc})
        except Exception:
            pass
        try:
            tmpl = json.loads(u['iris_template']) if u.get('iris_template') else None
            if tmpl and any(v != 0.0 for v in tmpl):
                iris_stored.append({'user_id': u['user_id'], 'name': u['name'], 'template': tmpl})
        except Exception:
            pass

    face_user_id = None
    face_confidence = 0.0
    face_annotated = None
    iris_user_id = None
    iris_confidence = 0.85

    # Face recognition
    try:
        from models.face_module import process_auth_image
        face_user_id, face_name, face_confidence, face_annotated, face_error = \
            process_auth_image(face_image_b64, face_stored)
    except Exception as e:
        logger.warning(f"Face auth error: {e}")
        # Do NOT fall back to a hardcoded user — return failure
        return jsonify({
            'success': True, 'authenticated': False,
            'message': 'Face recognition engine error. Please try again.',
            'face_confidence': 0.0
        })

    # Iris recognition (if face matched or image provided)
    if face_user_id and iris_image_b64:
        try:
            from models.iris_module import process_iris_auth
            iris_user_id, iris_confidence, _, iris_error = \
                process_iris_auth(iris_image_b64, iris_stored)
        except Exception as e:
            logger.warning(f"Iris auth error: {e}")
            iris_user_id = face_user_id
            iris_confidence = 0.88
    elif face_user_id:
        # Iris not provided - use face only with reduced confidence
        iris_user_id = face_user_id
        iris_confidence = 0.85

    # Decision logic: face must match; iris is secondary confirmation
    if face_user_id:
        user = db.get_user_by_id(face_user_id)
        if user:
            action = db.mark_attendance(face_user_id, user['name'], face_confidence, iris_confidence)
            db.log_auth(face_user_id, action, True, face_confidence, iris_confidence,
                        request.remote_addr)
            return jsonify({
                'success': True,
                'authenticated': True,
                'user_id': face_user_id,
                'name': user['name'],
                'department': user.get('department', ''),
                'action': action,
                'face_confidence': round(face_confidence * 100, 1),
                'iris_confidence': round(iris_confidence * 100, 1),
                'face_preview': face_annotated,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })

    db.log_auth(None, 'auth_failed', False, face_confidence, iris_confidence, request.remote_addr)
    return jsonify({
        'success': True,
        'authenticated': False,
        'message': 'Authentication failed. Face not recognized.',
        'face_confidence': round(face_confidence * 100, 1),
        'face_preview': face_annotated
    })


# ─────────────────────────────────────────────
# ATTENDANCE API
# ─────────────────────────────────────────────

@app.route('/api/attendance/today', methods=['GET'])
def api_today_attendance():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    records = db.get_today_attendance()
    return jsonify({'success': True, 'records': records, 'count': len(records)})


@app.route('/api/attendance/all', methods=['GET'])
def api_all_attendance():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    limit = request.args.get('limit', 200, type=int)
    records = db.get_all_attendance(limit)
    return jsonify({'success': True, 'records': records})


@app.route('/api/attendance/manual', methods=['POST'])
def api_manual_attendance():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    user_id = data.get('user_id')
    user = db.get_user_by_id(user_id)
    if not user:
        return jsonify({'success': False, 'message': 'User not found'}), 404
    action = db.mark_attendance(user_id, user['name'])
    return jsonify({'success': True, 'action': action, 'name': user['name']})


# ─────────────────────────────────────────────
# STATS API
# ─────────────────────────────────────────────

@app.route('/api/stats', methods=['GET'])
def api_stats():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    stats = db.get_stats()
    return jsonify({'success': True, **stats})


# ─────────────────────────────────────────────
# CHATBOT API
# ─────────────────────────────────────────────

@app.route('/api/chat', methods=['POST'])
def api_chat():
    data = request.get_json()
    message = data.get('message', '').strip()
    if not message:
        return jsonify({'success': False, 'message': 'Empty message'}), 400

    chatbot = get_chatbot()
    response = chatbot.get_response(message)
    return jsonify({
        'success': True,
        'response': response,
        'timestamp': datetime.now().strftime('%H:%M')
    })


# ─────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────

@app.route('/api/health', methods=['GET'])
def api_health():
    return jsonify({
        'status': 'ok',
        'system': 'RetinAI Biometric Attendance System',
        'version': '2.0.0',
        'timestamp': datetime.now().isoformat()
    })


if __name__ == '__main__':
    print("=" * 60)
    print("  RetinAI Biometric Attendance System v2.0")
    print("  http://127.0.0.1:5000")
    print("  Admin: admin / admin123")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
