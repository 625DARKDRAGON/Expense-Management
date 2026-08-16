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

### Step 4 — Configure the environment
Copy `.env.example` to `.env` and set `SECRET_KEY` (any other value keeps sessions
forgeable). Generate one with:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```
`SECRET_KEY` is required unless `FLASK_DEBUG=1`. Leave `FLASK_DEBUG` off outside
local development — it enables the Werkzeug debugger, which allows remote code
execution. Cross-origin browser access is disabled unless `CORS_ORIGINS` lists
explicit origins.

### Step 5 — Run the app
```bash
python app.py
```

### Step 6 — Open in browser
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

## Notes
- Database (`expense_app.db`) is created automatically in the same folder as `app.py`
- Passwords are SHA-256 hashed before storing
- Spending limits block debit transactions that would exceed the set limit
