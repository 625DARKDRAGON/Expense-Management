import hashlib
import sqlite3

import pytest

import app as app_module


def test_hash_password_matches_sha256():
    assert app_module.hash_password('secret123') == hashlib.sha256(b'secret123').hexdigest()


def test_hash_password_is_deterministic_and_distinct():
    assert app_module.hash_password('a') == app_module.hash_password('a')
    assert app_module.hash_password('a') != app_module.hash_password('b')


def test_get_db_returns_row_factory(db_path):
    conn = app_module.get_db()
    try:
        row = conn.execute('SELECT 1 AS one').fetchone()
        assert isinstance(row, sqlite3.Row)
        assert row['one'] == 1
    finally:
        conn.close()


def test_init_db_creates_tables(db_path):
    conn = app_module.get_db()
    try:
        names = {r['name'] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()
    assert {'users', 'transactions', 'limits'} <= names


def test_init_db_is_idempotent(db_path):
    app_module.init_db()
    conn = app_module.get_db()
    try:
        assert conn.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0
    finally:
        conn.close()


def test_users_email_is_unique(user):
    conn = app_module.get_db()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                'INSERT INTO users (name, email, password) VALUES (?,?,?)',
                ('Bob', user['email'], 'x'),
            )
    finally:
        conn.close()


def test_transactions_type_is_constrained(user):
    conn = app_module.get_db()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                'INSERT INTO transactions (user_id, type, amount, category, description, date)'
                ' VALUES (?,?,?,?,?,?)',
                (user['id'], 'transfer', 10, 'food', 'x', '2024-01-01'),
            )
    finally:
        conn.close()


def test_login_required_rejects_anonymous_requests(client):
    for path in (
        '/api/transactions',
        '/api/summary',
        '/api/monthly-breakdown',
        '/api/category-breakdown',
        '/api/limits',
    ):
        resp = client.get(path)
        assert resp.status_code == 401, path
        assert resp.get_json() == {'error': 'Unauthorized'}


def test_login_required_preserves_function_name():
    assert app_module.get_transactions.__name__ == 'get_transactions'
