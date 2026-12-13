"""Controller - Module 3: Banking Transactions (deposit, withdraw, transfer, history)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from controllers.auth_helpers import customer_required
from models.account import Account
from models.transaction import Transaction
from services.transaction_factory import TransactionFactory

bp = Blueprint("transaction", __name__)

PAGES = {"deposit": "Deposit", "withdraw": "Withdraw", "transfer": "Transfer"}


@bp.route("/<kind>", methods=["GET", "POST"])
@customer_required
def make(kind):                                            # UC-06, UC-07, UC-08
    if kind not in PAGES:
        return redirect(url_for("customer.dashboard"))
    txn_type = PAGES[kind]
    account = Account.for_user(session["user_id"])
    if request.method == "POST":
        processor = TransactionFactory.create(txn_type, session["user_id"], account)
        result = processor.execute(request.form.get("amount"), request.form.get("to_account"))
        if result.ok:
            flash(f"{result.message} Transaction ID: {result.transaction_id}. "
                  f"New balance: {result.balance:,.2f} EGP", "success")
            return redirect(url_for("transaction.make", kind=kind))
        flash(result.message + (f" (Transaction ID: {result.transaction_id})"
                                if result.transaction_id else ""), "danger")
        account = Account.for_user(session["user_id"])
        return render_template("customer/transaction.html", kind=kind, txn_type=txn_type,
                               account=account), 400
    return render_template("customer/transaction.html", kind=kind, txn_type=txn_type, account=account)


@bp.route("/history")
@customer_required
def history():                                             # UC-09, FR-BT-8
    account = Account.for_user(session["user_id"])
    date_from = request.args.get("from") or None
    date_to = request.args.get("to") or None
    rows = Transaction.history(account["account_id"], date_from, date_to)
    return render_template("customer/history.html", rows=rows, account=account,
                           date_from=date_from or "", date_to=date_to or "")
