"""Controller - Module 2: Account Management + profile (customer side)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from controllers.auth_helpers import customer_required
from models.account import Account
from models.transaction import Transaction
from models.user import PASSWORD_RE, PHONE_RE, User
from services.audit_logger import AuditLogger

bp = Blueprint("customer", __name__)


@bp.route("/dashboard")
@customer_required
def dashboard():                                           # UC-05, FR-AM-2, FR-AM-3
    account = Account.for_user(session["user_id"])
    recent = Transaction.history(account["account_id"])[:5]
    return render_template("customer/dashboard.html", account=account, recent=recent)


@bp.route("/profile", methods=["GET", "POST"])
@customer_required
def profile():                                             # UC-04, FR-UM-4
    user = User.find_by_id(session["user_id"])
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        errors = []
        if not full_name:
            errors.append("Full name is required.")
        if not PHONE_RE.match(phone):
            errors.append("Phone number must be 11 digits.")
        if new:
            if not User.check_password(user, current):
                errors.append("Current password is incorrect.")
            elif not PASSWORD_RE.match(new):
                errors.append("New password must be at least 8 characters with letters and numbers.")
        if errors:
            for e in errors:
                flash(e, "danger")
            AuditLogger.record(user["user_id"], "Profile Update", "; ".join(errors), "Failed")
            return render_template("customer/profile.html", user=user), 400
        User.update_profile(user["user_id"], full_name, phone, new or None)
        session["name"] = full_name
        AuditLogger.record(user["user_id"], "Profile Update",
                           "Profile updated" + (" (password changed)" if new else ""), "Success")
        flash("Profile updated successfully.", "success")
        return redirect(url_for("customer.profile"))
    return render_template("customer/profile.html", user=user)
