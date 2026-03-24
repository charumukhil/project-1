import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'retina_system.db')

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()

    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            department TEXT,
            role TEXT DEFAULT 'employee',
            password_hash TEXT,
            face_encoding TEXT,
            iris_template TEXT,
            registered_at TEXT,
            is_active INTEGER DEFAULT 1
        )
    ''')

    # Attendance table
    c.execute('''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            date TEXT NOT NULL,
            time_in TEXT,
            time_out TEXT,
            status TEXT DEFAULT 'Present',
            auth_method TEXT DEFAULT 'face+iris',
            confidence REAL DEFAULT 0.0,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    ''')

    # Auth logs table
    c.execute('''
        CREATE TABLE IF NOT EXISTS auth_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            timestamp TEXT NOT NULL,
            action TEXT NOT NULL,
            success INTEGER DEFAULT 0,
            face_score REAL DEFAULT 0.0,
            iris_score REAL DEFAULT 0.0,
            ip_address TEXT
        )
    ''')

    # System admins table
    c.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT
        )
    ''')

    # Create default admin if not exists
    import hashlib
    default_pw = hashlib.sha256('admin123'.encode()).hexdigest()
    c.execute("INSERT OR IGNORE INTO admins (username, password_hash, created_at) VALUES (?, ?, ?)",
              ('admin', default_pw, datetime.now().isoformat()))

    # Insert demo users with default passwords (user_id as default password)
    demo_face = json.dumps([0.0] * 128)
    demo_iris = json.dumps([0.0] * 64)
    now = datetime.now().isoformat()

    def _pw(p): return hashlib.sha256(p.encode()).hexdigest()

    demo_users = [
        ('USR001', 'Alice Johnson', 'alice@retinai.com', 'Engineering', 'employee', _pw('USR001'), demo_face, demo_iris, now),
        ('USR002', 'Bob Smith', 'bob@retinai.com', 'Marketing', 'employee', _pw('USR002'), demo_face, demo_iris, now),
        ('USR003', 'Carol Williams', 'carol@retinai.com', 'HR', 'manager', _pw('USR003'), demo_face, demo_iris, now),
    ]
    for u in demo_users:
        c.execute("""
            INSERT OR IGNORE INTO users (user_id, name, email, department, role, password_hash, face_encoding, iris_template, registered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, u)

    # Insert demo attendance for today
    today = datetime.now().strftime('%Y-%m-%d')
    demo_att = [
        ('USR001', 'Alice Johnson', today, '08:30:00', '17:00:00', 'Present', 'face+iris', 0.97),
        ('USR002', 'Bob Smith', today, '09:15:00', None, 'Present', 'face+iris', 0.94),
        ('USR003', 'Carol Williams', today, '08:00:00', '16:30:00', 'Present', 'face+iris', 0.99),
    ]
    for a in demo_att:
        c.execute("""
            INSERT OR IGNORE INTO attendance (user_id, name, date, time_in, time_out, status, auth_method, confidence)
            SELECT ?, ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM attendance WHERE user_id=? AND date=?)
        """, (*a, a[0], a[2]))

    conn.commit()
    conn.close()
    print(f"[DB] Database initialized at {DB_PATH}")

def get_all_users():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM users WHERE is_active=1 ORDER BY registered_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_user_by_id(user_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def add_user(user_id, name, email, department, role, face_encoding, iris_template, password=None):
    import hashlib
    conn = get_connection()
    now = datetime.now().isoformat()
    pw_hash = hashlib.sha256(password.encode()).hexdigest() if password else hashlib.sha256(user_id.encode()).hexdigest()
    conn.execute("""
        INSERT INTO users (user_id, name, email, department, role, password_hash, face_encoding, iris_template, registered_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, name, email, department, role, pw_hash,
          json.dumps(face_encoding), json.dumps(iris_template), now))
    conn.commit()
    conn.close()

def get_today_attendance():
    conn = get_connection()
    today = datetime.now().strftime('%Y-%m-%d')
    rows = conn.execute(
        "SELECT * FROM attendance WHERE date=? ORDER BY time_in DESC", (today,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_attendance(limit=100):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM attendance ORDER BY date DESC, time_in DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def mark_attendance(user_id, name, face_score=0.9, iris_score=0.9):
    conn = get_connection()
    today = datetime.now().strftime('%Y-%m-%d')
    now_time = datetime.now().strftime('%H:%M:%S')
    existing = conn.execute(
        "SELECT * FROM attendance WHERE user_id=? AND date=?", (user_id, today)
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE attendance SET time_out=? WHERE user_id=? AND date=?",
            (now_time, user_id, today)
        )
        conn.commit()
        conn.close()
        return 'check_out'
    else:
        # Weight: 30% face + 70% iris
        confidence = round(face_score * 0.3 + iris_score * 0.7, 3)
        conn.execute("""
            INSERT INTO attendance (user_id, name, date, time_in, status, auth_method, confidence)
            VALUES (?, ?, ?, ?, 'Present', 'face+iris', ?)
        """, (user_id, name, today, now_time, confidence))
        conn.commit()
        conn.close()
        return 'check_in'

def log_auth(user_id, action, success, face_score=0.0, iris_score=0.0, ip=None):
    conn = get_connection()
    conn.execute("""
        INSERT INTO auth_logs (user_id, timestamp, action, success, face_score, iris_score, ip_address)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, datetime.now().isoformat(), action, 1 if success else 0, face_score, iris_score, ip))
    conn.commit()
    conn.close()

def get_stats():
    conn = get_connection()
    today = datetime.now().strftime('%Y-%m-%d')
    total_users = conn.execute("SELECT COUNT(*) FROM users WHERE is_active=1").fetchone()[0]
    today_present = conn.execute("SELECT COUNT(*) FROM attendance WHERE date=?", (today,)).fetchone()[0]
    total_auth = conn.execute("SELECT COUNT(*) FROM auth_logs").fetchone()[0]
    successful_auth = conn.execute("SELECT COUNT(*) FROM auth_logs WHERE success=1").fetchone()[0]
    accuracy = round((successful_auth / total_auth * 100) if total_auth > 0 else 98.5, 1)
    conn.close()
    return {
        'total_users': total_users,
        'today_present': today_present,
        'accuracy': accuracy,
        'total_auth': total_auth
    }

def verify_admin(username, password):
    import hashlib
    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM admins WHERE username=? AND password_hash=?", (username, pw_hash)
    ).fetchone()
    conn.close()
    return bool(row)

def verify_student(user_id_or_name, password):
    """Verify a student by user_id or name + password. Returns user dict or None."""
    import hashlib
    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    conn = get_connection()
    # Try matching by user_id first, then by name (case-insensitive)
    row = conn.execute(
        "SELECT * FROM users WHERE is_active=1 AND password_hash=? AND (user_id=? OR LOWER(name)=LOWER(?))",
        (pw_hash, user_id_or_name, user_id_or_name)
    ).fetchone()
    conn.close()
    return dict(row) if row else None

def get_user_by_name(name):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE LOWER(name)=LOWER(?) AND is_active=1", (name,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None

if __name__ == '__main__':
    init_db()
