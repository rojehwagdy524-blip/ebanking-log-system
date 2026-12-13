"""Banking transactions - Factory Method design pattern.

TransactionFactory.create("Deposit" | "Withdraw" | "Transfer") returns the
matching processor object. Every processor follows the same steps
(validate -> apply -> save -> log) so the controller code stays the same for all
three transaction types.
"""
from database import Database
from models.account import Account
from models.transaction import Transaction
from services.audit_logger import AuditLogger


class TransactionResult:
    def __init__(self, ok, message, transaction_id=None, balance=None):
        self.ok, self.message = ok, message
        self.transaction_id, self.balance = transaction_id, balance


class TransactionProcessor:
    txn_type = ""

    def __init__(self, user_id, account):
        self.user_id = user_id
        self.account = account

    def _fail(self, amount, reason, save=True, to_acc=None):
        """Record a failed attempt (FR-BT-7, FR-LM-3)."""
        txn_id = None
        if save:
            from_acc, to = self._accounts(to_acc)
            txn_id = Transaction.save(self.txn_type, amount, "Failed", from_acc, to)
        Database.instance().connection().commit()
        AuditLogger.record(self.user_id, self.txn_type, f"{self.txn_type} failed: {reason}",
                           "Failed", txn_id, amount=amount, account_id=self.account["account_id"],
                           account_number=self.account["account_number"])
        Database.instance().connection().commit()
        return TransactionResult(False, reason, txn_id)

    def _accounts(self, to_acc):
        raise NotImplementedError

    def execute(self, amount, to_number=None):
        # FR-BT-4: amount > 0 and account active
        try:
            amount = round(float(amount), 2)
        except (TypeError, ValueError):
            amount = 0
        if amount <= 0:
            return self._fail(amount, "Amount must be greater than zero.", save=False)
        if self.account["status"] != "Active":
            return self._fail(amount, "Your account is not active.")
        return self.process(amount, to_number)

    def process(self, amount, to_number):
        raise NotImplementedError

    def _success(self, amount, description, to_acc=None):
        db = Database.instance().connection()
        from_acc, to = self._accounts(to_acc)
        txn_id = Transaction.save(self.txn_type, amount, "Success", from_acc, to)
        db.commit()
        AuditLogger.record(self.user_id, self.txn_type, description, "Success", txn_id,
                           amount=amount, account_id=self.account["account_id"],
                           account_number=self.account["account_number"])
        db.commit()
        balance = Account.by_id(self.account["account_id"])["balance"]
        return TransactionResult(True, f"{self.txn_type} completed successfully.", txn_id, balance)


class DepositProcessor(TransactionProcessor):
    txn_type = "Deposit"

    def _accounts(self, to_acc):
        return None, self.account["account_id"]

    def process(self, amount, to_number):
        db = Database.instance().connection()
        db.execute("UPDATE accounts SET balance = balance + ? WHERE account_id = ?",
                   (amount, self.account["account_id"]))
        return self._success(amount, f"Deposit {amount:,.2f} EGP")


class WithdrawProcessor(TransactionProcessor):
    txn_type = "Withdraw"

    def _accounts(self, to_acc):
        return self.account["account_id"], None

    def process(self, amount, to_number):
        fresh = Account.by_id(self.account["account_id"])
        if fresh["balance"] < amount:                       # FR-BT-5
            return self._fail(amount, "Insufficient balance.")
        Database.instance().connection().execute(
            "UPDATE accounts SET balance = balance - ? WHERE account_id = ?",
            (amount, self.account["account_id"]))
        return self._success(amount, f"Withdraw {amount:,.2f} EGP")


class TransferProcessor(TransactionProcessor):
    txn_type = "Transfer"

    def _accounts(self, to_acc):
        return self.account["account_id"], to_acc

    def process(self, amount, to_number):
        dest = Account.by_number((to_number or "").strip().upper())
        # FR-BT-3: destination must exist, be active and be a different account
        if dest is None:
            return self._fail(amount, "Destination account does not exist.")
        if dest["account_id"] == self.account["account_id"]:
            return self._fail(amount, "You cannot transfer to your own account.", to_acc=dest["account_id"])
        if dest["status"] != "Active":
            return self._fail(amount, "Destination account is not active.", to_acc=dest["account_id"])
        fresh = Account.by_id(self.account["account_id"])
        if fresh["balance"] < amount:                       # FR-BT-5
            return self._fail(amount, "Insufficient balance.", to_acc=dest["account_id"])
        db = Database.instance().connection()
        try:                                                # FR-BT-6 / NFR-12: atomic
            db.execute("UPDATE accounts SET balance = balance - ? WHERE account_id = ?",
                       (amount, self.account["account_id"]))
            db.execute("UPDATE accounts SET balance = balance + ? WHERE account_id = ?",
                       (amount, dest["account_id"]))
        except Exception:
            db.rollback()
            return self._fail(amount, "Transfer could not be completed.", to_acc=dest["account_id"])
        return self._success(amount, f"Transfer {amount:,.2f} EGP to {dest['account_number']}",
                             to_acc=dest["account_id"])


class TransactionFactory:
    _types = {"Deposit": DepositProcessor, "Withdraw": WithdrawProcessor,
              "Transfer": TransferProcessor}

    @classmethod
    def create(cls, txn_type, user_id, account):
        if txn_type not in cls._types:
            raise ValueError(f"Unknown transaction type: {txn_type}")
        return cls._types[txn_type](user_id, account)
