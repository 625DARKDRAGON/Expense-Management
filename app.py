from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import sqlite3
import hashlib
import logging
import os
from contextlib import contextmanager
from datetime import datetime, date
from functools import wraps
from werkzeug.exceptions import HTTPException

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'expense_app_secret_key_2024')
CORS(app)

logging.basicConfig(level=logging.INFO)

DB_PATH = os.environ.get('EXPENSE_DB_PATH', 'expense_app.db')


# ── Database Setup ──────────────────────────────────────────
@contextmanager
def get_db():
    """Yield a connection that is always closed, and rolled back on failure."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('debit','credit')),
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                date TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS limits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL,
                daily_limit REAL DEFAULT NULL,
                monthly_limit REAL DEFAULT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
        ''')


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


# ── Request helpers ──────────────────────────────────────────
class ApiError(Exception):
    """Client-facing error carrying the HTTP status to return."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def get_json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError('Request body must be a JSON object')
    return data


def parse_amount(value, field='amount'):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        raise ApiError(f'{field} must be a number')
    if amount != amount or amount in (float('inf'), float('-inf')):
        raise ApiError(f'{field} must be a finite number')
    return amount


def parse_date(value, field='date'):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date().isoformat()
    except (TypeError, ValueError):
        raise ApiError(f'{field} must be in YYYY-MM-DD format')


def wants_json():
    return request.path.startswith('/api/') or request.is_json


# ── Error handlers ───────────────────────────────────────────
@app.errorhandler(ApiError)
def handle_api_error(err):
    return jsonify({'error': err.message}), err.status


@app.errorhandler(HTTPException)
def handle_http_error(err):
    if wants_json():
        return jsonify({'error': err.description}), err.code
    return err


@app.errorhandler(Exception)
def handle_unexpected_error(err):
    app.logger.exception('Unhandled error on %s %s', request.method, request.path)
    if wants_json():
        return jsonify({'error': 'Internal server error'}), 500
    raise err


# ── Page Routes ──────────────────────────────────────────────
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('landing.html')


@app.route('/auth')
def auth():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('auth.html')


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('dashboard.html', user_name=session.get('user_name'))


@app.route('/transactions')
def transactions_page():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('transactions.html', user_name=session.get('user_name'))


@app.route('/debited')
def debited_page():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('debited.html', user_name=session.get('user_name'))


@app.route('/credited')
def credited_page():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('credited.html', user_name=session.get('user_name'))


@app.route('/monthly')
def monthly_page():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('monthly.html', user_name=session.get('user_name'))


@app.route('/limits')
def limits_page():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('limits.html', user_name=session.get('user_name'))


# ── Auth API ─────────────────────────────────────────────────
@app.route('/api/register', methods=['POST'])
def register():
    data = get_json_body()
    name = str(data.get('name', '')).strip()
    email = str(data.get('email', '')).strip().lower()
    password = data.get('password', '')

    if not name or not email or not password:
        raise ApiError('All fields required')
    if len(password) < 6:
        raise ApiError('Password must be at least 6 characters')

    try:
        with get_db() as conn:
            conn.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                         (name, email, hash_password(password)))
    except sqlite3.IntegrityError:
        raise ApiError('Email already exists')
    return jsonify({'message': 'Registered successfully!'})


@app.route('/api/login', methods=['POST'])
def login():
    data = get_json_body()
    email = str(data.get('email', '')).strip().lower()
    password = data.get('password', '')

    if not email or not password:
        raise ApiError('Email and password required')

    with get_db() as conn:
        user = conn.execute('SELECT * FROM users WHERE email=? AND password=?',
                            (email, hash_password(password))).fetchone()

    if not user:
        raise ApiError('Invalid email or password', 401)

    session['user_id'] = user['id']
    session['user_name'] = user['name']
    return jsonify({'message': 'Login successful', 'name': user['name']})


@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out'})


