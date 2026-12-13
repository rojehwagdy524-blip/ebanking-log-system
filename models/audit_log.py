"""Model: AuditLog (read-only after insert - NFR-5)."""
from database import Database, now


class AuditLog:
    @staticmethod
    def db():
        return Database.instance().connection()

    @staticmethod
    def insert(user_id, action_type, description, status, transaction_id=None):
        cur = AuditLog.db().execute(
            "INSERT INTO audit_logs(user_id,transaction_id,action_type,description,status,log_date)"
            " VALUES (?,?,?,?,?,?)",
            (user_id, transaction_id, action_type, description, status, now()))
        return cur.lastrowid

    @staticmethod
    def search(user_id=None, transaction_id=None, action_type=None, status=None,
               date_from=None, date_to=None):
        """FR-LM-5/6/7: newest first, search and filter."""
        sql = ("SELECT l.*, u.full_name FROM audit_logs l"
               " LEFT JOIN users u ON u.user_id = l.user_id WHERE 1 = 1")
        args = []
        if user_id:
            sql += " AND l.user_id = ?"
            args.append(user_id)
        if transaction_id:
            sql += " AND l.transaction_id = ?"
            args.append(transaction_id.strip())
        if action_type:
            sql += " AND l.action_type = ?"
            args.append(action_type)
        if status:
            sql += " AND l.status = ?"
            args.append(status)
        if date_from:
            sql += " AND date(l.log_date) >= date(?)"
            args.append(date_from)
        if date_to:
            sql += " AND date(l.log_date) <= date(?)"
            args.append(date_to)
        sql += " ORDER BY l.log_id DESC LIMIT 500"
        return AuditLog.db().execute(sql, args).fetchall()

    @staticmethod
    def action_types():
        return [r[0] for r in AuditLog.db().execute(
            "SELECT DISTINCT action_type FROM audit_logs ORDER BY action_type")]
