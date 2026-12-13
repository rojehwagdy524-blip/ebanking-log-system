"""E-Banking Log System - application entry point (MVC).

Model      -> models/        (User, Account, Transaction, AuditLog, Alert, Report)
View       -> templates/     (HTML + Bootstrap 5)
Controller -> controllers/   (Flask blueprints)
Services   -> services/      (AuditLogger, SuspiciousActivityDetector, TransactionFactory)

Run:  python app.py   then open http://127.0.0.1:5000
"""
import os
from datetime import timedelta

from flask import Flask

from controllers import admin_controller, auth_controller, customer_controller, transaction_controller
from database import Database
from services.audit_logger import AuditLogger
from services.detection_rules import SuspiciousActivityDetector


def create_app(db_path=None, testing=False):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "change-this-secret-key"),
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=15),     # NFR-4
        SESSION_COOKIE_HTTPONLY=True,
        TESTING=testing,
    )
    db_path = db_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "ebanking.db")
    db = Database(db_path)                                    # Singleton
    db.init_schema()
    app.teardown_appcontext(Database.close)

    AuditLogger.attach(SuspiciousActivityDetector())          # Observer

    for module in (auth_controller, customer_controller, transaction_controller, admin_controller):
        app.register_blueprint(module.bp)

    @app.template_filter("egp")
    def egp(value):
        return f"{float(value or 0):,.2f} EGP"

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
