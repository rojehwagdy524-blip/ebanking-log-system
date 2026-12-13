"""Database access - Singleton design pattern.

Only one Database object exists in the whole application. It knows where the
SQLite file is and hands out one connection per request.
"""
import os
import sqlite3
from datetime import datetime

from flask import g
from werkzeug.security import generate_password_hash


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    _instance = None

    def __new__(cls, path=None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.path = path
        elif path:
            cls._instance.path = path
        return cls._instance

    @classmethod
    def instance(cls):
        return cls()

    def connection(self):
        """One connection per request (stored on flask.g)."""
        if "db" not in g:
            g.db = sqlite3.connect(self.path)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @staticmethod
    def close(_exc=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def init_schema(self, seed=True):
        here = os.path.dirname(os.path.abspath(__file__))
        con = sqlite3.connect(self.path)
        with open(os.path.join(here, "schema.sql"), encoding="utf-8") as f:
            con.executescript(f.read())
        if seed and con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            self._seed(con)
        con.commit()
        con.close()

    @staticmethod
    def _seed(con):
        t = now()
        users = [
            ("System Admin", "admin@ebank.com", "01198765432", "Admin@123", "Admin"),
            ("Ahmed Ali", "ahmed.ali@example.com", "01012345678", "Ahmed1234", "Customer"),
            ("Mona Hassan", "mona.hassan@example.com", "01234567890", "Mona1234", "Customer"),
        ]
        for name, email, phone, pw, role in users:
            cur = con.execute(
                "INSERT INTO users(full_name,email,phone,password_hash,role,status,created_at)"
                " VALUES (?,?,?,?,?,'Active',?)",
                (name, email, phone, generate_password_hash(pw), role, t))
            if role == "Customer":
                uid = cur.lastrowid
                con.execute(
                    "INSERT INTO accounts(user_id,account_number,balance,status,created_at)"
                    " VALUES (?,?,?,'Active',?)",
                    (uid, f"EB-{100000000 + uid - 1}", 15000 if uid == 2 else 2500, t))
