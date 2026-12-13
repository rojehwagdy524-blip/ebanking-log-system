"""Controller - Module 1: User Management (register, login, logout)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from models.account import Account
from models.user import User
from services.audit_logger import AuditLogger

bp = Blueprint("auth", __name__)


@bp.route("/")
def home():
    if session.get("role") == "Admin":
        return redirect(url_for("admin.dashboard"))
    if session.get("role") == "Customer":
        return redirect(url_for("customer.dashboard"))
    return redirect(url_for("auth.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():                                            # UC-01, FR-UM-1, FR-AM-1
    form = {}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("full_name", "email", "phone")}
        password = request.form.get("password", "")
        errors = User.validate(form["full_name"], form["email"], form["phone"], password)
        if not errors and User.find_by_email(form["email"].lower()):
            errors.append("This email is already registered.")
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("auth/register.html", form=form), 400
        user_id = User.create_customer(form["full_name"], form["email"], form["phone"], password)
        Account.create_for(user_id)
        AuditLogger.record(user_id, "Register", "New customer registered", "Success")
        flash("Registration successful. You can now log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():                                               # UC-02, FR-UM-2, FR-LM-2
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.find_by_email(email)
        if not User.check_password(user, password):
            AuditLogger.record(user["user_id"] if user else None, "Failed Login",
                               f"Invalid credentials for {email}", "Failed", email=email)
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email), 401
        if user["status"] != "Active":
            AuditLogger.record(user["user_id"], "Login Blocked",
                               f"Login attempt on deactivated account {email}", "Failed", email=email)
            flash("Your account is deactivated. Please contact the bank.", "danger")
            return render_template("auth/login.html", email=email), 403
        session.clear()
        session.permanent = True                           # NFR-4: 15 min inactivity timeout
        session.update(user_id=user["user_id"], role=user["role"], name=user["full_name"])
        AuditLogger.record(user["user_id"], "Login", "User logged in", "Success", email=email)
        return redirect(url_for("auth.home"))
    return render_template("auth/login.html", email="")


@bp.route("/logout")
def logout():                                              # UC-03, FR-UM-3
    if "user_id" in session:
        AuditLogger.record(session["user_id"], "Logout", "User logged out", "Success")
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
