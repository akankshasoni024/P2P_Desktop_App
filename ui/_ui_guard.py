# ui/_ui_guard.py
import threading

def assert_ui_thread():
    assert threading.current_thread() is threading.main_thread(), \
        "Tk UI created from non-main thread!"
