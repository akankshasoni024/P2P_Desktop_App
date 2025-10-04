#!/usr/bin/env python3
from __future__ import annotations
import queue
import random
import time
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional

from net.presence import Presence
from net.inbox import InboxServer
from ui.chat_window import ChatWindow
from storage import Storage


class DiscoverApp(tk.Tk):
    """
    Main window:
    - Top bar: Display name + Go Online
    - Tabs: Online (LAN), Friends (local history)
    - Double-click or select + "Start Chat" to open a ChatWindow
    """
    def __init__(self):
        super().__init__()
        self.title("P2P Discover + Chat")
        self.geometry("860x580")
        self.minsize(680, 480)

        self.storage = Storage()

        # --- top: identity & go online ---
        top = ttk.Frame(self, padding=8)
        top.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(top, text="Display Name:").pack(side=tk.LEFT)
        self.name_var = tk.StringVar(value=f"User-{random.randint(100,999)}")
        ttk.Entry(top, textvariable=self.name_var, width=22).pack(side=tk.LEFT, padx=(4, 12))

        self.go_btn = ttk.Button(top, text="Go Online", command=self.on_start)
        self.go_btn.pack(side=tk.LEFT)

        self.status_var = tk.StringVar(value="Status: offline")
        ttk.Label(top, textvariable=self.status_var).pack(side=tk.RIGHT)

        # --- tabs ---
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self._build_online_tab()
        self._build_friends_tab()

        # --- actions bar ---
        actions = ttk.Frame(self, padding=8)
        actions.pack(side=tk.BOTTOM, fill=tk.X)
        self.chat_btn = ttk.Button(actions, text="Start Chat", command=self.open_selected)
        self.chat_btn.pack(side=tk.LEFT)
        ttk.Button(actions, text="Refresh", command=self.refresh_current_tab).pack(side=tk.LEFT, padx=6)
        ttk.Label(actions, text="Double-click a row to open chat.").pack(side=tk.RIGHT)

        # --- networking state ---
        self.inbox: Optional[InboxServer] = None
        self.presence: Optional[Presence] = None
        self._tcp_port: Optional[int] = None
        self._incoming_queue: "queue.Queue[tuple]" = queue.Queue()
        self._refresh_job = None

    # ----------------------------- tabs -----------------------------
    def _build_online_tab(self):
        frame = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(frame, text="Online")

        self.tree_online = ttk.Treeview(
            frame, columns=("name", "ip", "port", "seen"),
            show="headings", height=14
        )
        for col, w, anchor in (
            ("name", 260, "w"),
            ("ip", 180, "center"),
            ("port", 80, "center"),
            ("seen", 120, "center"),
        ):
            self.tree_online.heading(col, text=col.capitalize())
            self.tree_online.column(col, width=w, anchor=anchor)
        self.tree_online.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree_online.yview)
        self.tree_online.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_online.bind("<Double-1>", lambda e: self.open_selected())

    def _build_friends_tab(self):
        frame = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(frame, text="Friends")

        self.tree_fr = ttk.Treeview(
            frame, columns=("name", "ip", "port", "since"),
            show="headings", height=14
        )
        for col, w, anchor in (
            ("name", 260, "w"),
            ("ip", 180, "center"),
            ("port", 80, "center"),
            ("since", 160, "center"),
        ):
            self.tree_fr.heading(col, text=col.capitalize())
            self.tree_fr.column(col, width=w, anchor=anchor)
        self.tree_fr.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree_fr.yview)
        self.tree_fr.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        # Context menu: remove friend
        self._friend_menu = tk.Menu(self, tearoff=0)
        self._friend_menu.add_command(label="Remove", command=self._remove_selected_friend)
        self.tree_fr.bind("<Button-3>", self._popup_friend_menu)
        self.tree_fr.bind("<Double-1>", lambda e: self.open_selected())

    # --------------------------- lifecycle ---------------------------
    def on_start(self):
        if self.presence is not None:
            # already online
            return

        # Start TCP server (port 0 = OS chooses a free port)
        self.inbox = InboxServer(on_incoming=self._on_incoming_socket)
        self._tcp_port = self.inbox.start("0.0.0.0", 0)

        # Start UDP presence
        name = (self.name_var.get() or "User").strip()
        self.presence = Presence(name=name, tcp_port=self._tcp_port)
        self.presence.start()

        # UI
        self.status_var.set(f"Status: online @ port {self._tcp_port}")
        self.go_btn.configure(text="Online", state="disabled")

        # First refresh + loops
        self.refresh_online()
        self.refresh_friends()
        self._schedule_refresh()
        self.after(100, self._poll_incoming)

    def _schedule_refresh(self):
        self._refresh_job = self.after(1200, self._refresh_loop)

    def _refresh_loop(self):
        self.refresh_online()
        self.refresh_friends()
        self._schedule_refresh()

    # --------------------------- refreshers --------------------------
    def refresh_current_tab(self):
        if self.notebook.index("current") == 0:
            self.refresh_online()
        else:
            self.refresh_friends()

    def refresh_online(self):
        if not self.presence:
            return
        peers = self.presence.get_active_peers()
        self.tree_online.delete(*self.tree_online.get_children())
        now = time.time()
        for p in peers:
            last = max(0, now - p["last_seen"])
            self.tree_online.insert(
                "", "end", values=(p["name"], p["ip"], p["port"], f"{last:0.1f}s")
            )

    def refresh_friends(self):
        # friends come from local storage (no network)
        self.tree_fr.delete(*self.tree_fr.get_children())
        for f in self.storage.get_friends():
            self.tree_fr.insert(
                "", "end",
                values=(f["name"], f["ip"], f["port"], f.get("last_seen") or "")
            )

    # ---------------------- incoming connections ---------------------
    def _on_incoming_socket(self, conn, addr):
        # called by server thread; push to queue for UI thread
        self._incoming_queue.put((conn, addr))

    def _poll_incoming(self):
        try:
            while True:
                conn, addr = self._incoming_queue.get_nowait()
                ip, port = addr[0], addr[1]
                # save/update friend
                self.storage.upsert_friend(ip, ip, port)
                # open a chat window that adopts this socket
                ChatWindow(
                    self, title=f"Chat ← {ip}:{port}", adopt=(conn, addr),
                    peer_name=ip, storage=self.storage
                )
        except queue.Empty:
            pass
        finally:
            self.after(150, self._poll_incoming)

    # ------------------------------ actions ------------------------------
    def _current_tree(self):
        """Return the active Treeview and a tag telling which tab it is (0 online, 1 friends)."""
        tab_idx = self.notebook.index("current")
        return (self.tree_online if tab_idx == 0 else self.tree_fr), tab_idx

    def open_selected(self):
        tree, tab_idx = self._current_tree()
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("Select a user", "Please select a row first.")
            return
        name, ip, port, *_rest = tree.item(sel[0])["values"]
        try:
            port = int(port)
        except Exception:
            messagebox.showerror("Invalid port", "Peer port is not an integer.")
            return

        # Save/update friend on connect
        self.storage.upsert_friend(name or ip, ip, port)

        # Open chat window (outgoing connection)
        ChatWindow(
            self, title=f"Chat → {name or ip} ({ip}:{port})",
            connect_to=(ip, port), peer_name=name or ip, storage=self.storage
        )

    def _popup_friend_menu(self, event):
        iid = self.tree_fr.identify_row(event.y)
        if not iid:
            return
        self.tree_fr.selection_set(iid)
        self._friend_menu.tk_popup(event.x_root, event.y_root)

    def _remove_selected_friend(self):
        tree, tab_idx = self._current_tree()
        if tab_idx != 1:
            return
        sel = tree.selection()
        if not sel:
            return
        name, ip, port, *_ = tree.item(sel[0])["values"]
        try:
            port = int(port)
        except Exception:
            return
        key = Storage.make_key(name, ip, port)
        self.storage.remove_friend(key)
        self.refresh_friends()

    # ------------------------------ teardown ------------------------------
    def destroy(self):
        try:
            if self.presence:
                self.presence.stop()
            if self.inbox:
                self.inbox.stop()
            if self._refresh_job:
                self.after_cancel(self._refresh_job)
        finally:
            super().destroy()
