#!/usr/bin/env python3
from ui.discover import DiscoverApp
from auth import authenticate_and_get_user
import sys
import tkinter as tk

if __name__ == "__main__":
    user = authenticate_and_get_user()
    if not user:
        print("User not authenticated. Exiting.")
        sys.exit(0)

    print("Logged in user:", user)

    app = DiscoverApp()

    try:
        # Autofill display name from login
        if hasattr(app, "display_name_entry") and isinstance(app.display_name_entry, tk.Entry):
            app.display_name_entry.delete(0, "end")
            app.display_name_entry.insert(0, user.get("display_name") or user.get("username"))
    except Exception as e:
        print("Autofill error:", e)

    app.mainloop()
