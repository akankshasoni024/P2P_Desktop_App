#!/usr/bin/env python3
import socket
import threading
import time
import queue
import json
import random
import tkinter as tk
from tkinter import ttk, messagebox

BCAST_PORT = 54545         # UDP presence broadcast port (shared by all instances)
BCAST_INTERVAL = 2.5       # seconds between presence beacons
PEER_TTL = 8.0             # seconds before a peer is considered offline
TCP_BACKLOG = 10

# --------------- small helpers ---------------
def make_line_protocol():
    buf = bytearray()
    lock = threading.Lock()
    def feed(data):
        out = []
        with lock:
            buf.extend(data)
            while True:
                i = buf.find(b"\n")
                if i == -1:
                    break
                line = buf[:i]
                del buf[:i+1]
                try:
                    out.append(line.decode("utf-8", errors="replace"))
                except Exception:
                    out.append("<decode error>")
        return out
    def encode(msg: str) -> bytes:
        return (msg + "\n").encode("utf-8")
    return feed, encode


# --------------- UDP presence (no server required) ---------------
class Presence:
    def __init__(self, name: str, tcp_port: int):
        self.name = name
        self.tcp_port = tcp_port
        self.running = threading.Event()
        self.running.set()
        self.lock = threading.Lock()
        self.peers = {}  # key: (ip, port) -> dict(name, ip, port, last_seen)
        self._bcast_thread = threading.Thread(target=self._broadcaster, daemon=True)
        self._recv_thread = threading.Thread(target=self._receiver, daemon=True)

    def start(self):
        self._bcast_thread.start()
        self._recv_thread.start()

    def stop(self):
        self.running.clear()

    def _broadcaster(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        payload = {"name": self.name, "port": self.tcp_port}
        while self.running.is_set():
            try:
                msg = json.dumps(payload).encode("utf-8")
                sock.sendto(msg, ("255.255.255.255", BCAST_PORT))
            except Exception:
                pass
            time.sleep(BCAST_INTERVAL)

    def _receiver(self):
        # Allow multiple processes to bind same UDP port on macOS/BSD
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except (AttributeError, OSError):
            pass
        sock.bind(("", BCAST_PORT))
        sock.settimeout(0.5)
        while self.running.is_set():
            try:
                data, (ip, _port) = sock.recvfrom(2048)
            except socket.timeout:
                continue
            except Exception:
                break
            try:
                info = json.loads(data.decode("utf-8", errors="replace"))
                peer_name = info.get("name") or "Unknown"
                peer_port = int(info.get("port") or 0)
                if peer_port <= 0:
                    continue
                if peer_name == self.name and peer_port == self.tcp_port:
                    continue
                key = (ip, peer_port)
                with self.lock:
                    self.peers[key] = {
                        "name": peer_name,
                        "ip": ip,
                        "port": peer_port,
                        "last_seen": time.time(),
                    }
            except Exception:
                continue

    def get_active_peers(self):
        now = time.time()
        with self.lock:
            expired = [k for k, v in self.peers.items() if now - v["last_seen"] > PEER_TTL]
            for k in expired:
                del self.peers[k]
            items = list(self.peers.values())
        items.sort(key=lambda x: (x["name"].lower(), x["ip"], x["port"]))
        return items


# --------------- TCP connection wrapper ---------------
class PeerConn:
    def __init__(self, ui_callback):
        self.sock = None
        self.stop_evt = threading.Event()
        self.recv_queue = queue.Queue()
        self.ui_callback = ui_callback
        self.feed, self.encode = make_line_protocol()

    def connect(self, host, port):
        self.close()
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.connect((host, port))
        except Exception as e:
            self.recv_queue.put(f"[error] Could not connect: {e}")
            return False
        self.sock = s
        threading.Thread(target=self._reader, args=(s,), daemon=True).start()
        self.recv_queue.put(f"[system] Connected to {host}:{port}")
        return True

    def adopt(self, sock, addr):
        self.close()
        self.sock = sock
        threading.Thread(target=self._reader, args=(sock,), daemon=True).start()
        self.recv_queue.put(f"[system] Incoming connection from {addr[0]}:{addr[1]}")

    def _reader(self, conn):
        try:
            conn.settimeout(0.5)
            while not self.stop_evt.is_set():
                try:
                    data = conn.recv(4096)
                    if not data:
                        break
                    for line in self.feed(data):
                        self.recv_queue.put(line)
                except socket.timeout:
                    continue
        except Exception as e:
            self.recv_queue.put(f"[error] {e}")
        finally:
            self.recv_queue.put("[system] Disconnected.")
            self.close()

    def send(self, msg: str):
        if not isinstance(self.sock, socket.socket):
            self.recv_queue.put("[error] Not connected.")
            return
        try:
            self.sock.sendall(self.encode(msg))
        except Exception as e:
            self.recv_queue.put(f"[error] send failed: {e}")
            self.close()

    def poll_recv(self):
        try:
            while True:
                line = self.recv_queue.get_nowait()
                self.ui_callback(line)
        except queue.Empty:
            pass

    def close(self):
        if isinstance(self.sock, socket.socket):
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None
        self.stop_evt.set()
        self.stop_evt.clear()


# --------------- TCP server to accept incoming chats ---------------
class InboxServer:
    def __init__(self, on_incoming):
        self.on_incoming = on_incoming
        self.server = None
        self.thread = None
        self.running = threading.Event()

    def start(self, host="0.0.0.0", port=0):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((host, port))        # port=0 -> auto free port per instance
        srv.listen(TCP_BACKLOG)
        self.server = srv
        self.running.set()
        self.thread = threading.Thread(target=self._acceptor, daemon=True)
        self.thread.start()
        return srv.getsockname()[1]

    def _acceptor(self):
        while self.running.is_set():
            try:
                conn, addr = self.server.accept()
            except OSError:
                break
            self.on_incoming(conn, addr)

    def stop(self):
        self.running.clear()
        if isinstance(self.server, socket.socket):
            try:
                self.server.close()
            except Exception:
                pass
        self.server = None


# --------------- Chat window (one per peer) ---------------
class ChatWindow(tk.Toplevel):
    def __init__(self, master, title="Chat", adopt=None, connect_to=None):
        super().__init__(master)
        self.title(title)
        self.geometry("520x420")
        self.minsize(420, 320)

        self.text = tk.Text(self, wrap="word", state="disabled",
                            bg="#0f172a", fg="#e5e7eb", insertbackground="#e5e7eb")
        self.text.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=(8, 0))
        self.text.tag_configure("system", foreground="#60a5fa")
        self.text.tag_configure("error", foreground="#f87171", underline=True)

        input_row = ttk.Frame(self, padding=8)
        input_row.pack(side=tk.BOTTOM, fill=tk.X)
        self.msg_var = tk.StringVar()
        entry = ttk.Entry(input_row, textvariable=self.msg_var)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        entry.bind("<Return>", self.on_send)
        ttk.Button(input_row, text="Send", command=self.on_send).pack(side=tk.RIGHT)

        self.conn = PeerConn(self._append_line)
        self.after(100, self._poll_recv)

        if adopt:
            sock, addr = adopt
            self.conn.adopt(sock, addr)
        elif connect_to:
            host, port = connect_to
            ok = self.conn.connect(host, port)
            if not ok:
                self._append_line("[error] Could not open connection.")
        else:
            self._append_line("[error] No connection info.")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _append_line(self, line):
        tag = "system" if line.startswith("[system]") else ("error" if line.startswith("[error]") else None)
        self.text.configure(state="normal")
        if tag:
            self.text.insert("end", line + "\n", (tag,))
        else:
            self.text.insert("end", line + "\n")
        self.text.see("end")
        self.text.configure(state="disabled")

    def _poll_recv(self):
        self.conn.poll_recv()
        self.after(80, self._poll_recv)

    def on_send(self, event=None):
        msg = self.msg_var.get().strip()
        if not msg:
            return
        self.conn.send(msg)
        self._append_line(f"me: {msg}")
        self.msg_var.set("")

    def _on_close(self):
        try:
            self.conn.close()
        finally:
            self.destroy()


