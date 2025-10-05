import sqlite3
import customtkinter as ctk
from tkinter import messagebox

DB_FILE = "storage.db"

class AuthApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("User Authentication")
        self.geometry("400x420")
        self.resizable(False, False)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.create_users_table()
        self.show_login()

    def create_users_table(self):
        conn = sqlite3.connect(DB_FILE)
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                display_name TEXT,
                bio TEXT DEFAULT '',
                location TEXT DEFAULT '',
                interests TEXT DEFAULT ''
            )
        """)
        conn.commit()
        conn.close()

    def clear_frame(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.clear_frame()

        ctk.CTkLabel(self, text="Login", font=("Helvetica", 22, "bold")).pack(pady=20)

        username = ctk.CTkEntry(self, placeholder_text="Username", width=240)
        username.pack(pady=10)
        password = ctk.CTkEntry(self, placeholder_text="Password", show="*", width=240)
        password.pack(pady=10)

        def handle_login():
            u, p = username.get().strip(), password.get().strip()
            if not u or not p:
                messagebox.showerror("Error", "All fields are required")
                return

            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE username=? AND password=?", (u, p))
            user = cur.fetchone()
            conn.close()

            if user:
                messagebox.showinfo("Success", f"Welcome {user[3]}!")
                self.destroy()
                import main
                self.logged_in_user = user[3]
                self.destroy()     # pass display_name
            else:
                messagebox.showerror("Error", "Invalid username or password")

        ctk.CTkButton(self, text="Login", command=handle_login, width=160).pack(pady=10)
        ctk.CTkButton(self, text="Create Account", command=self.show_signup, width=160).pack(pady=5)

    def show_signup(self):
        self.clear_frame()

        ctk.CTkLabel(self, text="Sign Up", font=("Helvetica", 22, "bold")).pack(pady=20)

        username = ctk.CTkEntry(self, placeholder_text="Username", width=240)
        username.pack(pady=10)
        password = ctk.CTkEntry(self, placeholder_text="Password", show="*", width=240)
        password.pack(pady=10)
        display_name = ctk.CTkEntry(self, placeholder_text="Display Name", width=240)
        display_name.pack(pady=10)

        def handle_signup():
            u, p, d = username.get().strip(), password.get().strip(), display_name.get().strip()
            if not u or not p or not d:
                messagebox.showerror("Error", "All fields are required")
                return

            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            try:
                cur.execute("INSERT INTO users (username, password, display_name) VALUES (?, ?, ?)", (u, p, d))
                conn.commit()
                messagebox.showinfo("Success", "Account created successfully!")
                self.show_login()
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "Username already exists")
            finally:
                conn.close()

        ctk.CTkButton(self, text="Sign Up", command=handle_signup, width=160).pack(pady=10)
        ctk.CTkButton(self, text="Back to Login", command=self.show_login, width=160).pack(pady=5)

def authenticate_and_get_user():
    import threading

    user_result = {}

    def start_auth():
        app = AuthApp()
        app.mainloop()
        # We'll store the result when login happens
        user_result['name'] = getattr(app, 'logged_in_user', None)

    t = threading.Thread(target=start_auth)
    t.start()
    t.join()

    return user_result.get('name')


if __name__ == "__main__":
    app = AuthApp()
    app.mainloop()
