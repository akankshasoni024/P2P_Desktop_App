#!/usr/bin/env python3
import queue
import random
import time
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional

from net.presence import Presence
from net.inbox import InboxServer
from ui.chat_window import ChatWindow
from db.storage import Storage
from utils.tags import normalize_tags, tags_match
from db.user_discovery import UserDiscovery


class DiscoverApp(tk.Tk):
    # --- KEY CHANGE ---
    # The __init__ method now accepts the logged-in user's data.
    def __init__(self, current_user: dict):
        super().__init__()
        self.title("P2P Discover + Chat (Tag Discovery)")
        self.geometry("900x600")

        self.current_user = current_user
        self.storage = Storage()

        # --- top: name + tags + online ---
        top = ttk.Frame(self, padding=8)
        top.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(top, text="Display Name:").pack(side=tk.LEFT)
        self.name_var = tk.StringVar()
        # --- KEY CHANGE ---
        # Set the display name from the logged-in user's data.
        display_name = self.current_user.get("display_name") or self.current_user.get("username")
        self.name_var.set(display_name)
        
        ttk.Entry(top, textvariable=self.name_var, width=18).pack(side=tk.LEFT, padx=(4, 12))

        ttk.Label(top, text="Tags:").pack(side=tk.LEFT)
        self.tags_var = tk.StringVar(value="")
        ttk.Entry(top, textvariable=self.tags_var, width=28).pack(side=tk.LEFT, padx=(4, 12))


        self.go_btn = ttk.Button(top, text="Go Online", command=self.on_start)
        self.go_btn.pack(side=tk.LEFT)

        self.status_var = tk.StringVar(value="Status: offline")
        ttk.Label(top, textvariable=self.status_var).pack(side=tk.RIGHT)

        # --- search bar ---
        search_frame = ttk.Frame(self, padding=6)
        search_frame.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(search_frame, text="Search tags:").pack(side=tk.LEFT)
        self.search_tags_var = tk.StringVar()
        ttk.Entry(search_frame, textvariable=self.search_tags_var, width=30).pack(side=tk.LEFT, padx=4)
        self.match_all_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(search_frame, text="Match All", variable=self.match_all_var).pack(side=tk.LEFT, padx=6)
        ttk.Button(search_frame, text="Search", command=self.do_tag_search).pack(side=tk.LEFT)
        ttk.Button(search_frame, text="Clear", command=self.refresh_online).pack(side=tk.LEFT, padx=4)

        # --- notebook tabs ---
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self._build_online_tab()
        self._build_friends_tab()

        # --- actions ---
        actions = ttk.Frame(self, padding=8)
        actions.pack(side=tk.BOTTOM, fill=tk.X)
        self.chat_btn = ttk.Button(actions, text="Start Chat", command=self.open_selected)
        self.chat_btn.pack(side=tk.LEFT)
        ttk.Button(actions, text="Refresh", command=self.refresh_current_tab).pack(side=tk.LEFT, padx=6)
        ttk.Label(actions, text="Double-click a row to open chat.").pack(side=tk.RIGHT)

        # --- networking ---
        self.inbox: Optional[InboxServer] = None
        self.presence: Optional[Presence] = None
        self._tcp_port: Optional[int] = None
        self._incoming_queue: "queue.Queue[tuple]" = queue.Queue()
        self._refresh_job = None

        self.discovery = UserDiscovery()
        self._build_discover_tab()


    # ----------------------------------------------------------------
    def _build_online_tab(self):
        frame = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(frame, text="Online")

        self.tree_online = ttk.Treeview(
            frame, columns=("name", "ip", "port", "seen", "tags"),
            show="headings", height=14
        )
        for col, w, anchor in (
            ("name", 200, "w"),
            ("ip", 150, "center"),
            ("port", 70, "center"),
            ("seen", 100, "center"),
            ("tags", 220, "w"),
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
            frame, columns=("name", "ip", "port", "since", "tags"),
            show="headings", height=14
        )
        for col, w, anchor in (
            ("name", 200, "w"),
            ("ip", 150, "center"),
            ("port", 70, "center"),
            ("since", 140, "center"),
            ("tags", 220, "w"),
        ):
            self.tree_fr.heading(col, text=col.capitalize())
            self.tree_fr.column(col, width=w, anchor=anchor)
        self.tree_fr.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree_fr.yview)
        self.tree_fr.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self._friend_menu = tk.Menu(self, tearoff=0)
        self._friend_menu.add_command(label="Remove", command=self._remove_selected_friend)
        self.tree_fr.bind("<Button-3>", self._popup_friend_menu)
        self.tree_fr.bind("<Double-1>", lambda e: self.open_selected())

    # ----------------------------------------------------------------
    def on_start(self):
        if self.presence is not None:
            return

        self.inbox = InboxServer(on_incoming=self._on_incoming_socket)
        self._tcp_port = self.inbox.start("0.0.0.0", 0)

        name = (self.name_var.get() or "User").strip()
        my_tags = normalize_tags(self.tags_var.get())
        self.presence = Presence(name=name, tcp_port=self._tcp_port, tags=my_tags)
        self.presence.start()

        self.status_var.set(f"Status: online @ port {self._tcp_port}")
        self.go_btn.configure(text="Online", state="disabled")

        self.refresh_online()
        self.refresh_friends()
        self._schedule_refresh()
        self.after(100, self._poll_incoming)

    # ----------------------------------------------------------------
    def _schedule_refresh(self):
        self._refresh_job = self.after(1200, self._refresh_loop)

    def _refresh_loop(self):
        self.refresh_online()
        self.refresh_friends()
        self._schedule_refresh()

    def refresh_current_tab(self):
        if self.notebook.index("current") == 0:
            self.refresh_online()
        else:
            self.refresh_friends()

    def refresh_online(self, filtered_peers=None):
        if not self.presence:
            return
        peers = filtered_peers if filtered_peers is not None else self.presence.get_active_peers()
        self.tree_online.delete(*self.tree_online.get_children())
        now = time.time()
        for p in peers:
            tags_str = p.get("tags", "")
            last = max(0, now - p.get("last_seen", now))
            self.tree_online.insert(
                "", "end",
                values=(p.get("name"), p.get("ip"), p.get("port"), f"{last:0.1f}s", tags_str)
            )

    def refresh_friends(self):
        self.tree_fr.delete(*self.tree_fr.get_children())
        for f in self.storage.get_friends():
            self.tree_fr.insert(
                "", "end",
                values=(f["name"], f["ip"], f["port"], f.get("last_seen") or "", f.get("tags", ""))
            )

    def do_tag_search(self):
        if not self.presence:
            messagebox.showinfo("Not online", "Go online first to discover peers.")
            return
        raw = self.search_var.get()
        q = normalize_tags(raw)
        require_all = self.match_all_var.get()
        peers = [p for p in self.presence.get_active_peers() if tags_match(p.get("tags",""), q, require_all)]
        self.refresh_online(filtered_peers=peers)

    # ----------------------------------------------------------------
    def _on_incoming_socket(self, conn, addr):
        self._incoming_queue.put((conn, addr))

    def _poll_incoming(self):
        try:
            while True:
                conn, addr = self._incoming_queue.get_nowait()
                ip, port = addr
                self.storage.upsert_friend(ip, ip, port)
                ChatWindow(
                    self, title=f"Chat ← {ip}:{port}", adopt=(conn, addr),
                    peer_name=ip, storage=self.storage
                )
        except queue.Empty:
            pass
        finally:
            self.after(150, self._poll_incoming)

    def _current_tree(self):
        tab_idx = self.notebook.index("current")
        return (self.tree_online if tab_idx == 0 else self.tree_fr), tab_idx

    def open_selected(self):
        tree, tab_idx = self._current_tree()
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("Select a user", "Please select a row first.")
            return
        name, ip, port, *_ = tree.item(sel[0])["values"]
        try:
            port = int(port)
        except Exception:
            messagebox.showerror("Invalid port", "Peer port is not an integer.")
            return
        self.storage.upsert_friend(name or ip, ip, port)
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
    
    def _build_discover_tab(self):
        frame = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(frame, text="Discover")

        search_frame = ttk.Frame(frame)
        search_frame.pack(fill=tk.X, pady=4)

        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=(0,5))
        self.search_users_var = tk.StringVar()
        search_entry = ttk.Entry(search_frame, textvariable=self.search_users_var, width=30)
        search_entry.pack(side=tk.LEFT)
        ttk.Button(search_frame, text="Go", command=self._do_search).pack(side=tk.LEFT, padx=4)

        self.tree_discover = ttk.Treeview(
            frame, columns=("display_name", "bio", "interests", "location"),
            show="headings", height=14
        )
        for col, w in (("display_name", 140), ("bio", 220), ("interests", 180), ("location", 120)):
            self.tree_discover.heading(col, text=col.capitalize())
            self.tree_discover.column(col, width=w, anchor="w")

        self.tree_discover.pack(fill=tk.BOTH, expand=True)
        self.tree_discover.bind("<Double-1>", lambda e: self._start_chat_from_discover())

    def _do_search(self):
        query = self.search_var.get()
        users = self.discovery.search_users(query)
        self.tree_discover.delete(*self.tree_discover.get_children())
        for u in users:
            self.tree_discover.insert("", "end", values=(u["display_name"], u["bio"], u["interests"], u["location"]))

    def _start_chat_from_discover(self):
        sel = self.tree_discover.selection()
        if not sel:
            return
        vals = self.tree_discover.item(sel[0])["values"]
        name = vals[0]
        messagebox.showinfo("Chat", f"Start chat with {name} (feature coming soon!)")
