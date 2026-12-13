"""Suspicious activity detection.

* Strategy design pattern: every rule SR-1..SR-5 is its own class with the same
  check(event) method, so rules can be added or removed without touching the
  detector.
* Observer design pattern: SuspiciousActivityDetector is an observer of
  AuditLogger and receives every new log entry through update(event).
"""
from database import Database
from models.alert import Alert

TXN_ACTIONS = ("Deposit", "Withdraw", "Transfer")
WINDOW = "-10 minutes"


def _db():
    return Database.instance().connection()


class Rule:
    rule_id = ""
    alert_type = ""

    def check(self, event):
        """Return an alert description if the rule matches, otherwise None."""
        raise NotImplementedError


class MultipleFailedLoginsRule(Rule):          # SR-1
    rule_id, alert_type = "SR-1", "Multiple Failed Logins"

    def check(self, event):
        if event["action_type"] != "Failed Login":
            return None
        email = event.get("email", "")
        n = _db().execute(
            "SELECT COUNT(*) FROM audit_logs WHERE action_type = 'Failed Login'"
            " AND description LIKE ? AND log_date >= datetime('now','localtime',?)",
            (f"%{email}%", WINDOW)).fetchone()[0]
        if n >= 3:
            return f"{n} failed logins within 10 minutes for {email}"
        return None


class LargeTransactionRule(Rule):              # SR-2
    rule_id, alert_type = "SR-2", "Large Transaction"
    LIMIT = 20000

    def check(self, event):
        if event["action_type"] in TXN_ACTIONS and float(event.get("amount") or 0) > self.LIMIT:
            return (f"{event['action_type']} of {float(event['amount']):,.2f} EGP"
                    f" ({event.get('transaction_id') or 'no ID'}) is above 20,000 EGP")
        return None


def _account_txn_count(account_id, failed_only=False):
    sql = ("SELECT COUNT(*) FROM transactions WHERE (from_account_id = ?"
           " OR (transaction_type = 'Deposit' AND to_account_id = ?))"
           " AND transaction_date >= datetime('now','localtime',?)")
    if failed_only:
        sql += " AND status = 'Failed'"
    return _db().execute(sql, (account_id, account_id, WINDOW)).fetchone()[0]


class HighFrequencyRule(Rule):                 # SR-3
    rule_id, alert_type = "SR-3", "High Transaction Frequency"

    def check(self, event):
        acc = event.get("account_id")
        if event["action_type"] in TXN_ACTIONS and acc:
            n = _account_txn_count(acc)
            if n > 5:
                return f"{n} transactions within 10 minutes from account {event.get('account_number')}"
        return None


class RepeatedFailedTransactionsRule(Rule):    # SR-4
    rule_id, alert_type = "SR-4", "Repeated Failed Transactions"

    def check(self, event):
        acc = event.get("account_id")
        if event["action_type"] in TXN_ACTIONS and event["status"] == "Failed" and acc:
            n = _account_txn_count(acc, failed_only=True)
            if n >= 3:
                return f"{n} failed transactions within 10 minutes from account {event.get('account_number')}"
        return None


class DeactivatedAccountAccessRule(Rule):      # SR-5
    rule_id, alert_type = "SR-5", "Deactivated Account Access"

    def check(self, event):
        if event["action_type"] == "Login Blocked":
            return f"Login attempt on deactivated account {event.get('email')}"
        return None


class SuspiciousActivityDetector:
    """Observer: checks each new audit-log entry against all rules (FR-LM-8, FR-LM-9)."""

    def __init__(self, rules=None):
        self.rules = rules or [MultipleFailedLoginsRule(), LargeTransactionRule(),
                               HighFrequencyRule(), RepeatedFailedTransactionsRule(),
                               DeactivatedAccountAccessRule()]

    def update(self, event):
        for rule in self.rules:
            description = rule.check(event)
            if description and not Alert.recent_exists(rule.alert_type, description):
                Alert.create(event["log_id"], rule.alert_type, description)
