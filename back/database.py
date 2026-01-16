import sqlite3

conn = sqlite3.connect("users.db")
cur = conn.cursor()

# USERS TABLE (unchanged)
cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

# DROP OLD messages TABLE (FIX)
cur.execute("DROP TABLE IF EXISTS messages")

# CREATE CORRECT messages TABLE
cur.execute("""
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room TEXT,
    sender TEXT,
    message TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
)
""")

conn.commit()
conn.close()

print("Database ready (users + messages)")
