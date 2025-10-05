import sqlite3
import hashlib

DB_FILE = "users.db"

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# Demo users list
demo_users = [
    ("vishwas", hash_password("12345"), "Vishwas Chhabra"),
    ("akanksha", hash_password("abcde"), "Akanksha Soni"),
]

# Create DB and table
conn = sqlite3.connect(DB_FILE)
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        display_name TEXT
    )
""")

# Insert demo users (skip if already exists)
for username, password, display_name in demo_users:
    try:
        cursor.execute("INSERT INTO users (username, password, display_name) VALUES (?, ?, ?)",
                       (username, password, display_name))
    except sqlite3.IntegrityError:
        pass

conn.commit()
conn.close()

print("✅ Demo users added successfully!")
print("Login with:")
print(" - Username: vishwas | Password: 12345")
print(" - Username: akanksha | Password: abcde")
