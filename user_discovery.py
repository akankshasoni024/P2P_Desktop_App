# user_discovery.py
import sqlite3
from utils.tags import normalize_tags, tags_match

DB_FILE = "storage.db"

class UserDiscovery:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def get_all_users(self):
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("SELECT username, display_name, bio, location, interests FROM users")
        rows = cur.fetchall()
        conn.close()
        return [
            {
                "username": r[0],
                "display_name": r[1],
                "bio": r[2] or "",
                "location": r[3] or "",
                "interests": r[4] or "",
            }
            for r in rows
        ]

    def search_users(self, query):
        """Search by name or interests."""
        q = query.strip().lower()
        all_users = self.get_all_users()
        if not q:
            return all_users

        results = []
        for user in all_users:
            if q in (user["display_name"] or "").lower() \
               or q in (user["username"] or "").lower() \
               or tags_match(user["interests"], q, require_all=False):
                results.append(user)
        return results

    def get_users_by_tag(self, tag_list):
        """Filter users by multiple tags."""
        qtags = normalize_tags(tag_list)
        all_users = self.get_all_users()
        return [u for u in all_users if tags_match(u["interests"], qtags, require_all=False)]
