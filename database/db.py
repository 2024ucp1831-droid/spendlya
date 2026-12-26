import sqlite3
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).resolve().parent.parent / "expense_tracker.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                description TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (id)
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def seed_db():
    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None:
            return

        today = date.today()
        days = (1, 4, 8, 12, 16, 20, 24, 27)
        expense_dates = [
            date(today.year, today.month, day).isoformat() for day in days
        ]

        expenses = [
            (24.50, "Food", expense_dates[0], "Lunch with friends"),
            (12.00, "Transport", expense_dates[1], "Bus pass top-up"),
            (85.00, "Bills", expense_dates[2], "Electricity bill"),
            (30.00, "Health", expense_dates[3], "Pharmacy"),
            (18.75, "Entertainment", expense_dates[4], "Movie ticket"),
            (56.20, "Shopping", expense_dates[5], "Household items"),
            (9.99, "Other", expense_dates[6], "Miscellaneous"),
            (14.25, "Food", expense_dates[7], "Coffee and snacks"),
        ]

        with conn:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (
                    "Demo User",
                    "demo@spendly.com",
                    generate_password_hash(
                        "demo123", method="pbkdf2:sha256"
                    ),
                ),
            )
            user_id = cursor.lastrowid
            conn.executemany(
                """
                INSERT INTO expenses (user_id, amount, category, date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (user_id, amount, category, expense_date, description)
                    for amount, category, expense_date, description in expenses
                ],
            )
    finally:
        conn.close()
