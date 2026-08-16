"""SQLite access helpers shared by every route in the app."""
import sqlite3
from contextlib import contextmanager

DB_PATH = 'expense_app.db'

SCHEMA = '''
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
'''


@contextmanager
def connection(commit=False):
    """Yield a row-factory connection and always close it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        if commit:
            conn.commit()
    finally:
        conn.close()


def init_db():
    with connection(commit=True) as conn:
        conn.executescript(SCHEMA)


def query_all(sql, params=()):
    """Return every row as a plain dict."""
    with connection() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def query_one(sql, params=()):
    with connection() as conn:
        row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None


def scalar(sql, params=()):
    """Return the first column of the first row."""
    with connection() as conn:
        return conn.execute(sql, params).fetchone()[0]


def execute(sql, params=()):
    with connection(commit=True) as conn:
        conn.execute(sql, params)


def sum_amount(user_id, t_type, on=None, since=None):
    """Total transaction amount for a user, optionally for one day or since a date."""
    sql = 'SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=? AND type=?'
    params = [user_id, t_type]
    if on:
        sql += ' AND date=?'
        params.append(on)
    if since:
        sql += ' AND date>=?'
        params.append(since)
    return scalar(sql, tuple(params))


def get_limits(user_id):
    return query_one('SELECT * FROM limits WHERE user_id=?', (user_id,))
