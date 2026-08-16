# Expense-Management

ExpenseX — a Flask web app to track your expenses (debits, credits, monthly summaries and
spending limits).

## Project structure

```
app.py                  ← Flask routes
db.py                   ← shared SQLite helpers (connection, queries, sums)
requirements.txt        ← Python dependencies
smoke_test.py           ← end-to-end smoke test over the Flask test client
expense_app.db          ← SQLite database (auto-created on first run)
static/
├── css/theme.css       ← shared design tokens, form controls, alerts
└── js/shared.js        ← shared front-end helpers (fetch, formatting, renderers)
templates/
├── base.html           ← shared layout + sidebar
├── auth.html           ← login / register page
├── landing.html        ← marketing landing page
├── dashboard.html      ← home dashboard
├── transactions.html   ← all transactions
├── debited.html        ← debits (money out)
├── credited.html       ← credits (money in)
├── monthly.html        ← monthly summary
└── limits.html         ← spending limits
```

## Setup

```bash
python -m venv venv
source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000.

Run the smoke test with `python smoke_test.py`.

## Pages

| Page | URL | Description |
|------|-----|-------------|
| Landing | `/` | Marketing page (redirects to dashboard when logged in) |
| Login/Register | `/auth` | Auth page |
| Dashboard | `/dashboard` | Home with stats + quick add |
| All Transactions | `/transactions` | Full history with filters |
| Debited | `/debited` | Money going out (spending) |
| Credited | `/credited` | Money coming in (income) |
| Monthly Summary | `/monthly` | Month-by-month breakdown |
| Spending Limits | `/limits` | Set daily/monthly limits |

## Notes

- The database (`expense_app.db`) is created automatically next to `app.py`.
- Passwords are SHA-256 hashed before storing.
- Spending limits block debit transactions that would exceed the set limit.
- `expense_management.zip` is the original uploaded archive kept for reference; the
  extracted, refactored source in this repository is the version to work on.
