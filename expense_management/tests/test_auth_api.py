import pytest

import app as app_module


def test_register_creates_user_with_hashed_password(client):
    resp = client.post(
        '/api/register',
        json={'name': 'Bob', 'email': ' Bob@Example.com ', 'password': 'hunter2'},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {'message': 'Registered successfully!'}

    conn = app_module.get_db()
    try:
        row = conn.execute('SELECT * FROM users').fetchone()
    finally:
        conn.close()
    assert row['name'] == 'Bob'
    assert row['email'] == 'bob@example.com'
    assert row['password'] == app_module.hash_password('hunter2')


@pytest.mark.parametrize(
    'payload',
    [
        {'name': '', 'email': 'a@b.com', 'password': 'hunter2'},
        {'name': 'Bob', 'email': '   ', 'password': 'hunter2'},
        {'name': 'Bob', 'email': 'a@b.com', 'password': ''},
        {},
    ],
)
def test_register_requires_all_fields(client, payload):
    resp = client.post('/api/register', json=payload)
    assert resp.status_code == 400
    assert resp.get_json() == {'error': 'All fields required'}


def test_register_rejects_short_password(client):
    resp = client.post('/api/register', json={'name': 'Bob', 'email': 'a@b.com', 'password': '12345'})
    assert resp.status_code == 400
    assert resp.get_json() == {'error': 'Password must be at least 6 characters'}


def test_register_rejects_duplicate_email(client, user):
    resp = client.post(
        '/api/register',
        json={'name': 'Other', 'email': user['email'].upper(), 'password': 'hunter2'},
    )
    assert resp.status_code == 400
    assert resp.get_json() == {'error': 'Email already exists'}


def test_login_sets_session(client, user):
    resp = client.post('/api/login', json={'email': ' ALICE@example.com ', 'password': 'secret123'})
    assert resp.status_code == 200
    assert resp.get_json() == {'message': 'Login successful', 'name': 'Alice'}
    with client.session_transaction() as sess:
        assert sess['user_id'] == user['id']
        assert sess['user_name'] == 'Alice'


@pytest.mark.parametrize(
    'payload',
    [
        {'email': 'alice@example.com', 'password': 'wrong'},
        {'email': 'nobody@example.com', 'password': 'secret123'},
        {},
    ],
)
def test_login_rejects_bad_credentials(client, user, payload):
    resp = client.post('/api/login', json=payload)
    assert resp.status_code == 401
    assert resp.get_json() == {'error': 'Invalid email or password'}
    with client.session_transaction() as sess:
        assert 'user_id' not in sess


def test_logout_clears_session(client, logged_in):
    resp = client.post('/api/logout')
    assert resp.status_code == 200
    assert resp.get_json() == {'message': 'Logged out'}
    with client.session_transaction() as sess:
        assert 'user_id' not in sess
    assert client.get('/api/transactions').status_code == 401
