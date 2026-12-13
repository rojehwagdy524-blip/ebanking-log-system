"""Model: Alert."""
from database import Database, now


class Alert:
    @staticmethod
    def db():
        return Database.instance().connection()

    @staticmethod
    def create(log_id, alert_type, description):
        cur = Alert.db().execute(
            "INSERT INTO alerts(log_id,alert_type,description,status,alert_date)"
            " VALUES (?,?,?,'New',?)", (log_id, alert_type, description, now()))
        return cur.lastrowid

    @staticmethod
    def recent_exists(alert_type, description, minutes=10):
        return Alert.db().execute(
            "SELECT 1 FROM alerts WHERE alert_type = ? AND description = ?"
            " AND alert_date >= datetime('now','localtime', ?)",
            (alert_type, description, f"-{minutes} minutes")).fetchone() is not None

    @staticmethod
    def list(status=None):
        sql = ("SELECT a.*, l.user_id, l.transaction_id, l.action_type, u.full_name AS user_name,"
               " r.full_name AS reviewer FROM alerts a"
               " JOIN audit_logs l ON l.log_id = a.log_id"
               " LEFT JOIN users u ON u.user_id = l.user_id"
               " LEFT JOIN users r ON r.user_id = a.reviewed_by")
        args = []
        if status:
            sql += " WHERE a.status = ?"
            args.append(status)
        sql += " ORDER BY a.alert_id DESC"
        return Alert.db().execute(sql, args).fetchall()

    @staticmethod
    def get(alert_id):
        return Alert.db().execute(
            "SELECT a.*, l.user_id FROM alerts a JOIN audit_logs l ON l.log_id = a.log_id"
            " WHERE a.alert_id = ?", (alert_id,)).fetchone()

    @staticmethod
    def review(alert_id, admin_id, decision):
        Alert.db().execute("UPDATE alerts SET status = ?, reviewed_by = ? WHERE alert_id = ?",
                           (decision, admin_id, alert_id))
