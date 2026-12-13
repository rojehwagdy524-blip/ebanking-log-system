# E-Banking Log System

Web-based online banking application with a full audit-logging and suspicious-activity
monitoring module. Software Engineering project - Egyptian Chinese University (ECU), Phase 2.

## Features
- Customer: register, login/logout, profile, account details, deposit, withdraw, transfer, history.
- Admin: manage customers (activate / deactivate), view/search/filter logs, review alerts, reports (CSV export).
- Every activity is written to a read-only audit log and checked against rules SR-1..SR-5.

## Tech stack
Python 3 + Flask (MVC) - SQLite - HTML5 + Bootstrap 5 (responsive) - pytest

## Run
```bash
pip install flask pytest
python app.py            # http://127.0.0.1:5000
python -m pytest -v      # 23 automated tests
```

## Demo accounts
| Role | Email | Password |
|------|-------|----------|
| Admin | admin@ebank.com | Admin@123 |
| Customer | ahmed.ali@example.com | Ahmed1234 |
| Customer | mona.hassan@example.com | Mona1234 |

## Structure
```
app.py                 application factory, registers blueprints
database.py            Database (Singleton)
schema.sql             tables, constraints, read-only triggers, indexes
models/                User, Account, Transaction, AuditLog, Alert, Report
controllers/           auth, customer, transaction, admin + RBAC decorators
services/              AuditLogger (Observer), detection_rules (Strategy), transaction_factory (Factory)
templates/             Jinja2 + Bootstrap views
static/                bootstrap.min.css, bootstrap.bundle.min.js, style.css
tests/test_app.py      TC-01 .. TC-22
```

Note: in production run behind HTTPS (e.g. nginx + TLS) and set the SECRET_KEY environment variable.
