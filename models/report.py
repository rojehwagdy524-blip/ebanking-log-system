"""Model: Report (FR-LM-11)."""
import csv
import io

from database import Database, now


class Report:
    @staticmethod
    def db():
        return Database.instance().connection()

    @staticmethod
    def generate(admin_id, report_type, date_from, date_to):
        db = Report.db()
        cur = db.execute(
            "INSERT INTO reports(generated_by,report_type,date_from,date_to,created_at)"
            " VALUES (?,?,?,?,?)", (admin_id, report_type, date_from, date_to, now()))
        return cur.lastrowid, Report.summary(date_from, date_to)

    @staticmethod
    def summary(date_from, date_to):
        db = Report.db()
        rng = (date_from, date_to)

        def count(sql, extra=()):
            return db.execute(sql, extra + rng).fetchone()[0]

        logins = count("SELECT COUNT(*) FROM audit_logs WHERE action_type='Login' AND status='Success'"
                       " AND date(log_date) BETWEEN date(?) AND date(?)")
        failed = count("SELECT COUNT(*) FROM audit_logs WHERE action_type='Failed Login'"
                       " AND date(log_date) BETWEEN date(?) AND date(?)")
        txns = db.execute(
            "SELECT transaction_type, status, COUNT(*) AS n, COALESCE(SUM(amount),0) AS total"
            " FROM transactions WHERE date(transaction_date) BETWEEN date(?) AND date(?)"
            " GROUP BY transaction_type, status ORDER BY transaction_type, status", rng).fetchall()
        alerts = db.execute(
            "SELECT alert_type, COUNT(*) AS n FROM alerts"
            " WHERE date(alert_date) BETWEEN date(?) AND date(?) GROUP BY alert_type", rng).fetchall()
        return {"from": date_from, "to": date_to, "logins": logins, "failed_logins": failed,
                "transactions": [dict(r) for r in txns], "alerts": [dict(r) for r in alerts]}

    @staticmethod
    def list():
        return Report.db().execute(
            "SELECT r.*, u.full_name FROM reports r JOIN users u ON u.user_id = r.generated_by"
            " ORDER BY r.report_id DESC").fetchall()

    @staticmethod
    def get(report_id):
        return Report.db().execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()

    @staticmethod
    def export(summary):
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["E-Banking Log System - Activity Report", summary["from"], summary["to"]])
        w.writerow(["Successful logins", summary["logins"]])
        w.writerow(["Failed logins", summary["failed_logins"]])
        w.writerow([])
        w.writerow(["Transaction type", "Status", "Count", "Total (EGP)"])
        for t in summary["transactions"]:
            w.writerow([t["transaction_type"], t["status"], t["n"], t["total"]])
        w.writerow([])
        w.writerow(["Alert type", "Count"])
        for a in summary["alerts"]:
            w.writerow([a["alert_type"], a["n"]])
        return out.getvalue()
