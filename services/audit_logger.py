"""AuditLogger - Observer design pattern (Subject).

Every controller calls AuditLogger.record(...). The logger saves the log entry
(FR-LM-1..4) and then notifies every registered observer. The
SuspiciousActivityDetector is registered as an observer, so each new log entry
is checked against rules SR-1..SR-5 without the controllers knowing about it.
"""
from models.audit_log import AuditLog


class AuditLogger:
    _observers = []

    @classmethod
    def attach(cls, observer):
        if not any(type(o) is type(observer) for o in cls._observers):
            cls._observers.append(observer)

    @classmethod
    def detach(cls, observer):
        if observer in cls._observers:
            cls._observers.remove(observer)

    @classmethod
    def record(cls, user_id, action_type, description, status="Success",
               transaction_id=None, **context):
        log_id = AuditLog.insert(user_id, action_type, description, status, transaction_id)
        event = {"log_id": log_id, "user_id": user_id, "action_type": action_type,
                 "status": status, "transaction_id": transaction_id, **context}
        for observer in cls._observers:
            observer.update(event)
        AuditLog.db().commit()          # NFR-13: logs are saved immediately
        return log_id
