"""Model: Transaction."""
from datetime import datetime

from database import Database, now


class Transaction:
    @staticmethod
    def db():
        return Database.instance().connection()

    @staticmethod
    def next_id():
        """FR-BT-7: TXN-YYYYMMDD-NNNN."""
        day = datetime.now().strftime("%Y%m%d")
        prefix = f"TXN-{day}-"
        row = Transaction.db().execute(
            "SELECT transaction_id FROM transactions WHERE transaction_id LIKE ?"
            " ORDER BY transaction_id DESC LIMIT 1", (prefix + "%",)).fetchone()
        n = int(row[0].split("-")[-1]) + 1 if row else 1
        return f"{prefix}{n:04d}"

    @staticmethod
    def save(txn_type, amount, status, from_acc=None, to_acc=None):
        txn_id = Transaction.next_id()
        Transaction.db().execute(
            "INSERT INTO transactions(transaction_id,from_account_id,to_account_id,"
            "transaction_type,amount,status,transaction_date) VALUES (?,?,?,?,?,?,?)",
            (txn_id, from_acc, to_acc, txn_type, amount, status, now()))
        return txn_id

    @staticmethod
    def history(account_id, date_from=None, date_to=None):
        """FR-BT-8: history with optional date filter."""
        sql = ("SELECT t.*, fa.account_number AS from_number, ta.account_number AS to_number"
               " FROM transactions t"
               " LEFT JOIN accounts fa ON fa.account_id = t.from_account_id"
               " LEFT JOIN accounts ta ON ta.account_id = t.to_account_id"
               " WHERE (t.from_account_id = ? OR t.to_account_id = ?)")
        args = [account_id, account_id]
        if date_from:
            sql += " AND date(t.transaction_date) >= date(?)"
            args.append(date_from)
        if date_to:
            sql += " AND date(t.transaction_date) <= date(?)"
            args.append(date_to)
        sql += " ORDER BY t.transaction_date DESC, t.transaction_id DESC"
        return Transaction.db().execute(sql, args).fetchall()
