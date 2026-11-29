#SET-UP
import sqlite3
import hashlib
DB_NAME = "users.db"
def get_connection():
    return sqlite3.connect(DB_NAME, check_same_thread=False)
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()
def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            weekly_budget REAL DEFAULT 0.0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            expense_date TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT NOT NULL,
            amount_twd REAL NOT NULL,
            category TEXT NOT NULL,
            note TEXT
        )
    """)
    conn.commit()
    conn.close()
def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            weekly_budget REAL DEFAULT 0.0
        )
    """)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "weekly_budget" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN weekly_budget REAL DEFAULT 0.0")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            expense_date TEXT NOT NULL,
            amount REAL NOT NULL,
            currency TEXT NOT NULL,
            amount_twd REAL NOT NULL,
            category TEXT NOT NULL,
            note TEXT
        )
    """)
    conn.commit()
    conn.close()

#LOGIN CREDENTIALS
def register_user(username: str, password: str) -> bool:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash, weekly_budget) VALUES (?, ?, 0.0)",
            (username.strip(), hash_password(password)),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()
def verify_user(username: str, password: str) -> bool:
    conn = get_connection()
    cur = conn.execute(
        "SELECT password_hash FROM users WHERE username = ?",
        (username.strip(),),
    )
    row = cur.fetchone()
    conn.close()
    return row is not None and row[0] == hash_password(password)

#WEEKLY BUDGET
def set_weekly_budget(username: str, budget: float):
    conn = get_connection()
    conn.execute(
        "UPDATE users SET weekly_budget = ? WHERE username = ?",
        (budget, username),
    )
    conn.commit()
    conn.close()
def get_weekly_budget(username: str) -> float:
    conn = get_connection()
    cur = conn.execute(
        "SELECT weekly_budget FROM users WHERE username = ?",
        (username,),
    )
    row = cur.fetchone()
    conn.close()
    return float(row[0]) if row else 0.0

#LOGGED EXPENSES
def add_expense(
    username: str,
    expense_date: str,
    amount: float,
    currency: str,
    amount_twd: float,
    category: str,
    note: str = "",
):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO expenses (username, expense_date, amount, currency, amount_twd, category, note)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (username, expense_date, amount, currency, amount_twd, category, note),
    )
    conn.commit()
    conn.close()
def get_expenses(username: str) -> list[dict]:
    conn = get_connection()
    cur = conn.execute(
        """
        SELECT expense_date, amount, currency, amount_twd, category, note
        FROM expenses
        WHERE username = ?
        ORDER BY expense_date DESC, id DESC
        """,
        (username,),
    )
    rows = cur.fetchall()
    conn.close()

    return [
        {
            "Date": r[0],
            "Amount": r[1],
            "Currency": r[2],
            "Amount (NT$)": r[3],
            "Category": r[4],
            "Note": r[5],
        }
        for r in rows
    ]

init_db()
