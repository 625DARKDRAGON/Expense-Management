import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = str(tmp_path / 'test.db')
    monkeypatch.setattr(app_module, 'DB_PATH', path)
    app_module.init_db()
    return path


@pytest.fixture
def client(db_path):
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as client:
        yield client


@pytest.fixture
def user(db_path):
    conn = app_module.get_db()
    cur = conn.execute(
        'INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
        ('Alice', 'alice@example.com', app_module.hash_password('secret123')),
    )
    conn.commit()
    user_id = cur.lastrowid
    conn.close()
    return {'id': user_id, 'name': 'Alice', 'email': 'alice@example.com', 'password': 'secret123'}


@pytest.fixture
def logged_in(client, user):
    resp = client.post('/api/login', json={'email': user['email'], 'password': user['password']})
    assert resp.status_code == 200
    return user


@pytest.fixture
def add_row(db_path):
    def _add(user_id, t_type, amount, category='food', description='desc', t_date='2024-01-15'):
        conn = app_module.get_db()
        conn.execute(
            'INSERT INTO transactions (user_id, type, amount, category, description, date)'
            ' VALUES (?,?,?,?,?,?)',
            (user_id, t_type, amount, category, description, t_date),
        )
        conn.commit()
        conn.close()

    return _add


@pytest.fixture
def set_limits_row(db_path):
    def _set(user_id, daily=None, monthly=None):
        conn = app_module.get_db()
        conn.execute(
            'INSERT INTO limits (user_id, daily_limit, monthly_limit) VALUES (?,?,?)',
            (user_id, daily, monthly),
        )
        conn.commit()
        conn.close()

    return _set
