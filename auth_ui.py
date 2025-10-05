import customtkinter as ctk
from tkinter import messagebox

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class AuthWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("P2P App - Login / Signup")
        self.geometry("400x500")

        # container frame
        self.container = ctk.CTkFrame(self, corner_radius=15)
        self.container.pack(pady=40, padx=20, fill="both", expand=True)

        self.current_frame = None
        self.show_login()

    def clear_frame(self):
        if self.current_frame is not None:
            self.current_frame.destroy()

    def show_login(self):
        self.clear_frame()
        self.current_frame = LoginFrame(self.container, switch_to_signup=self.show_signup)
        self.current_frame.pack(fill="both", expand=True)

    def show_signup(self):
        self.clear_frame()
        self.current_frame = SignupFrame(self.container, switch_to_login=self.show_login)
        self.current_frame.pack(fill="both", expand=True)


class LoginFrame(ctk.CTkFrame):
    def __init__(self, master, switch_to_signup):
        super().__init__(master, corner_radius=15)
        self.switch_to_signup = switch_to_signup

        title = ctk.CTkLabel(self, text="🔒 Welcome to P2P App", font=("Arial", 20, "bold"))
        title.pack(pady=20)

        self.username = ctk.CTkEntry(self, placeholder_text="Username", width=250)
        self.username.pack(pady=10)

        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*", width=250)
        self.password.pack(pady=10)

        login_btn = ctk.CTkButton(self, text="Login", width=250, command=self.login_action)
        login_btn.pack(pady=20)

        ctk.CTkLabel(self, text="Don't have an account?").pack(pady=(10, 0))
        signup_btn = ctk.CTkButton(self, text="Sign Up", fg_color="green", hover_color="darkgreen",
                                   width=250, command=self.switch_to_signup)
        signup_btn.pack(pady=10)

    def login_action(self):
        user = self.username.get()
        pwd = self.password.get()
        if user and pwd:
            messagebox.showinfo("Login", f"Logged in as {user}")
            self.master.master.destroy()  # Close window after login
        else:
            messagebox.showwarning("Error", "Please enter username and password")


class SignupFrame(ctk.CTkFrame):
    def __init__(self, master, switch_to_login):
        super().__init__(master, corner_radius=15)
        self.switch_to_login = switch_to_login

        title = ctk.CTkLabel(self, text="👤 Create a New Account", font=("Arial", 20, "bold"))
        title.pack(pady=20)

        self.username = ctk.CTkEntry(self, placeholder_text="Username", width=250)
        self.username.pack(pady=10)

        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*", width=250)
        self.password.pack(pady=10)

        self.confirm_password = ctk.CTkEntry(self, placeholder_text="Confirm Password", show="*", width=250)
        self.confirm_password.pack(pady=10)

        signup_btn = ctk.CTkButton(self, text="Sign Up", fg_color="green", hover_color="darkgreen",
                                   width=250, command=self.signup_action)
        signup_btn.pack(pady=20)

        ctk.CTkLabel(self, text="Already have an account?").pack(pady=(10, 0))
        login_btn = ctk.CTkButton(self, text="Login", fg_color="blue", hover_color="darkblue",
                                  width=250, command=self.switch_to_login)
        login_btn.pack(pady=10)

    def signup_action(self):
        user = self.username.get()
        pwd = self.password.get()
        confirm_pwd = self.confirm_password.get()

        if not user or not pwd or not confirm_pwd:
            messagebox.showwarning("Error", "All fields are required")
            return
        if pwd != confirm_pwd:
            messagebox.showwarning("Error", "Passwords do not match")
            return

        messagebox.showinfo("Signup", f"Account created for {user}")
        self.switch_to_login()


if __name__ == "__main__":
    app = AuthWindow()
    app.mainloop()
