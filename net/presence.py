# net/presence.py
import json
import socket
import threading
import time
from utils.tags import normalize_tags

# Broadcast settings
BROADCAST_PORT = 50505          # Port for UDP peer discovery
BROADCAST_INTERVAL = 2.5        # How often to broadcast presence (seconds)
TIMEOUT = 10.0                  # Peer timeout threshold (seconds)

class Presence:
    """
    Handles peer discovery using UDP broadcast.
    Each client periodically announces itself and listens for others.
    """
    def __init__(self, name, tcp_port, tags=None):
        self.name = name
        self.tcp_port = tcp_port
        self.tags = normalize_tags(tags)
        self.running = False
        self.peers = {}
        self.lock = threading.Lock()

    def start(self):
        """Start broadcast + listening threads."""
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        # Allow address reuse so multiple apps can coexist
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

        try:
            # Try binding to broadcast port
            self.sock.bind(("", BROADCAST_PORT))
        except OSError:
            # If already bound by another instance, warn but continue
            print(f"[Warning] Port {BROADCAST_PORT} already in use. Running in send-only mode.")

        # Start threads
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._broadcast, daemon=True).start()

    def stop(self):
        """Stop broadcasting/listening."""
        self.running = False
        try:
            self.sock.close()
        except Exception:
            pass

    def _broadcast(self):
        """Periodically announce presence to local network."""
        while self.running:
            payload = {
                "name": self.name,
                "tcp_port": self.tcp_port,
                "tags": self.tags,
                "ts": time.time()
            }
            data = json.dumps(payload).encode("utf-8")
            try:
                # Send broadcast packet
                self.sock.sendto(data, ("255.255.255.255", BROADCAST_PORT))
            except Exception as e:
                print(f"[Broadcast Error] {e}")
            time.sleep(BROADCAST_INTERVAL)

    def _listen(self):
        """Continuously listen for broadcasts from peers."""
        while self.running:
            try:
                data, addr = self.sock.recvfrom(1024)
                src_ip = addr[0]
                if not data:
                    continue

                info = json.loads(data.decode("utf-8"))
                # Ignore self-broadcasts
                if info.get("tcp_port") == self.tcp_port and info.get("name") == self.name:
                    continue

                peer_key = (src_ip, info.get("tcp_port"))
                with self.lock:
                    self.peers[peer_key] = {
                        "ip": src_ip,
                        "port": info.get("tcp_port"),
                        "name": info.get("name"),
                        "last_seen": time.time(),
                        "tags": ",".join(info.get("tags", []))
                    }
            except Exception:
                pass

    def get_active_peers(self):
        """Return peers seen recently."""
        now = time.time()
        with self.lock:
            self.peers = {
                k: v for k, v in self.peers.items()
                if now - v["last_seen"] <= TIMEOUT
            }
            return list(self.peers.values())