import sqlite3
import customtkinter as ctk
from tkinter import messagebox
import os

# Create a directory for the database if it doesn't exist
if not os.path.exists('db'):
    os.makedirs('db')

DB_FILE = "db/storage.db"

class AuthApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("User Authentication")
        self.geometry("400x420")
        self.resizable(False, False)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        # This attribute will store the user data after a successful login
        self.logged_in_user = None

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
                messagebox.showinfo("Success", f"Welcome {user[1]}!")
                # --- KEY CHANGE ---
                # 1. Store the ENTIRE user record (as a tuple).
                self.logged_in_user = user 
                # 2. Destroy the window. This will end the mainloop().
                self.destroy()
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
    """
    Creates and runs the authentication app on the main thread.
    Returns the username upon successful login, or None.
    """
    app = AuthApp()
    app.mainloop()

    # After the mainloop is finished, we return the user data that was stored.
    return app.logged_in_user

