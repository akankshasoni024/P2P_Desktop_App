#!/usr/bin/env python3
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from typing import Optional, Tuple

from net.peer_conn import PeerConn
from db.storage import Storage


class ChatWindow(tk.Toplevel):
    """
    WhatsApp-like bubble UI:
    - Peer messages → left (light bubble)
    - My messages  → right (green bubble)
    - Persists to Storage (friends + messages)
    """
    def __init__(
        self,
        master,
        title: str = "Chat",
        adopt: Optional[Tuple[object, tuple]] = None,
        connect_to: Optional[Tuple[str, int]] = None,
        peer_name: Optional[str] = None,
        storage: Optional[Storage] = None,
    ):
        super().__init__(master)
        self.title(title)
        self.geometry("640x620")
        self.minsize(520, 460)

        self.storage = storage or Storage()
        self.peer_name = peer_name or "Peer"
        self.peer_ip: Optional[str] = None
        self.peer_port: Optional[int] = None
        self.friend_key: Optional[str] = None

        # Theme
        self.bg_chat = "#E6F0FA"       # light bluish background for chat area
        self.bg_me = "#CDE7FF"         # soft blue for my messages
        self.bg_peer = "#FFFFFF"
        self.header_bg = "#1E3A8A"     # dark royal blue header
        self.header_fg = "white"  
        self.wrap_px = 460

        # ---- Header ----
        header = tk.Frame(self, bg=self.header_bg) 
        header.pack(side=tk.TOP, fill=tk.X)
        tk.Label(header, text=self.peer_name, bg=self.header_bg, fg=self.header_fg,
                 font=("Helvetica", 12, "bold")).pack(side=tk.LEFT, padx=12, pady=8)
        self.status_var = tk.StringVar(value="connecting…")
        tk.Label(header, textvariable=self.status_var, bg=self.header_bg, fg="#C7E0FF",
                 font=("Helvetica", 9)).pack(side=tk.LEFT)

        # ---- Scrollable message area ----
        outer = tk.Frame(self, bg=self.bg_chat)
        outer.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(outer, bg=self.bg_chat, highlightthickness=0)
        vs = ttk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vs.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vs.pack(side=tk.RIGHT, fill=tk.Y)

        self.msg_frame = tk.Frame(self.canvas, bg=self.bg_chat)
        self.canvas_win = self.canvas.create_window((0, 0), window=self.msg_frame, anchor="nw")
        self.msg_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # ---- Input bar ----
        # --- Input bar ---
        input_bar = tk.Frame(self, bg="#f7f7f7")
        input_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.msg_var = tk.StringVar()
        self.entry = tk.Entry(   # keep a reference
            input_bar, textvariable=self.msg_var, relief="flat",
            bg="white", fg="#111827", insertbackground="#111827",
            font=("Helvetica", 11)
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6, pady=8, ipady=8)

        # bind Return; make sure we return 'break' so nothing else fires
        self.entry.bind("<Return>", self.on_send)

        send_btn = tk.Button(
            input_bar, text="➤", font=("Helvetica", 13, "bold"),
            bg="#2563EB", fg="white", activebackground="#1D4ED8",
            activeforeground="white", bd=0, padx=16, pady=8,
            command=self.on_send
        )
        send_btn.pack(side=tk.RIGHT, padx=8, pady=8)


        # ---- Networking ----
        self.conn = PeerConn(self._ingest_line)
        self.after(80, self._poll_recv)

        if adopt:
            sock, addr = adopt
            # record peer ip/port from incoming
            self.peer_ip, self.peer_port = addr[0], addr[1]
            self.peer_name = self.peer_name or f"{self.peer_ip}"
            self.friend_key = self.storage.upsert_friend(self.peer_name, self.peer_ip, self.peer_port)
            self.conn.adopt(sock, addr)
            self.status_var.set("online")
        elif connect_to:
            self.peer_ip, self.peer_port = connect_to
            self.friend_key = self.storage.upsert_friend(self.peer_name or self.peer_ip, self.peer_ip, self.peer_port)
            ok = self.conn.connect(self.peer_ip, self.peer_port)
            self.status_var.set("online" if ok else "offline")
            if not ok:
                self._system_banner("[error] Could not open connection.", error=True)
        else:
            self.status_var.set("offline")
            self._system_banner("[error] No connection info.", error=True)

        # Load recent history
        if self.friend_key:
             for rec in self.storage.get_messages(self.friend_key, limit=100):
                side = "right" if rec["dir"] == "out" else "left"
                self._bubble(rec["msg"], side)
                self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- layout helpers ----------
    def _on_frame_configure(self, _e=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self._scroll_to_end()

    def _on_canvas_configure(self, e):
        self.canvas.itemconfig(self.canvas_win, width=e.width)

    def _scroll_to_end(self):
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)

    # ---------- UI builders ----------
    def _bubble(self, text: str, side: str):
        row = tk.Frame(self.msg_frame, bg=self.bg_chat)
        row.pack(fill=tk.X, expand=True, padx=8, pady=2)

        col = tk.Frame(row, bg=self.bg_chat)
        if side == "left":
            col.pack(side=tk.LEFT, anchor="w")
            bg, fg = "#E0EBFF", "#1E40AF"
            anchor = "w"
        else:
            col.pack(side=tk.RIGHT, anchor="e")
            bg, fg = self.bg_me, "#0F172A" 
            anchor = "e"

        bubble = tk.Frame(col, bg=bg)
        bubble.pack(anchor=anchor)

        lbl = tk.Label(bubble, text=text, bg=bg, fg=fg, justify="left",
                       wraplength=self.wrap_px, padx=12, pady=8, font=("Helvetica", 11))
        lbl.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    def _system_banner(self, text: str, error: bool = False):
        row = tk.Frame(self.msg_frame, bg=self.bg_chat)
        row.pack(fill=tk.X, padx=8, pady=(8, 2))
        pill = tk.Label(row, text=text,
                        bg="#fde68a" if not error else "#fecaca",
                        fg="#1f2937", font=("Helvetica", 9, "bold"),
                        padx=10, pady=4)
        pill.pack()

    # ---------- network → UI ----------
    def _ingest_line(self, line: str):
        if line.startswith("[system]"):
            self._system_banner(line)
        elif line.startswith("[error]"):
            self._system_banner(line, error=True)
        else:
            self._bubble(line, side="left")
            # persist incoming
            if self.friend_key:
                self.storage.add_message(self.friend_key, "in", line)


    def _poll_recv(self):
        self.conn.poll_recv()
        self.after(80, self._poll_recv)

    # ---------- send ----------
    def on_send(self, event=None):
        msg = self.msg_var.get().strip()
        if not msg:
            return "break" if event else None

        self.conn.send(msg)
        self._bubble(msg, side="right")
        if self.friend_key:
            self.storage.add_message(self.friend_key, "out", msg)

        self.msg_var.set("")
        try:
            self.entry.delete(0, tk.END)
        except Exception:
            pass
        self._scroll_to_end()
        return "break" if event else None


    # ---------- close ----------
    def _on_close(self):
        try:
            self.conn.close()
        finally:
            self.destroy()
