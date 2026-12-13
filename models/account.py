"""Model: Account (one bank account per customer)."""
from database import Database, now


class Account:
    @staticmethod
    def db():
        return Database.instance().connection()

    @staticmethod
    def create_for(user_id):
        """FR-AM-1: unique account number, balance 0."""
        db = Account.db()
        cur = db.execute(
            "INSERT INTO accounts(user_id,account_number,balance,status,created_at)"
            " VALUES (?, 'TEMP', 0, 'Active', ?)", (user_id, now()))
        acc_id = cur.lastrowid
        number = f"EB-{100000000 + acc_id - 1}"
        # account numbers are generated from the id, so they are always unique
        if db.execute("SELECT 1 FROM accounts WHERE account_number = ?", (number,)).fetchone():
            number = f"EB-{200000000 + acc_id}"
        db.execute("UPDATE accounts SET account_number = ? WHERE account_id = ?", (number, acc_id))
        return acc_id

    @staticmethod
    def for_user(user_id):
        return Account.db().execute(
            "SELECT a.*, u.full_name FROM accounts a JOIN users u ON u.user_id = a.user_id"
            " WHERE a.user_id = ?", (user_id,)).fetchone()

    @staticmethod
    def by_number(number):
        return Account.db().execute(
            "SELECT * FROM accounts WHERE account_number = ?", (number,)).fetchone()

    @staticmethod
    def by_id(account_id):
        return Account.db().execute(
            "SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