# ── Transactions API ─────────────────────────────────────────
@app.route('/api/transactions', methods=['GET'])
@login_required
def get_transactions():
    with get_db() as conn:
        rows = conn.execute(
            'SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC',
            (session['user_id'],)
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/api/transactions', methods=['POST'])
@login_required
def add_transaction():
    data = get_json_body()
    uid = session['user_id']
    t_type = data.get('type')
    amount = parse_amount(data.get('amount'))
    category = str(data.get('category', '')).strip()
    description = str(data.get('description', '')).strip()
    t_date = parse_date(data.get('date') or date.today().isoformat())

    if not t_type or not category or not description:
        raise ApiError('All fields required')
    if amount <= 0:
        raise ApiError('Amount must be positive')
    if t_type not in ('debit', 'credit'):
        raise ApiError('Invalid type')

    with get_db() as conn:
        if t_type == 'debit':
            lim = conn.execute('SELECT * FROM limits WHERE user_id=?', (uid,)).fetchone()
            if lim:
                if lim['daily_limit']:
                    today_str = date.today().isoformat()
                    daily_total = conn.execute(
                        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit' AND date=?",
                        (uid, today_str)
                    ).fetchone()[0]
                    if daily_total + amount > lim['daily_limit']:
                        raise ApiError(
                            f'Daily limit of ₹{lim["daily_limit"]:,.2f} exceeded! '
                            f'Already spent ₹{daily_total:,.2f} today.'
                        )
                if lim['monthly_limit']:
                    month_start = date.today().replace(day=1).isoformat()
                    monthly_total = conn.execute(
                        "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit' AND date>=?",
                        (uid, month_start)
                    ).fetchone()[0]
                    if monthly_total + amount > lim['monthly_limit']:
                        raise ApiError(
                            f'Monthly limit of ₹{lim["monthly_limit"]:,.2f} exceeded! '
                            f'Already spent ₹{monthly_total:,.2f} this month.'
                        )

        conn.execute(
            'INSERT INTO transactions (user_id, type, amount, category, description, date) VALUES (?,?,?,?,?,?)',
            (uid, t_type, amount, category, description, t_date)
        )
    return jsonify({'message': 'Transaction added!'})


@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
@login_required
def delete_transaction(tid):
    with get_db() as conn:
        deleted = conn.execute(
            'DELETE FROM transactions WHERE id=? AND user_id=?', (tid, session['user_id'])
        ).rowcount
    if not deleted:
        raise ApiError('Transaction not found', 404)
    return jsonify({'message': 'Deleted'})


# ── Summary API ──────────────────────────────────────────────
@app.route('/api/summary')
@login_required
def summary():
    uid = session['user_id']
    today = date.today()
    month_start = today.replace(day=1).isoformat()

    with get_db() as conn:
        total_debit = conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit'", (uid,)
        ).fetchone()[0]
        total_credit = conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='credit'", (uid,)
        ).fetchone()[0]
        monthly_debit = conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit' AND date>=?",
            (uid, month_start)
        ).fetchone()[0]
        monthly_credit = conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='credit' AND date>=?",
            (uid, month_start)
        ).fetchone()[0]
        today_debit = conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit' AND date=?",
            (uid, today.isoformat())
        ).fetchone()[0]
        total_count = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE user_id=?", (uid,)
        ).fetchone()[0]
        lim = conn.execute('SELECT * FROM limits WHERE user_id=?', (uid,)).fetchone()

    return jsonify({
        'total_debit': total_debit,
        'total_credit': total_credit,
        'monthly_debit': monthly_debit,
        'monthly_credit': monthly_credit,
        'today_debit': today_debit,
        'total_count': total_count,
        'balance': total_credit - total_debit,
        'daily_limit': lim['daily_limit'] if lim else None,
        'monthly_limit': lim['monthly_limit'] if lim else None,
    })


@app.route('/api/monthly-breakdown')
@login_required
def monthly_breakdown():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT strftime('%Y-%m', date) as month,
               SUM(CASE WHEN type='debit' THEN amount ELSE 0 END) as debited,
               SUM(CASE WHEN type='credit' THEN amount ELSE 0 END) as credited,
               COUNT(*) as count
               FROM transactions WHERE user_id=?
               GROUP BY month ORDER BY month DESC LIMIT 12""",
            (session['user_id'],)
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/api/category-breakdown')
@login_required
def category_breakdown():
    t_type = request.args.get('type', 'debit')
    if t_type not in ('debit', 'credit'):
        raise ApiError('Invalid type')
    with get_db() as conn:
        rows = conn.execute(
            """SELECT category, SUM(amount) as total, COUNT(*) as count
               FROM transactions WHERE user_id=? AND type=?
               GROUP BY category ORDER BY total DESC""",
            (session['user_id'], t_type)
        ).fetchall()
    return jsonify([dict(r) for r in rows])


# ── Limits API ───────────────────────────────────────────────
@app.route('/api/limits', methods=['GET'])
@login_required
def get_limits():
    with get_db() as conn:
        lim = conn.execute('SELECT * FROM limits WHERE user_id=?', (session['user_id'],)).fetchone()
    if lim:
        return jsonify({'daily_limit': lim['daily_limit'], 'monthly_limit': lim['monthly_limit']})
    return jsonify({'daily_limit': None, 'monthly_limit': None})


@app.route('/api/limits', methods=['POST'])
@login_required
def set_limits():
    data = get_json_body()
    uid = session['user_id']

    def parse_limit(value, field):
        if value is None or value == '':
            return None
        limit = parse_amount(value, field)
        if limit <= 0:
            raise ApiError(f'{field} must be positive')
        return limit

    daily = parse_limit(data.get('daily_limit'), 'daily_limit')
    monthly = parse_limit(data.get('monthly_limit'), 'monthly_limit')

    with get_db() as conn:
        existing = conn.execute('SELECT id FROM limits WHERE user_id=?', (uid,)).fetchone()
        if existing:
            conn.execute(
                'UPDATE limits SET daily_limit=?, monthly_limit=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?',
                (daily, monthly, uid))
        else:
            conn.execute('INSERT INTO limits (user_id, daily_limit, monthly_limit) VALUES (?,?,?)',
                         (uid, daily, monthly))
    return jsonify({'message': 'Limits updated!'})


init_db()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
