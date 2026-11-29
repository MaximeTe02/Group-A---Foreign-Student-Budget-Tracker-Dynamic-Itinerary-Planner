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
            password_hash TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def register_user(username: str, password: str) -> bool:
    """Create a new user. Returns False if the username already exists."""
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username.strip(), hash_password(password)),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def verify_user(username: str, password: str) -> bool:
    """Check if the username and password match."""
    conn = get_connection()
    cur = conn.execute(
        "SELECT password_hash FROM users WHERE username = ?",
        (username.strip(),),
    )
    row = cur.fetchone()
    conn.close()
    return row is not None and row[0] == hash_password(password)

init_db()