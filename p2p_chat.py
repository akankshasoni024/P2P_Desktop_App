#!/usr/bin/env python3
import socket
import threading
import queue
import tkinter as tk
from tkinter import ttk, messagebox

# ---------------- small helpers ----------------
def make_line_protocol():
    buf = bytearray()
    lock = threading.Lock()

    def feed(data):
        """Feed raw bytes, return list of complete lines (str)."""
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


# ---------------- networking worker ----------------
class Peer:
    def __init__(self, ui_callback):
        self.sock = None          # active connection (client or accepted server conn)
        self.server = None        # listening socket (when hosting)
        self.stop_evt = threading.Event()
        self.recv_queue = queue.Queue()
        self.ui_callback = ui_callback
        self.feed, self.encode = make_line_protocol()
        self.mode = "idle"        # "idle" | "server" | "client"

    def _reader(self, conn: socket.socket):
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

    def _set_mode(self, mode: str):
        self.mode = mode

    def host(self, host_ip="0.0.0.0", port=5000):
        # If already hosting, ignore subsequent clicks
        if self.mode == "server" and isinstance(self.server, socket.socket):
            self.ui_callback(f"[system] Already hosting on {host_ip}:{port} … waiting for peer.")
            return

        # Clean up any previous state
        self.close()

        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind((host_ip, port))
            srv.listen(1)
        except Exception as e:
            self.ui_callback(f"[error] Could not host: {e}")
            try:
                srv.close()
            finally:
                return

        self.server = srv
        self._set_mode("server")
        self.ui_callback(f"[system] Hosting on {host_ip}:{port} … waiting for peer.")

        def acceptor():
            try:
                conn, addr = srv.accept()
            except OSError as e:
                # happens if server socket is closed while waiting
                self.ui_callback(f"[error] Hosting stopped: {e}")
                return

            # If we stopped in the meantime, close and bail
            if self.mode != "server":
                try:
                    conn.close()
                finally:
                    return

            self.ui_callback(f"[system] Peer connected: {addr[0]}:{addr[1]}")
            # promote to active connection
            self.sock = conn
            threading.Thread(target=self._reader, args=(conn,), daemon=True).start()

        threading.Thread(target=acceptor, daemon=True).start()

    def connect(self, host, port=5000):
        # If not a client yet, reset previous state
        if self.mode != "client":
            self.close()

        conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.ui_callback(f"[system] Connecting to {host}:{port} …")
        try:
            conn.connect((host, port))
        except Exception as e:
            self.ui_callback(f"[error] Could not connect: {e}")
            conn.close()
            return

        self.sock = conn
        self._set_mode("client")
        self.ui_callback("[system] Connected.")
        threading.Thread(target=self._reader, args=(conn,), daemon=True).start()

    def send(self, msg: str):
        if not self.is_connected():
            self.ui_callback("[error] Not connected.")
            return
        try:
            self.sock.sendall(self.encode(msg))
        except Exception as e:
            self.ui_callback(f"[error] send failed: {e}")
            self.close()

    def is_connected(self):
        return isinstance(self.sock, socket.socket)

    def poll_recv(self):
        try:
            while True:
                line = self.recv_queue.get_nowait()
                self.ui_callback(line)
        except queue.Empty:
            pass

    def close(self):
        # Close active conn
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

        # Close server if any
        if isinstance(self.server, socket.socket):
            try:
                self.server.close()
            except Exception:
                pass
        self.server = None

        self.stop_evt.set()
        self.stop_evt.clear()
        self._set_mode("idle")


