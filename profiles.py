import sqlite3
import customtkinter as ctk
from tkinter import messagebox

DB_FILE = "storage.db"

class ProfileManager(ctk.CTkToplevel):
    def __init__(self, username):
        super().__init__()
        self.username = username
        self.title(f"Profile - {username}")
        self.geometry("480x420")
        self.resizable(False, False)
        ctk.set_appearance_mode("dark")

        ctk.CTkLabel(self, text=f"Edit Profile ({username})", font=("Helvetica", 20, "bold")).pack(pady=20)

        self.display_name = ctk.CTkEntry(self, placeholder_text="Display Name", width=280)
        self.display_name.pack(pady=10)

        self.bio = ctk.CTkTextbox(self, width=280, height=80)
        self.bio.pack(pady=10)
        self.bio.insert("1.0", "")

        self.location = ctk.CTkEntry(self, placeholder_text="Location", width=280)
        self.location.pack(pady=10)

        self.interests = ctk.CTkEntry(self, placeholder_text="Interests (comma separated)", width=280)
        self.interests.pack(pady=10)

        ctk.CTkButton(self, text="Save Changes", command=self.save_profile, width=160).pack(pady=15)
        self.load_profile()

    def load_profile(self):
        conn = sqlite3.connect(DB_FILE)
        cur = conn.cursor()
        cur.execute("SELECT display_name, bio, location, interests FROM users WHERE username=?", (self.username,))
        row = cur.fetchone()
        conn.close()

        if row:
            self.display_name.insert(0, row[0] or "")
            self.bio.delete("1.0", "end")
            self.bio.insert("1.0", row[1] or "")
            self.location.insert(0, row[2] or "")
            self.interests.insert(0, row[3] or "")

    def save_profile(self):
        display_name = self.display_name.get().strip()
        bio = self.bio.get("1.0", "end").strip()
        location = self.location.get().strip()
        interests = self.interests.get().strip()

        conn = sqlite3.connect(DB_FILE)
        cur = conn.cursor()
        cur.execute("""
            UPDATE users
            SET display_name=?, bio=?, location=?, interests=?
            WHERE username=?
        """, (display_name, bio, location, interests, self.username))
        conn.commit()
        conn.close()
        messagebox.showinfo("Success", "Profile updated successfully!")


if __name__ == "__main__":
    app = ProfileManager("demo_user")
    app.mainloop()