# --------------- Discover screen (main window) ---------------
class DiscoverApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("P2P Discover + Chat")
        self.geometry("760x560")
        self.minsize(600, 460)

        # top: identity & go online
        top = ttk.Frame(self, padding=8)
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top, text="Display Name:").pack(side=tk.LEFT)
        self.name_var = tk.StringVar(value=f"User-{random.randint(100,999)}")
        ttk.Entry(top, textvariable=self.name_var, width=20).pack(side=tk.LEFT, padx=(4, 12))
        self.go_btn = ttk.Button(top, text="Go Online", command=self.on_start)
        self.go_btn.pack(side=tk.LEFT)
        self.status_var = tk.StringVar(value="Status: offline")
        ttk.Label(top, textvariable=self.status_var).pack(side=tk.RIGHT)

        # peers table
        body = ttk.Frame(self, padding=8)
        body.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(body, columns=("name", "ip", "port", "since"), show="headings", height=14)
        self.tree.heading("name", text="Name")
        self.tree.heading("ip", text="IP")
        self.tree.heading("port", text="Port")
        self.tree.heading("since", text="Last Seen (s)")
        self.tree.column("name", width=220)
        self.tree.column("ip", width=160)
        self.tree.column("port", width=80, anchor="center")
        self.tree.column("since", width=120, anchor="center")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        # actions
        actions = ttk.Frame(self, padding=8)
        actions.pack(side=tk.BOTTOM, fill=tk.X)
        self.chat_btn = ttk.Button(actions, text="Start Chat", command=self.open_selected)
        self.chat_btn.pack(side=tk.LEFT)
        ttk.Button(actions, text="Refresh", command=self.refresh_peers_once).pack(side=tk.LEFT, padx=6)
        ttk.Label(actions, text="Tip: Double-click a user to open chat.").pack(side=tk.RIGHT)

        self.tree.bind("<Double-1>", lambda e: self.open_selected())

        # networking state
        self.inbox = None
        self.presence = None
        self._tcp_port = None
        self._incoming_queue = queue.Queue()
        self._refresh_job = None

    # -------- lifecycle --------
    def on_start(self):
        if self.presence is not None:
            # Already online; do nothing (no pop-up that confuses).
            return

        # Start TCP server for inbound chats (auto-pick a free port)
        self.inbox = InboxServer(on_incoming=self._on_incoming_socket)
        self._tcp_port = self.inbox.start("0.0.0.0", 0)

        # Start presence
        name = (self.name_var.get() or "User").strip()
        self.presence = Presence(name=name, tcp_port=self._tcp_port)
        self.presence.start()

        # Update UI
        self.status_var.set(f"Status: online @ port {self._tcp_port}")
        self.go_btn.configure(text="Online", state="disabled")
        self.refresh_peers_once()
        self._schedule_refresh()
        self.after(100, self._poll_incoming)

    def _schedule_refresh(self):
        self._refresh_job = self.after(1000, self._refresh_loop)

    def _refresh_loop(self):
        self.refresh_peers_once()
        self._schedule_refresh()

    def refresh_peers_once(self):
        if not self.presence:
            return
        peers = self.presence.get_active_peers()
        self.tree.delete(*self.tree.get_children())
        now = time.time()
        for p in peers:
            last = max(0, now - p["last_seen"])
            self.tree.insert("", "end", values=(p["name"], p["ip"], p["port"], f"{last:0.1f}"))

    def _on_incoming_socket(self, conn, addr):
        self._incoming_queue.put((conn, addr))

    def _poll_incoming(self):
        try:
            while True:
                conn, addr = self._incoming_queue.get_nowait()
                ChatWindow(self, title=f"Chat ← {addr[0]}:{addr[1]}", adopt=(conn, addr))
        except queue.Empty:
            pass
        finally:
            self.after(120, self._poll_incoming)

    # -------- actions --------
    def open_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select a user", "Please select a user from the list, then click Start Chat.")
            return
        item = self.tree.item(sel[0])["values"]
        name, ip, port, _last = item
        try:
            port = int(port)
        except ValueError:
            messagebox.showerror("Invalid port", "Peer port is not an integer.")
            return
        ChatWindow(self, title=f"Chat → {name} ({ip}:{port})", connect_to=(ip, port))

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


if __name__ == "__main__":
    app = DiscoverApp()
    app.mainloop()
