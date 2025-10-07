#!/usr/bin/env python3
from ui.discover import DiscoverApp
from auth import authenticate_and_get_user
import sys

# This file starts the application.

if __name__ == "__main__":
    # This returns a tuple with all user data, e.g., (1, 'user1', 'pass', 'User One', ...)
    user_data_tuple = authenticate_and_get_user()
    
    if not user_data_tuple:
        print("User not authenticated. Exiting.")
        sys.exit(0)

    # Convert the database tuple into a more user-friendly dictionary
    user = {
        "id": user_data_tuple[0],
        "username": user_data_tuple[1],
        "password": user_data_tuple[2],
        "display_name": user_data_tuple[3],
        "bio": user_data_tuple[4],
        "location": user_data_tuple[5],
        "interests": user_data_tuple[6]
    }

    print("Logged in user:", user["username"])

    # --- KEY CHANGE ---
    # We now pass the entire 'user' dictionary into the DiscoverApp.
    # This resolves the TypeError.
    app = DiscoverApp(current_user=user)
    app.mainloop()

