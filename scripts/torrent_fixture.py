"""Serve a generated test video with libtorrent and a private HTTP tracker."""

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import struct

import libtorrent as lt

PIECE_SIZE = 16 * 1024
TRACKER_PORT = 8000
PEER_PORT = 6881


def serve(path):
    video = path.read_bytes()
    info = {
        b"name": path.name.encode(),
        b"length": len(video),
        b"piece length": PIECE_SIZE,
        b"pieces": b"".join(
            hashlib.sha1(video[start:start + PIECE_SIZE]).digest()
            for start in range(0, len(video), PIECE_SIZE)
        ),
    }
    torrent = lt.bencode({b"announce": b"http://seed:8000/announce", b"info": info})
    info_hash = hashlib.sha1(lt.bencode(info)).digest()
    path.with_suffix(".torrent").write_bytes(torrent)
    path.with_suffix(".hash").write_text(info_hash.hex())

    # Keep seeding from the real video through a standard BitTorrent implementation.
    session = lt.session({
        "listen_interfaces": f"0.0.0.0:{PEER_PORT}",
        "enable_dht": False,
        "enable_lsd": False,
        "enable_upnp": False,
        "enable_natpmp": False,
    })
    params = lt.add_torrent_params()
    params.ti = lt.torrent_info(torrent)
    params.save_path = str(path.parent)
    params.flags |= lt.torrent_flags.seed_mode
    session.add_torrent(params)

    class Tracker(BaseHTTPRequestHandler):
        def do_GET(self):
            if not self.path.startswith("/announce?"):
                self.send_error(404)
                return
            address = socket.inet_aton(socket.gethostbyname("seed"))
            data = lt.bencode({b"interval": 15, b"peers": address + struct.pack("!H", PEER_PORT)})
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(("", TRACKER_PORT), Tracker) as tracker:
        tracker.serve_forever()


if __name__ == "__main__":
    serve(Path("/fixture/sample.mp4"))
