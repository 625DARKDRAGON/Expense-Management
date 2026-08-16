import hashlib
import sqlite3
from datetime import date
from functools import wraps

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from flask_cors import CORS

import db

app = Flask(__name__)
app.secret_key = 'expense_app_secret_key_2024'
CORS(app)


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


def month_start():
    return date.today().replace(day=1).isoformat()


# ── Page Routes ──────────────────────────────────────────────
# Pages that require a session all share the same shape: redirect anonymous
# visitors to the landing page, otherwise render the template with the user name.
PROTECTED_PAGES = {
    'dashboard': ('/dashboard', 'dashboard.html'),
    'transactions_page': ('/transactions', 'transactions.html'),
    'debited_page': ('/debited', 'debited.html'),
    'credited_page': ('/credited', 'credited.html'),
    'monthly_page': ('/monthly', 'monthly.html'),
    'limits_page': ('/limits', 'limits.html'),
}


def _register_protected_pages():
    for endpoint, (rule, template) in PROTECTED_PAGES.items():
        def view(template=template):
            if 'user_id' not in session:
                return redirect(url_for('index'))
            return render_template(template, user_name=session.get('user_name'))
        app.add_url_rule(rule, endpoint, view)


_register_protected_pages()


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

    try:
        db.execute('INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                   (name, email, hash_password(password)))
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Email already exists'}), 400
    return jsonify({'message': 'Registered successfully!'})


@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    user = db.query_one('SELECT * FROM users WHERE email=? AND password=?',
                        (email, hash_password(password)))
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
    return jsonify(db.query_all(
        'SELECT * FROM transactions WHERE user_id=? ORDER BY date DESC, id DESC',
        (session['user_id'],)
    ))


def _limit_error(amount):
    """Return an error message if `amount` would breach a configured debit limit."""
    lim = db.get_limits(session['user_id'])
    if not lim:
        return None

    windows = (
        ('daily_limit', 'Daily', 'today', {'on': date.today().isoformat()}),
        ('monthly_limit', 'Monthly', 'this month', {'since': month_start()}),
    )
    for column, label, when, window in windows:
        cap = lim[column]
        if not cap:
            continue
        spent = db.sum_amount(session['user_id'], 'debit', **window)
        if spent + amount > cap:
            return (f'{label} limit of ₹{cap:,.2f} exceeded! '
                    f'Already spent ₹{spent:,.2f} {when}.')
    return None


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

    if t_type == 'debit':
        error = _limit_error(amount)
        if error:
            return jsonify({'error': error}), 400

    db.execute(
        'INSERT INTO transactions (user_id, type, amount, category, description, date) VALUES (?,?,?,?,?,?)',
        (session['user_id'], t_type, amount, category, description, t_date)
    )
    return jsonify({'message': 'Transaction added!'})


@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
@login_required
def delete_transaction(tid):
    db.execute('DELETE FROM transactions WHERE id=? AND user_id=?', (tid, session['user_id']))
    return jsonify({'message': 'Deleted'})


# ── Summary API ──────────────────────────────────────────────
@app.route('/api/summary')
@login_required
def summary():
    uid = session['user_id']
    today = date.today().isoformat()
    since_month = month_start()

    total_debit = db.sum_amount(uid, 'debit')
    total_credit = db.sum_amount(uid, 'credit')
    lim = db.get_limits(uid)

    return jsonify({
        'total_debit': total_debit,
        'total_credit': total_credit,
        'monthly_debit': db.sum_amount(uid, 'debit', since=since_month),
        'monthly_credit': db.sum_amount(uid, 'credit', since=since_month),
        'today_debit': db.sum_amount(uid, 'debit', on=today),
        'total_count': db.scalar('SELECT COUNT(*) FROM transactions WHERE user_id=?', (uid,)),
        'balance': total_credit - total_debit,
        'daily_limit': lim['daily_limit'] if lim else None,
        'monthly_limit': lim['monthly_limit'] if lim else None,
    })


@app.route('/api/monthly-breakdown')
@login_required
def monthly_breakdown():
    return jsonify(db.query_all(
        """SELECT strftime('%Y-%m', date) as month,
           SUM(CASE WHEN type='debit' THEN amount ELSE 0 END) as debited,
           SUM(CASE WHEN type='credit' THEN amount ELSE 0 END) as credited,
           COUNT(*) as count
           FROM transactions WHERE user_id=?
           GROUP BY month ORDER BY month DESC LIMIT 12""",
        (session['user_id'],)
    ))


@app.route('/api/category-breakdown')
@login_required
def category_breakdown():
    return jsonify(db.query_all(
        """SELECT category, SUM(amount) as total, COUNT(*) as count
           FROM transactions WHERE user_id=? AND type=?
           GROUP BY category ORDER BY total DESC""",
        (session['user_id'], request.args.get('type', 'debit'))
    ))


# ── Limits API ───────────────────────────────────────────────
@app.route('/api/limits', methods=['GET'])
@login_required
def get_limits():
    lim = db.get_limits(session['user_id']) or {}
    return jsonify({
        'daily_limit': lim.get('daily_limit'),
        'monthly_limit': lim.get('monthly_limit'),
    })


@app.route('/api/limits', methods=['POST'])
@login_required
def set_limits():
    data = request.json
    daily = data.get('daily_limit')
    monthly = data.get('monthly_limit')

    daily = float(daily) if daily else None
    monthly = float(monthly) if monthly else None

    uid = session['user_id']
    if db.query_one('SELECT id FROM limits WHERE user_id=?', (uid,)):
        db.execute('UPDATE limits SET daily_limit=?, monthly_limit=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?',
                   (daily, monthly, uid))
    else:
        db.execute('INSERT INTO limits (user_id, daily_limit, monthly_limit) VALUES (?,?,?)',
                   (uid, daily, monthly))
    return jsonify({'message': 'Limits updated!'})


if __name__ == '__main__':
    db.init_db()
    app.run(debug=True, port=5000)
