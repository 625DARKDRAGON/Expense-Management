from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import sqlite3
import hashlib
import os
from datetime import datetime, date
import calendar

app = Flask(__name__)
app.secret_key = 'expense_app_secret_key_2024'
CORS(app)

DB_PATH = 'expense_app.db'

# ── Database Setup ──────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript('''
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
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated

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
    data = request.json
    name = data.get('name', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not name or not email or not password:
        return jsonify({'error': 'All fields required'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    conn = get_db()
    try:
        conn.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                     (name, email, hash_password(password)))
        conn.commit()
        return jsonify({'message': 'Registered successfully!'})
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Email already exists'}), 400
    finally:
        conn.close()

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE email=? AND password=?',
                        (email, hash_password(password))).fetchone()
    conn.close()

    if user:
        session['user_id'] = user['id']
        session['user_name'] = user['name']
        return jsonify({'message': 'Login successful', 'name': user['name']})
    return jsonify({'error': 'Invalid email or password'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out'})

# ── Transactions API ─────────────────────────────────────────
@app.route('/api/transactions', methods=['GET'])
@login_required
def get_transactions():
    conn = get_db()
    rows = conn.execute(
        'SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC',
        (session['user_id'],)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/transactions', methods=['POST'])
@login_required
def add_transaction():
    data = request.json
    t_type = data.get('type')
    amount = float(data.get('amount', 0))
    category = data.get('category', '').strip()
    description = data.get('description', '').strip()
    t_date = data.get('date', date.today().isoformat())

    if not all([t_type, amount, category, description]):
        return jsonify({'error': 'All fields required'}), 400
    if amount <= 0:
        return jsonify({'error': 'Amount must be positive'}), 400
    if t_type not in ('debit', 'credit'):
        return jsonify({'error': 'Invalid type'}), 400

    # Check limits only for debits
    if t_type == 'debit':
        conn = get_db()
        lim = conn.execute('SELECT * FROM limits WHERE user_id=?', (session['user_id'],)).fetchone()
        if lim:
            # Daily check
            if lim['daily_limit']:
                today_str = date.today().isoformat()
                daily_total = conn.execute(
                    "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit' AND date=?",
                    (session['user_id'], today_str)
                ).fetchone()[0]
                if daily_total + amount > lim['daily_limit']:
                    conn.close()
                    return jsonify({'error': f'Daily limit of ₹{lim["daily_limit"]:,.2f} exceeded! Already spent ₹{daily_total:,.2f} today.'}), 400
            # Monthly check
            if lim['monthly_limit']:
                month_start = date.today().replace(day=1).isoformat()
                monthly_total = conn.execute(
                    "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type='debit' AND date>=?",
                    (session['user_id'], month_start)
                ).fetchone()[0]
                if monthly_total + amount > lim['monthly_limit']:
                    conn.close()
                    return jsonify({'error': f'Monthly limit of ₹{lim["monthly_limit"]:,.2f} exceeded! Already spent ₹{monthly_total:,.2f} this month.'}), 400
        conn.close()

    conn = get_db()
    conn.execute(
        'INSERT INTO transactions (user_id, type, amount, category, description, date) VALUES (?,?,?,?,?,?)',
        (session['user_id'], t_type, amount, category, description, t_date)
    )
    conn.commit()
    conn.close()
    return jsonify({'message': 'Transaction added!'})

@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
@login_required
def delete_transaction(tid):
    conn = get_db()
    conn.execute('DELETE FROM transactions WHERE id=? AND user_id=?', (tid, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Deleted'})

# ── Summary API ──────────────────────────────────────────────
@app.route('/api/summary')
@login_required
def summary():
    conn = get_db()
    uid = session['user_id']
    today = date.today()
    month_start = today.replace(day=1).isoformat()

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
    conn.close()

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
    conn = get_db()
    rows = conn.execute(
        """SELECT strftime('%Y-%m', date) as month,
           SUM(CASE WHEN type='debit' THEN amount ELSE 0 END) as debited,
           SUM(CASE WHEN type='credit' THEN amount ELSE 0 END) as credited,
           COUNT(*) as count
           FROM transactions WHERE user_id=?
           GROUP BY month ORDER BY month DESC LIMIT 12""",
        (session['user_id'],)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/category-breakdown')
@login_required
def category_breakdown():
    t_type = request.args.get('type', 'debit')
    conn = get_db()
    rows = conn.execute(
        """SELECT category, SUM(amount) as total, COUNT(*) as count
           FROM transactions WHERE user_id=? AND type=?
           GROUP BY category ORDER BY total DESC""",
        (session['user_id'], t_type)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

# ── Limits API ───────────────────────────────────────────────
@app.route('/api/limits', methods=['GET'])
@login_required
def get_limits():
    conn = get_db()
    lim = conn.execute('SELECT * FROM limits WHERE user_id=?', (session['user_id'],)).fetchone()
    conn.close()
    if lim:
        return jsonify({'daily_limit': lim['daily_limit'], 'monthly_limit': lim['monthly_limit']})
    return jsonify({'daily_limit': None, 'monthly_limit': None})

@app.route('/api/limits', methods=['POST'])
@login_required
def set_limits():
    data = request.json
    daily = data.get('daily_limit')
    monthly = data.get('monthly_limit')

    daily = float(daily) if daily else None
    monthly = float(monthly) if monthly else None

    conn = get_db()
    existing = conn.execute('SELECT id FROM limits WHERE user_id=?', (session['user_id'],)).fetchone()
    if existing:
        conn.execute('UPDATE limits SET daily_limit=?, monthly_limit=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?',
                     (daily, monthly, session['user_id']))
    else:
        conn.execute('INSERT INTO limits (user_id, daily_limit, monthly_limit) VALUES (?,?,?)',
                     (session['user_id'], daily, monthly))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Limits updated!'})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
