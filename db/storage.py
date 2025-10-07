# storage.py
import sqlite3
import time
from utils.tags import tags_to_str, normalize_tags, tags_match

DB_FILE = "storage.db"

class Storage:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        self._ensure_tables()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _ensure_tables(self):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS friends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                ip TEXT,
                port INTEGER,
                last_seen REAL,
                tags TEXT DEFAULT ''
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                display_name TEXT,
                bio TEXT,
                location TEXT,
                interests TEXT
            )
        """)
        
        conn.commit()
        conn.close()

    @staticmethod
    def make_key(name, ip, port):
        return f"{name}|{ip}|{port}"

    def upsert_friend(self, name, ip, port, last_seen=None, tags=None):
        """Create or update friend; tags optional."""
        tstr = tags_to_str(tags) if tags else ""
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT id FROM friends WHERE ip=? AND port=?", (ip, port))
        row = cur.fetchone()
        if row:
            cur.execute("""
                UPDATE friends
                SET name=?, last_seen=?, tags=COALESCE(NULLIF(?,''), tags)
                WHERE ip=? AND port=?
            """, (name, last_seen or time.time(), tstr, ip, port))
        else:
            cur.execute("""
                INSERT INTO friends (name, ip, port, last_seen, tags)
                VALUES (?, ?, ?, ?, ?)
            """, (name, ip, port, last_seen or time.time(), tstr))
        conn.commit()
        conn.close()

    def set_friend_tags(self, ip, port, tags):
        tstr = tags_to_str(tags)
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("UPDATE friends SET tags=? WHERE ip=? AND port=?", (tstr, ip, port))
        conn.commit()
        conn.close()

    def get_friends(self):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT name, ip, port, last_seen, tags FROM friends ORDER BY last_seen DESC")
        rows = cur.fetchall()
        conn.close()
        return [
            {"name": r[0], "ip": r[1], "port": r[2], "last_seen": r[3], "tags": r[4] or ""}
            for r in rows
        ]

    def get_friends_by_tags(self, query_tags, require_all=True):
        """Return filtered friends by tag query."""
        q = normalize_tags(query_tags)
        all_f = self.get_friends()
        return [f for f in all_f if tags_match(f.get("tags", ""), q, require_all=require_all)]

    def remove_friend(self, key):
        name, ip, port = key.split("|")
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("DELETE FROM friends WHERE ip=? AND port=?", (ip, port))
        conn.commit()
        conn.close()
