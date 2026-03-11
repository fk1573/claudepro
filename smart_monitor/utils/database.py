import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config


def _get_connection():
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT NOT NULL,
            confidence REAL,
            image_path TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


def register_user(username, password):
    conn = _get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
        if cursor.fetchone():
            conn.close()
            return False, '用户名已存在'
        password_hash = generate_password_hash(password)
        cursor.execute(
            'INSERT INTO users (username, password_hash) VALUES (?, ?)',
            (username, password_hash)
        )
        conn.commit()
        conn.close()
        return True, '注册成功'
    except Exception as e:
        conn.close()
        return False, str(e)


def verify_user(username, password):
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT password_hash FROM users WHERE username = ?', (username,)
    )
    row = cursor.fetchone()
    conn.close()
    if row is None:
        return False, '用户名或密码错误'
    if check_password_hash(row['password_hash'], password):
        return True, '登录成功'
    return False, '用户名或密码错误'


def save_alert(alert_type, confidence, image_path):
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO alerts (alert_type, confidence, image_path) VALUES (?, ?, ?)',
        (alert_type, confidence, image_path)
    )
    conn.commit()
    alert_id = cursor.lastrowid
    conn.close()
    return alert_id


def get_alerts(page=1, per_page=20, alert_type=None):
    conn = _get_connection()
    cursor = conn.cursor()

    where_clause = ''
    params = []
    if alert_type:
        where_clause = 'WHERE alert_type = ?'
        params.append(alert_type)

    cursor.execute(
        f'SELECT COUNT(*) as cnt FROM alerts {where_clause}', params
    )
    total = cursor.fetchone()['cnt']

    offset = (page - 1) * per_page
    cursor.execute(
        f'SELECT * FROM alerts {where_clause} ORDER BY timestamp DESC LIMIT ? OFFSET ?',
        params + [per_page, offset]
    )
    rows = cursor.fetchall()
    records = [dict(row) for row in rows]
    conn.close()
    return records, total
