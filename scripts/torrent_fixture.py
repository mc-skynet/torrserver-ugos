"""Serve a generated test video over a private BitTorrent tracker and TCP peer."""

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import socketserver
import struct
import threading

PIECE_SIZE = 16 * 1024
TRACKER_PORT = 8000
PEER_PORT = 6881
PROTOCOL = b"\x13BitTorrent protocol"


def bencode(value):
    if isinstance(value, bytes):
        return str(len(value)).encode() + b":" + value
    if isinstance(value, int):
        return f"i{value}e".encode()
    return b"d" + b"".join(bencode(key) + bencode(value[key]) for key in sorted(value)) + b"e"


def receive(sock, length):
    data = bytearray()
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


def serve(path):
    video = path.read_bytes()
    pieces = [video[start:start + PIECE_SIZE] for start in range(0, len(video), PIECE_SIZE)]
    info = {
        b"name": path.name.encode(),
        b"length": len(video),
        b"piece length": PIECE_SIZE,
        b"pieces": b"".join(hashlib.sha1(piece).digest() for piece in pieces),
    }
    info_hash = hashlib.sha1(bencode(info)).digest()
    torrent = bencode({b"announce": b"http://seed:8000/announce", b"info": info})
    path.with_suffix(".torrent").write_bytes(torrent)
    path.with_suffix(".hash").write_text(info_hash.hex())

    class Tracker(BaseHTTPRequestHandler):
        def do_GET(self):
            if not self.path.startswith("/announce?"):
                self.send_error(404)
                return
            address = socket.inet_aton(socket.gethostbyname("seed"))
            data = bencode({b"interval": 15, b"peers": address + struct.pack("!H", PEER_PORT)})
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    class Peer(socketserver.BaseRequestHandler):
        def handle(self):
            peer = self.request
            peer.settimeout(30)

            def send(message_type, payload=b""):
                peer.sendall(struct.pack("!IB", 1 + len(payload), message_type) + payload)

            try:
                handshake = receive(peer, 68)
                if not handshake.startswith(PROTOCOL) or handshake[28:48] != info_hash:
                    return
                peer.sendall(PROTOCOL + bytes(8) + info_hash + b"-TEST00-012345678901")
                bitmap = bytes(
                    (0xFF << max(0, 8 - (len(pieces) - index))) & 0xFF
                    for index in range(0, len(pieces), 8)
                )
                send(5, bitmap)
                send(1)
                while True:
                    length, = struct.unpack("!I", receive(peer, 4))
                    if not length:
                        continue
                    if length > 64 * 1024:
                        return
                    message = receive(peer, length)
                    if message[0] == 6 and len(message) == 13:
                        index, begin, size = struct.unpack("!III", message[1:])
                        if index >= len(pieces) or begin + size > len(pieces[index]):
                            return
                        send(7, struct.pack("!II", index, begin) + pieces[index][begin:begin + size])
            except (EOFError, OSError):
                return

    with ThreadingHTTPServer(("", TRACKER_PORT), Tracker) as tracker:
        with socketserver.ThreadingTCPServer(("", PEER_PORT), Peer) as peers:
            threading.Thread(target=peers.serve_forever, daemon=True).start()
            tracker.serve_forever()


if __name__ == "__main__":
    serve(Path("/fixture/sample.mp4"))
