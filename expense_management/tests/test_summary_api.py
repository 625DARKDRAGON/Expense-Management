from datetime import date

TODAY = date.today().isoformat()
MONTH_START = date.today().replace(day=1).isoformat()


def test_summary_is_zeroed_without_transactions(client, logged_in):
    body = client.get('/api/summary').get_json()
    assert body == {
        'total_debit': 0,
        'total_credit': 0,
        'monthly_debit': 0,
        'monthly_credit': 0,
        'today_debit': 0,
        'total_count': 0,
        'balance': 0,
        'daily_limit': None,
        'monthly_limit': None,
    }


def test_summary_aggregates_by_period_and_type(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 100, t_date=TODAY)
    add_row(logged_in['id'], 'debit', 50, t_date=MONTH_START)
    add_row(logged_in['id'], 'debit', 25, t_date='2000-01-15')
    add_row(logged_in['id'], 'credit', 500, t_date=TODAY)
    add_row(logged_in['id'], 'credit', 200, t_date='2000-01-15')

    body = client.get('/api/summary').get_json()
    assert body['total_debit'] == 175
    assert body['total_credit'] == 700
    assert body['monthly_debit'] == 150
    assert body['monthly_credit'] == 500
    assert body['today_debit'] == 100
    assert body['total_count'] == 5
    assert body['balance'] == 525


def test_summary_excludes_other_users(client, logged_in, add_row):
    add_row(logged_in['id'] + 99, 'debit', 1000, t_date=TODAY)
    body = client.get('/api/summary').get_json()
    assert body['total_debit'] == 0
    assert body['total_count'] == 0


def test_summary_includes_configured_limits(client, logged_in, set_limits_row):
    set_limits_row(logged_in['id'], daily=200, monthly=3000)
    body = client.get('/api/summary').get_json()
    assert body['daily_limit'] == 200
    assert body['monthly_limit'] == 3000


def test_monthly_breakdown_groups_by_month_desc(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 100, t_date='2024-01-05')
    add_row(logged_in['id'], 'credit', 400, t_date='2024-01-20')
    add_row(logged_in['id'], 'debit', 70, t_date='2024-02-10')

    body = client.get('/api/monthly-breakdown').get_json()
    assert [r['month'] for r in body] == ['2024-02', '2024-01']
    assert body[1] == {'month': '2024-01', 'debited': 100, 'credited': 400, 'count': 2}
    assert body[0]['debited'] == 70 and body[0]['credited'] == 0


def test_monthly_breakdown_excludes_other_users(client, logged_in, add_row):
    add_row(logged_in['id'] + 99, 'debit', 10, t_date='2024-01-05')
    assert client.get('/api/monthly-breakdown').get_json() == []


def test_category_breakdown_defaults_to_debit_sorted_by_total(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 30, category='food')
    add_row(logged_in['id'], 'debit', 20, category='food')
    add_row(logged_in['id'], 'debit', 100, category='rent')
    add_row(logged_in['id'], 'credit', 900, category='salary')

    body = client.get('/api/category-breakdown').get_json()
    assert body == [
        {'category': 'rent', 'total': 100, 'count': 1},
        {'category': 'food', 'total': 50, 'count': 2},
    ]


def test_category_breakdown_honours_type_filter(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 30, category='food')
    add_row(logged_in['id'], 'credit', 900, category='salary')

    body = client.get('/api/category-breakdown?type=credit').get_json()
    assert body == [{'category': 'salary', 'total': 900, 'count': 1}]


def test_category_breakdown_with_unknown_type_is_empty(client, logged_in, add_row):
    add_row(logged_in['id'], 'debit', 30, category='food')
    assert client.get('/api/category-breakdown?type=transfer').get_json() == []
