-- E-Banking Log System - database schema (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name      VARCHAR(100) NOT NULL,
    email          VARCHAR(100) NOT NULL UNIQUE,
    phone          VARCHAR(15)  NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,
    role           VARCHAR(10)  NOT NULL CHECK (role IN ('Customer','Admin')),
    status         VARCHAR(10)  NOT NULL DEFAULT 'Active' CHECK (status IN ('Active','Inactive')),
    created_at     DATETIME     NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    account_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL UNIQUE REFERENCES users(user_id),
    account_number  VARCHAR(20) NOT NULL UNIQUE,
    balance         DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (balance >= 0),
    status          VARCHAR(10) NOT NULL DEFAULT 'Active' CHECK (status IN ('Active','Inactive')),
    created_at      DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id    VARCHAR(20) PRIMARY KEY,
    from_account_id   INTEGER NULL REFERENCES accounts(account_id),
    to_account_id     INTEGER NULL REFERENCES accounts(account_id),
    transaction_type  VARCHAR(10) NOT NULL CHECK (transaction_type IN ('Deposit','Withdraw','Transfer')),
    amount            DECIMAL(12,2) NOT NULL CHECK (amount > 0),
    status            VARCHAR(10) NOT NULL CHECK (status IN ('Success','Failed')),
    transaction_date  DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NULL REFERENCES users(user_id),
    transaction_id  VARCHAR(20) NULL REFERENCES transactions(transaction_id),
    action_type     VARCHAR(30) NOT NULL,
    description     VARCHAR(255),
    status          VARCHAR(10) NOT NULL CHECK (status IN ('Success','Failed')),
    log_date        DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id       INTEGER NOT NULL REFERENCES audit_logs(log_id),
    reviewed_by  INTEGER NULL REFERENCES users(user_id),
    alert_type   VARCHAR(30) NOT NULL,
    description  VARCHAR(255),
    status       VARCHAR(10) NOT NULL DEFAULT 'New' CHECK (status IN ('New','Confirmed','Dismissed')),
    alert_date   DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    report_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    generated_by  INTEGER NOT NULL REFERENCES users(user_id),
    report_type   VARCHAR(20) NOT NULL CHECK (report_type IN ('Daily','Weekly','Custom')),
    date_from     DATE NOT NULL,
    date_to       DATE NOT NULL,
    created_at    DATETIME NOT NULL,
    CHECK (date_to >= date_from)
);

-- NFR-5: audit logs are read-only (no update / delete allowed)
CREATE TRIGGER IF NOT EXISTS audit_logs_no_update BEFORE UPDATE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'Audit logs are read-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_logs_no_delete BEFORE DELETE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'Audit logs are read-only'); END;

-- NFR-10: indexes for fast log search / filter
CREATE INDEX IF NOT EXISTS idx_logs_user  ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_logs_txn   ON audit_logs(transaction_id);
CREATE INDEX IF NOT EXISTS idx_logs_date  ON audit_logs(log_date);
CREATE INDEX IF NOT EXISTS idx_txn_from   ON transactions(from_account_id, transaction_date);
