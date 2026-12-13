"""Controller - Modules 4-6 (admin side): customers, logs, alerts, reports."""
from datetime import date, timedelta

from flask import (Blueprint, Response, flash, redirect, render_template, request,
                   session, url_for)

from controllers.auth_helpers import admin_required
from database import Database
from models.alert import Alert
from models.audit_log import AuditLog
from models.report import Report
from models.user import User
from services.audit_logger import AuditLogger

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_required
def dashboard():
    db = Database.instance().connection()
    stats = {
        "customers": db.execute("SELECT COUNT(*) FROM users WHERE role='Customer'").fetchone()[0],
        "active": db.execute("SELECT COUNT(*) FROM users WHERE role='Customer' AND status='Active'").fetchone()[0],
        "new_alerts": db.execute("SELECT COUNT(*) FROM alerts WHERE status='New'").fetchone()[0],
        "today_txn": db.execute("SELECT COUNT(*) FROM transactions WHERE date(transaction_date)=date('now','localtime')").fetchone()[0],
    }
    return render_template("admin/dashboard.html", stats=stats,
                           logs=AuditLog.search()[:8], alerts=Alert.list("New")[:5])


# ---------- Module 4: Customer management (UC-10, FR-UM-5, FR-UM-6) ----------
@bp.route("/customers")
@admin_required
def customers():
    return render_template("admin/customers.html", customers=User.all_customers())


@bp.route("/customers/<int:user_id>/<action>", methods=["POST"])
@admin_required
def set_status(user_id, action):
    status = "Active" if action == "activate" else "Inactive"
    customer = User.find_by_id(user_id)
    if customer is None or customer["role"] != "Customer":
        flash("Customer not found.", "danger")
        return redirect(url_for("admin.customers"))
    User.set_status(user_id, status)
    AuditLogger.record(session["user_id"], "Activate Customer" if status == "Active" else "Deactivate Customer",
                       f"{customer['full_name']} (user {user_id}) set to {status}", "Success")
    flash(f"{customer['full_name']} is now {status}.", "success")
    return redirect(request.referrer or url_for("admin.customers"))


# ---------- Module 5: Logs (UC-11, UC-12, FR-LM-5..7) ----------
@bp.route("/logs")
@admin_required
def logs():
    f = {k: request.args.get(k, "").strip() for k in
         ("user_id", "transaction_id", "action_type", "status", "from", "to")}
    user_id = int(f["user_id"]) if f["user_id"].isdigit() else None
    rows = AuditLog.search(user_id, f["transaction_id"] or None, f["action_type"] or None,
                           f["status"] or None, f["from"] or None, f["to"] or None)
    searched = any(f.values())
    AuditLogger.record(session["user_id"], "View Logs",
                       "Searched / filtered logs" if searched else "Viewed system logs", "Success")
    return render_template("admin/logs.html", rows=rows, f=f, types=AuditLog.action_types(),
                           searched=searched)


# ---------- Module 6: Alerts (UC-13, FR-LM-8..10) ----------
@bp.route("/alerts")
@admin_required
def alerts():
    status = request.args.get("status", "New")
    return render_template("admin/alerts.html", alerts=Alert.list(status or None), status=status)


@bp.route("/alerts/<int:alert_id>/review", methods=["POST"])
@admin_required
def review_alert(alert_id):
    alert = Alert.get(alert_id)
    decision = request.form.get("decision")
    if alert is None or decision not in ("Confirmed", "Dismissed"):
        flash("Invalid alert review.", "danger")
        return redirect(url_for("admin.alerts"))
    Alert.review(alert_id, session["user_id"], decision)
    text = f"Alert {alert_id} ({alert['alert_type']}) marked {decision}"
    if decision == "Confirmed" and request.form.get("deactivate") and alert["user_id"]:
        User.set_status(alert["user_id"], "Inactive")
        text += f"; customer {alert['user_id']} deactivated"
    AuditLogger.record(session["user_id"], "Review Alert", text, "Success")
    flash(text + ".", "success")
    return redirect(url_for("admin.alerts"))


# ---------- Module 7: Reports (UC-14, FR-LM-11) ----------
@bp.route("/reports", methods=["GET", "POST"])
@admin_required
def reports():
    summary = None
    if request.method == "POST":
        rtype = request.form.get("report_type", "Daily")
        today = date.today()
        if rtype == "Daily":
            d_from = d_to = today.isoformat()
        elif rtype == "Weekly":
            d_from, d_to = (today - timedelta(days=6)).isoformat(), today.isoformat()
        else:
            d_from, d_to = request.form.get("from", ""), request.form.get("to", "")
            if not d_from or not d_to or d_to < d_from:
                flash("Please choose a valid date range.", "danger")
                return render_template("admin/reports.html", reports=Report.list(), summary=None), 400
        report_id, summary = Report.generate(session["user_id"], rtype, d_from, d_to)
        summary["id"] = report_id
        AuditLogger.record(session["user_id"], "Generate Report",
                           f"{rtype} report {d_from} to {d_to}", "Success")
    return render_template("admin/reports.html", reports=Report.list(), summary=summary)


@bp.route("/reports/<int:report_id>/export")
@admin_required
def export_report(report_id):
    rep = Report.get(report_id)
    if rep is None:
        return redirect(url_for("admin.reports"))
    csv_text = Report.export(Report.summary(rep["date_from"], rep["date_to"]))
    return Response(csv_text, mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=report_{report_id}.csv"})
