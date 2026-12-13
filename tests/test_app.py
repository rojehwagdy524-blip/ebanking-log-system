"""Automated tests - one test per test case TC-01..TC-22 in the SRS Phase 2."""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return create_app(str(tmp_path / "test.db"), testing=True)


@pytest.fixture
def client(app):
    return app.test_client()


def db(app):
    from database import Database
    con = sqlite3.connect(Database.instance().path)
    con.row_factory = sqlite3.Row
    return con


def login(c, email="ahmed.ali@example.com", pw="Ahmed1234"):
    return c.post("/login", data={"email": email, "password": pw})


ADMIN = ("admin@ebank.com", "Admin@123")


# ---------- Module 1: User management ----------
def test_tc01_register_valid(client, app):
    r = client.post("/register", data={"full_name": "Sara Adel", "email": "sara@example.com",
                                       "phone": "01011112222", "password": "Sara12345"})
    assert r.status_code == 302
    row = db(app).execute("SELECT a.balance, a.account_number FROM users u JOIN accounts a"
                          " ON a.user_id=u.user_id WHERE email='sara@example.com'").fetchone()
    assert row["balance"] == 0 and row["account_number"].startswith("EB-")


def test_tc02_register_duplicate_email(client):
    r = client.post("/register", data={"full_name": "X", "email": "ahmed.ali@example.com",
                                       "phone": "01011112222", "password": "Abcd12345"})
    assert r.status_code == 400 and b"already registered" in r.data


def test_tc03_register_invalid_data(client):
    r = client.post("/register", data={"full_name": "", "email": "bad", "phone": "123", "password": "short"})
    assert r.status_code == 400 and b"11 digits" in r.data


def test_tc04_login_valid(client):
    r = login(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/")


def test_tc05_login_wrong_password(client, app):
    r = login(client, pw="wrong")
    assert r.status_code == 401
    assert db(app).execute("SELECT COUNT(*) FROM audit_logs WHERE action_type='Failed Login'").fetchone()[0] == 1


def test_tc06_logout(client, app):
    login(client)
    client.get("/logout")
    assert client.get("/dashboard").status_code == 302
    assert db(app).execute("SELECT COUNT(*) FROM audit_logs WHERE action_type='Logout'").fetchone()[0] == 1


def test_tc07_update_profile(client, app):
    login(client)
    r = client.post("/profile", data={"full_name": "Ahmed M. Ali", "phone": "01099998888",
                                      "current_password": "", "new_password": ""})
    assert r.status_code == 302
    assert db(app).execute("SELECT full_name FROM users WHERE user_id=2").fetchone()[0] == "Ahmed M. Ali"


def test_tc08_change_password_wrong_current(client):
    login(client)
    r = client.post("/profile", data={"full_name": "Ahmed Ali", "phone": "01012345678",
                                      "current_password": "nope", "new_password": "NewPass123"})
    assert r.status_code == 400 and b"Current password is incorrect" in r.data


# ---------- Module 2 + 3: Account and transactions ----------
def test_tc09_view_account(client):
    login(client)
    r = client.get("/dashboard")
    assert b"EB-100000001" in r.data and b"15,000.00 EGP" in r.data


def test_tc10_deposit(client, app):
    login(client)
    client.post("/deposit", data={"amount": "500"})
    assert db(app).execute("SELECT balance FROM accounts WHERE user_id=2").fetchone()[0] == 15500


def test_tc11_deposit_invalid_amount(client, app):
    login(client)
    r = client.post("/deposit", data={"amount": "-50"})
    assert r.status_code == 400
    assert db(app).execute("SELECT balance FROM accounts WHERE user_id=2").fetchone()[0] == 15000


def test_tc12_withdraw(client, app):
    login(client)
    client.post("/withdraw", data={"amount": "1000"})
    assert db(app).execute("SELECT balance FROM accounts WHERE user_id=2").fetchone()[0] == 14000


def test_tc13_withdraw_insufficient(client, app):
    login(client, "mona.hassan@example.com", "Mona1234")
    r = client.post("/withdraw", data={"amount": "9000"})
    assert r.status_code == 400 and b"Insufficient balance" in r.data
    row = db(app).execute("SELECT status FROM transactions WHERE transaction_type='Withdraw'").fetchone()
    assert row["status"] == "Failed"


def test_tc14_transfer(client, app):
    login(client)
    client.post("/transfer", data={"amount": "1000", "to_account": "EB-100000002"})
    con = db(app)
    assert con.execute("SELECT balance FROM accounts WHERE user_id=2").fetchone()[0] == 14000
    assert con.execute("SELECT balance FROM accounts WHERE user_id=3").fetchone()[0] == 3500


def test_tc15_transfer_to_own_or_missing_account(client):
    login(client)
    r1 = client.post("/transfer", data={"amount": "10", "to_account": "EB-100000001"})
    r2 = client.post("/transfer", data={"amount": "10", "to_account": "EB-999"})
    assert b"own account" in r1.data and b"does not exist" in r2.data


def test_tc16_history_filter(client):
    login(client)
    client.post("/deposit", data={"amount": "100"})
    r = client.get("/history?from=2000-01-01&to=2099-12-31")
    assert b"TXN-" in r.data and b"Deposit" in r.data


# ---------- Modules 4-6: Admin, logs, alerts, reports ----------
def test_tc17_customer_cannot_open_admin(client):
    login(client)
    r = client.get("/admin/logs")
    assert r.status_code == 302


def test_tc18_deactivate_customer_blocks_login(client, app):
    login(client, *ADMIN)
    client.post("/admin/customers/3/deactivate")
    client.get("/logout")
    r = login(client, "mona.hassan@example.com", "Mona1234")
    assert r.status_code == 403
    assert db(app).execute("SELECT COUNT(*) FROM alerts WHERE alert_type='Deactivated Account Access'").fetchone()[0] == 1


def test_tc19_search_logs(client):
    login(client)
    client.post("/deposit", data={"amount": "100"})
    client.get("/logout")
    login(client, *ADMIN)
    r = client.get("/admin/logs?action_type=Deposit&status=Success")
    assert b"Deposit 100.00 EGP" in r.data


def test_tc20_failed_logins_alert(client, app):
    for _ in range(3):
        login(client, pw="wrong")
    assert db(app).execute("SELECT COUNT(*) FROM alerts WHERE alert_type='Multiple Failed Logins'").fetchone()[0] == 1


def test_tc21_large_transaction_alert_and_review(client, app):
    login(client)
    client.post("/deposit", data={"amount": "25000"})
    client.get("/logout")
    login(client, *ADMIN)
    alert_id = db(app).execute("SELECT alert_id FROM alerts WHERE alert_type='Large Transaction'").fetchone()[0]
    client.post(f"/admin/alerts/{alert_id}/review", data={"decision": "Dismissed"})
    assert db(app).execute("SELECT status FROM alerts WHERE alert_id=?", (alert_id,)).fetchone()[0] == "Dismissed"


def test_tc22_generate_report(client, app):
    login(client, *ADMIN)
    r = client.post("/admin/reports", data={"report_type": "Daily"})
    assert r.status_code == 200 and b"Export CSV" in r.data
    csv = client.get("/admin/reports/1/export")
    assert csv.mimetype == "text/csv" and b"Successful logins" in csv.data


def test_logs_are_read_only(app):
    con = db(app)
    con.execute("INSERT INTO audit_logs(action_type,status,log_date) VALUES ('Test','Success','2026-01-01')")
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("DELETE FROM audit_logs")
