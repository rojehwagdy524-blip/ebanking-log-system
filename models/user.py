"""Model: User (abstract idea) with Customer and Admin roles."""
import re

from werkzeug.security import check_password_hash, generate_password_hash

from database import Database, now

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\d{11}$")
PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,}$")


class User:
    @staticmethod
    def db():
        return Database.instance().connection()

    @staticmethod
    def validate(full_name, email, phone, password):
        """FR-UM-1 validation rules. Returns a list of error messages."""
        errors = []
        if not full_name or not full_name.strip():
            errors.append("Full name is required.")
        if not EMAIL_RE.match(email or ""):
            errors.append("Please enter a valid email address.")
        if not PHONE_RE.match(phone or ""):
            errors.append("Phone number must be 11 digits.")
        if not PASSWORD_RE.match(password or ""):
            errors.append("Password must be at least 8 characters with letters and numbers.")
        return errors

    @staticmethod
    def find_by_email(email):
        return User.db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    @staticmethod
    def find_by_id(user_id):
        return User.db().execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()

    @staticmethod
    def create_customer(full_name, email, phone, password):
        cur = User.db().execute(
            "INSERT INTO users(full_name,email,phone,password_hash,role,status,created_at)"
            " VALUES (?,?,?,?,'Customer','Active',?)",
            (full_name.strip(), email.lower(), phone, generate_password_hash(password), now()))
        return cur.lastrowid

    @staticmethod
    def check_password(user, password):
        return user is not None and check_password_hash(user["password_hash"], password)

    @staticmethod
    def update_profile(user_id, full_name, phone, new_password=None):
        db = User.db()
        db.execute("UPDATE users SET full_name = ?, phone = ? WHERE user_id = ?",
                   (full_name.strip(), phone, user_id))
        if new_password:
            db.execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                       (generate_password_hash(new_password), user_id))

    @staticmethod
    def set_status(user_id, status):
        db = User.db()
        db.execute("UPDATE users SET status = ? WHERE user_id = ? AND role = 'Customer'", (status, user_id))
        db.execute("UPDATE accounts SET status = ? WHERE user_id = ?", (status, user_id))

    @staticmethod
    def all_customers():
        return User.db().execute(
            "SELECT u.*, a.account_number, a.balance FROM users u"
            " LEFT JOIN accounts a ON a.user_id = u.user_id"
            " WHERE u.role = 'Customer' ORDER BY u.user_id").fetchall()
