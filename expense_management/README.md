# ExpenseX — Smart Finance Tracker

## Project Structure
```
expense_app/
├── app.py                  ← Flask backend (main file)
├── requirements.txt        ← Python dependencies
├── expense_app.db          ← SQLite database (auto-created on first run)
└── templates/
    ├── base.html           ← Shared layout + sidebar
    ├── auth.html           ← Login / Register page
    ├── dashboard.html      ← Home dashboard
    ├── transactions.html   ← All transactions
    ├── debited.html        ← Debit (money out) page
    ├── credited.html       ← Credit (money in) page
    ├── monthly.html        ← Monthly summary
    └── limits.html         ← Spending limits
```

## Setup in VS Code

### Step 1 — Open the folder
Open the `expense_app` folder in VS Code.

### Step 2 — Create a virtual environment (recommended)
Open the VS Code terminal (Ctrl + `) and run:
```bash
python -m venv venv
venv\Scripts\activate        # Windows
# OR
source venv/bin/activate     # Mac/Linux
```

### Step 3 — Install dependencies
```bash
pip install -r requirements.txt
```

### Step 4 — Run the app
```bash
python app.py
```

### Step 5 — Open in browser
Go to: http://localhost:5000

---

## Features

| Page | URL | Description |
|------|-----|-------------|
| Login/Register | `/` | Auth page |
| Dashboard | `/dashboard` | Home with stats + quick add |
| All Transactions | `/transactions` | Full history with filters |
| Debited | `/debited` | Money going out (spending) |
| Credited | `/credited` | Money coming in (income) |
| Monthly Summary | `/monthly` | Month-by-month breakdown |
| Spending Limits | `/limits` | Set daily/monthly limits |

## Tests

```bash
pip install -r requirements-dev.txt
pytest                              # run the unit tests
pytest --cov=app --cov-report=term  # with coverage
```

Tests run against a throwaway SQLite database in a temp directory, so `expense_app.db` is never touched.

## Notes
- Database (`expense_app.db`) is created automatically in the same folder as `app.py`
- Passwords are SHA-256 hashed before storing
- Spending limits block debit transactions that would exceed the set limit
