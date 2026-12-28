import os
import sqlite3

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "expenses.db")


def get_connection():
    """Return a SQLite connection with dictionary-like row access."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Create database tables if they do not exist."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS weeks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_date TEXT UNIQUE NOT NULL,   -- YYYY-MM-DD (Monday)
                end_date TEXT NOT NULL,            -- YYYY-MM-DD (Sunday)
                withdrawal_amount REAL NOT NULL DEFAULT 10000.0,
                days_out INTEGER NOT NULL DEFAULT 7,
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS daily_expenses (
                date TEXT PRIMARY KEY,             -- YYYY-MM-DD
                week_id INTEGER NOT NULL,
                breakfast REAL NOT NULL DEFAULT 0.0,
                lunch REAL NOT NULL DEFAULT 0.0,
                dinner REAL NOT NULL DEFAULT 0.0,
                transport REAL NOT NULL DEFAULT 0.0,
                savings REAL NOT NULL DEFAULT 0.0,
                FOREIGN KEY (week_id) REFERENCES weeks(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS extra_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,                -- YYYY-MM-DD
                week_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                amount REAL NOT NULL,
                paid_from TEXT NOT NULL DEFAULT 'weekly'
                    CHECK (paid_from IN ('weekly', 'standby')),
                FOREIGN KEY (week_id) REFERENCES weeks(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS standby_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,                -- YYYY-MM-DD
                description TEXT NOT NULL,
                amount REAL NOT NULL               -- positive = top-up, negative = spend
            );
            """
        )


if __name__ == "__main__":
    init_db()
    print(f"Database initialized successfully at: {DB_PATH}")