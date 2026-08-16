from datetime import date

import pytest

import app as app_module

TODAY = date.today().isoformat()


def valid_payload(**overrides):
    payload = {
        'type': 'debit',
        'amount': 100,
        'category': 'food',
        'description': 'lunch',
        'date': '2024-01-15',
    }
    payload.update(overrides)
    return payload


def rows_for(user_id):
    conn = app_module.get_db()
    try:
        return conn.execute('SELECT * FROM transactions WHERE user_id=?', (user_id,)).fetchall()
    finally:
        conn.close()


def test_get_transactions_returns_only_own_rows_newest_first(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 10, t_date='2024-01-01')
    add_row(logged_in['id'], 'credit', 20, t_date='2024-03-01')
    add_row(logged_in['id'] + 99, 'debit', 999, t_date='2024-02-01')

    body = client.get('/api/transactions').get_json()
    assert [r['amount'] for r in body] == [20, 10]
    assert {r['user_id'] for r in body} == {logged_in['id']}


def test_add_transaction_persists_row(client, logged_in):
    resp = client.post('/api/transactions', json=valid_payload(type='credit', amount='250.5'))
    assert resp.status_code == 200
    assert resp.get_json() == {'message': 'Transaction added!'}

    rows = rows_for(logged_in['id'])
    assert len(rows) == 1
    assert rows[0]['type'] == 'credit'
    assert rows[0]['amount'] == 250.5
    assert rows[0]['category'] == 'food'
    assert rows[0]['date'] == '2024-01-15'


def test_add_transaction_defaults_date_to_today(client, logged_in):
    payload = valid_payload()
    del payload['date']
    assert client.post('/api/transactions', json=payload).status_code == 200
    assert rows_for(logged_in['id'])[0]['date'] == TODAY


def test_add_transaction_strips_whitespace(client, logged_in):
    client.post('/api/transactions', json=valid_payload(category='  food  ', description='  lunch  '))
    row = rows_for(logged_in['id'])[0]
    assert (row['category'], row['description']) == ('food', 'lunch')


@pytest.mark.parametrize(
    'overrides',
    [
        {'type': None},
        {'amount': 0},
        {'category': '   '},
        {'description': ''},
    ],
)
def test_add_transaction_requires_all_fields(client, logged_in, overrides):
    resp = client.post('/api/transactions', json=valid_payload(**overrides))
    assert resp.status_code == 400
    assert resp.get_json() == {'error': 'All fields required'}
    assert rows_for(logged_in['id']) == []


def test_add_transaction_rejects_negative_amount(client, logged_in):
    resp = client.post('/api/transactions', json=valid_payload(amount=-5))
    assert resp.status_code == 400
    assert resp.get_json() == {'error': 'Amount must be positive'}


def test_add_transaction_rejects_unknown_type(client, logged_in):
    resp = client.post('/api/transactions', json=valid_payload(type='transfer'))
    assert resp.status_code == 400
    assert resp.get_json() == {'error': 'Invalid type'}


def test_debit_within_daily_limit_is_allowed(client, logged_in, set_limits_row, add_row):
    set_limits_row(logged_in['id'], daily=500)
    add_row(logged_in['id'], 'debit', 100, t_date=TODAY)
    assert client.post('/api/transactions', json=valid_payload(amount=400, date=TODAY)).status_code == 200


def test_debit_exceeding_daily_limit_is_blocked(client, logged_in, set_limits_row, add_row):
    set_limits_row(logged_in['id'], daily=500)
    add_row(logged_in['id'], 'debit', 450, t_date=TODAY)

    resp = client.post('/api/transactions', json=valid_payload(amount=100, date=TODAY))
    assert resp.status_code == 400
    assert 'Daily limit' in resp.get_json()['error']
    assert len(rows_for(logged_in['id'])) == 1


def test_daily_limit_ignores_other_days(client, logged_in, set_limits_row, add_row):
    set_limits_row(logged_in['id'], daily=100)
    add_row(logged_in['id'], 'debit', 100, t_date='2000-01-01')
    assert client.post('/api/transactions', json=valid_payload(amount=100, date=TODAY)).status_code == 200


def test_debit_exceeding_monthly_limit_is_blocked(client, logged_in, set_limits_row, add_row):
    set_limits_row(logged_in['id'], monthly=1000)
    add_row(logged_in['id'], 'debit', 950, t_date=TODAY)

    resp = client.post('/api/transactions', json=valid_payload(amount=100, date=TODAY))
    assert resp.status_code == 400
    assert 'Monthly limit' in resp.get_json()['error']


def test_credit_ignores_limits(client, logged_in, set_limits_row, add_row):
    set_limits_row(logged_in['id'], daily=10, monthly=10)
    add_row(logged_in['id'], 'debit', 10, t_date=TODAY)
    resp = client.post('/api/transactions', json=valid_payload(type='credit', amount=5000, date=TODAY))
    assert resp.status_code == 200


def test_limits_of_other_users_do_not_apply(client, logged_in, set_limits_row):
    set_limits_row(logged_in['id'] + 99, daily=1)
    assert client.post('/api/transactions', json=valid_payload(amount=9999, date=TODAY)).status_code == 200


def test_delete_transaction_removes_own_row(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 10)
    tid = rows_for(logged_in['id'])[0]['id']

    resp = client.delete(f'/api/transactions/{tid}')
    assert resp.status_code == 200
    assert resp.get_json() == {'message': 'Deleted'}
    assert rows_for(logged_in['id']) == []


def test_delete_transaction_cannot_touch_other_users_rows(client, logged_in, add_row):
    other = logged_in['id'] + 99
    add_row(other, 'debit', 10)
    tid = rows_for(other)[0]['id']

    assert client.delete(f'/api/transactions/{tid}').status_code == 200
    assert len(rows_for(other)) == 1


def test_delete_unknown_transaction_is_a_noop(client, logged_in):
    assert client.delete('/api/transactions/424242').status_code == 200


def test_transaction_endpoints_require_login(client):
    assert client.post('/api/transactions', json=valid_payload()).status_code == 401
    assert client.delete('/api/transactions/1').status_code == 401
