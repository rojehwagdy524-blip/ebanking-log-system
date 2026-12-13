"""Role-based access control decorators (NFR-3)."""
from functools import wraps

from flask import flash, redirect, session, url_for


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapper


def role_required(role):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") != role:
                flash("You are not allowed to open this page.", "danger")
                return redirect(url_for("auth.home"))
            return view(*args, **kwargs)
        return wrapper
    return decorator


customer_required = role_required("Customer")
admin_required = role_required("Admin")
