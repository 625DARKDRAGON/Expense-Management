import os
import tempfile

import app as app_module
import db

# Point the shared helpers at a throwaway database before exercising any route.
db.DB_PATH = os.path.join(tempfile.mkdtemp(), 'test.db')
db.init_db()

app_module.app.config['TESTING'] = True
c = app_module.app.test_client()

assert c.get('/').status_code == 200
assert c.get('/dashboard').status_code == 302
assert c.get('/api/summary').status_code == 401

r = c.post('/api/register', json={'name': 'A B', 'email': 'a@b.com', 'password': 'secret1'})
assert r.status_code == 200, r.json
assert c.post('/api/register', json={'name': 'A B', 'email': 'a@b.com', 'password': 'secret1'}).status_code == 400
assert c.post('/api/login', json={'email': 'a@b.com', 'password': 'nope'}).status_code == 401
assert c.post('/api/login', json={'email': 'a@b.com', 'password': 'secret1'}).status_code == 200

for page in ['/dashboard', '/transactions', '/debited', '/credited', '/monthly', '/limits']:
    assert c.get(page).status_code == 200, page
assert c.get('/').headers['Location'] == '/dashboard'

assert c.post('/api/limits', json={'daily_limit': 500, 'monthly_limit': 5000}).status_code == 200
assert c.get('/api/limits').json == {'daily_limit': 500.0, 'monthly_limit': 5000.0}
assert c.post('/api/limits', json={'daily_limit': 500, 'monthly_limit': 5000}).status_code == 200

assert c.post('/api/transactions', json={'type': 'debit', 'amount': 100, 'category': 'Food', 'description': 'lunch'}).status_code == 200
assert c.post('/api/transactions', json={'type': 'credit', 'amount': 1000, 'category': 'Salary', 'description': 'pay'}).status_code == 200
over = c.post('/api/transactions', json={'type': 'debit', 'amount': 900, 'category': 'Food', 'description': 'feast'})
assert over.status_code == 400 and 'Daily limit' in over.json['error'], over.json
assert c.post('/api/transactions', json={'type': 'debit', 'amount': 0, 'category': 'Food', 'description': 'x'}).status_code == 400
assert c.post('/api/transactions', json={'type': 'other', 'amount': 5, 'category': 'Food', 'description': 'x'}).status_code == 400

txns = c.get('/api/transactions').json
assert len(txns) == 2
s = c.get('/api/summary').json
assert s['total_debit'] == 100 and s['total_credit'] == 1000 and s['balance'] == 900 and s['total_count'] == 2
assert s['today_debit'] == 100 and s['monthly_debit'] == 100 and s['daily_limit'] == 500

assert len(c.get('/api/monthly-breakdown').json) == 1
assert c.get('/api/category-breakdown?type=debit').json[0]['category'] == 'Food'
assert c.get('/api/category-breakdown?type=credit').json[0]['category'] == 'Salary'

assert c.delete(f"/api/transactions/{txns[0]['id']}").status_code == 200
assert len(c.get('/api/transactions').json) == 1

assert c.post('/api/logout').status_code == 200
assert c.get('/api/summary').status_code == 401
print('SMOKE OK')
