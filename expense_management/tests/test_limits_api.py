import app as app_module


def stored_limits(user_id):
    conn = app_module.get_db()
    try:
        return conn.execute('SELECT * FROM limits WHERE user_id=?', (user_id,)).fetchall()
    finally:
        conn.close()


def test_get_limits_returns_nulls_when_unset(client, logged_in):
    assert client.get('/api/limits').get_json() == {'daily_limit': None, 'monthly_limit': None}


def test_get_limits_returns_stored_values(client, logged_in, set_limits_row):
    set_limits_row(logged_in['id'], daily=150.5, monthly=4000)
    assert client.get('/api/limits').get_json() == {'daily_limit': 150.5, 'monthly_limit': 4000}


def test_get_limits_ignores_other_users(client, logged_in, set_limits_row):
    set_limits_row(logged_in['id'] + 99, daily=1)
    assert client.get('/api/limits').get_json() == {'daily_limit': None, 'monthly_limit': None}


def test_set_limits_inserts_row(client, logged_in):
    resp = client.post('/api/limits', json={'daily_limit': '200', 'monthly_limit': '5000'})
    assert resp.status_code == 200
    assert resp.get_json() == {'message': 'Limits updated!'}

    rows = stored_limits(logged_in['id'])
    assert len(rows) == 1
    assert rows[0]['daily_limit'] == 200
    assert rows[0]['monthly_limit'] == 5000


def test_set_limits_updates_existing_row(client, logged_in, set_limits_row):
    set_limits_row(logged_in['id'], daily=100, monthly=1000)
    client.post('/api/limits', json={'daily_limit': 300, 'monthly_limit': 9000})

    rows = stored_limits(logged_in['id'])
    assert len(rows) == 1
    assert (rows[0]['daily_limit'], rows[0]['monthly_limit']) == (300, 9000)


def test_set_limits_clears_falsy_values(client, logged_in, set_limits_row):
    set_limits_row(logged_in['id'], daily=100, monthly=1000)
    client.post('/api/limits', json={'daily_limit': '', 'monthly_limit': 0})

    row = stored_limits(logged_in['id'])[0]
    assert row['daily_limit'] is None
    assert row['monthly_limit'] is None


def test_set_limits_requires_login(client):
    assert client.post('/api/limits', json={'daily_limit': 10}).status_code == 401