# ---------------- UI ----------------
class ChatApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("P2P Chat (Python + Tkinter)")
        self.geometry("680x560")
        self.minsize(500, 420)

        # top controls
        control = ttk.Frame(self, padding=8)
        control.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(control, text="Peer IP:").pack(side=tk.LEFT)
        self.ip_var = tk.StringVar(value="127.0.0.1")
        ip_entry = ttk.Entry(control, textvariable=self.ip_var, width=18)
        ip_entry.pack(side=tk.LEFT, padx=(4, 10))

        ttk.Label(control, text="Port:").pack(side=tk.LEFT)
        self.port_var = tk.StringVar(value="5000")
        port_entry = ttk.Entry(control, textvariable=self.port_var, width=6)
        port_entry.pack(side=tk.LEFT, padx=(4, 10))

        self.host_btn = ttk.Button(control, text="Host", command=self.on_host)
        self.host_btn.pack(side=tk.LEFT, padx=4)
        self.conn_btn = ttk.Button(control, text="Connect", command=self.on_connect)
        self.conn_btn.pack(side=tk.LEFT, padx=4)
        self.disc_btn = ttk.Button(control, text="Disconnect", command=self.on_disconnect)
        self.disc_btn.pack(side=tk.LEFT, padx=4)
        self.loop_btn = ttk.Button(control, text="Loopback Test", command=self.on_loopback)
        self.loop_btn.pack(side=tk.LEFT, padx=4)

        # chat display
        body = ttk.Frame(self, padding=(8, 0, 8, 8))
        body.pack(fill=tk.BOTH, expand=True)

        self.text = tk.Text(
            body, wrap="word", state="disabled", bg="#0f172a", fg="#e5e7eb",
            insertbackground="#e5e7eb"
        )
        self.text.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.text.tag_configure("system", foreground="#60a5fa")
        self.text.tag_configure("me", foreground="#34d399")
        self.text.tag_configure("peer", foreground="#fca5a5")
        self.text.tag_configure("error", foreground="#f87171", underline=True)

        # input row
        input_row = ttk.Frame(self, padding=4)
        input_row.pack(side=tk.BOTTOM, fill=tk.X)
        self.msg_var = tk.StringVar()
        self.entry = ttk.Entry(input_row, textvariable=self.msg_var)
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.entry.bind("<Return>", self.on_send)
        send_btn = ttk.Button(input_row, text="Send", command=self.on_send)
        send_btn.pack(side=tk.RIGHT)

        # networking
        self.peer = Peer(self.append_line)
        self.after(80, self._poll_recv)

    # ---- UI helpers ----
    def append_line(self, line: str):
        tag = None
        if line.startswith("[system]"):
            tag = "system"
        elif line.startswith("[error]"):
            tag = "error"
        self.text.configure(state="normal")
        if tag:
            self.text.insert("end", line + "\n", (tag,))
        else:
            self.text.insert("end", line + "\n")
        self.text.see("end")
        self.text.configure(state="disabled")

    def _poll_recv(self):
        self.peer.poll_recv
        self.peer.poll_recv()
        self.after(80, self._poll_recv)

    # ---- events ----
    def on_host(self):
        try:
            port = int(self.port_var.get())
        except ValueError:
            messagebox.showerror("Port error", "Port must be an integer.")
            return
        self.peer.host("0.0.0.0", port)

    def on_connect(self):
        host = self.ip_var.get().strip() or "127.0.0.1"
        try:
            port = int(self.port_var.get())
        except ValueError:
            messagebox.showerror("Port error", "Port must be an integer.")
            return
        self.peer.connect(host, port)

    def on_disconnect(self):
        self.peer.close()
        self.append_line("[system] Disconnected (manual).")

    def on_loopback(self):
        try:
            port = int(self.port_var.get() or "5000")
        except ValueError:
            messagebox.showerror("Port error", "Port must be an integer.")
            return
        # Host on localhost, then connect to self after a short delay
        self.peer.host("127.0.0.1", port)
        self.after(300, lambda: self.peer.connect("127.0.0.1", port))

    def on_send(self, event=None):
        msg = self.msg_var.get().strip()
        if not msg:
            return
        self.peer.send(msg)
        self.append_line(f"me: {msg}")
        self.msg_var.set("")

    def destroy(self):
        try:
            self.peer.close()
        finally:
            super().destroy()


if __name__ == "__main__":
    ChatApp().mainloop()
