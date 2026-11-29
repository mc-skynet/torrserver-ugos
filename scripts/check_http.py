"""Run functional checks from the isolated acceptance-test network."""

import argparse
import base64
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

BASE = "http://torrserver:8090"
FIXTURE = Path("/fixture/sample.mp4")
CREDENTIALS = {"fixture-user": "fixture-password"}
AUTH = "Basic " + base64.b64encode(b"fixture-user:fixture-password").decode()


def request(path, *, data=None, headers=None, status=200, auth=False, timeout=40):
    headers = dict(headers or {})
    if isinstance(data, dict):
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    if auth:
        headers["Authorization"] = AUTH
    try:
        response = urllib.request.urlopen(
            urllib.request.Request(BASE + path, data=data, headers=headers), timeout=timeout
        )
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read()
        if response.status != status:
            raise AssertionError(f"{path} returned {response.status}, expected {status}: {body[:200]!r}")
        return body, response.headers


def wait(tag, auth):
    last_error = None
    for _ in range(60):
        try:
            body, _ = request("/echo", auth=auth, timeout=2)
            assert body.decode().strip() == tag, body
            return
        except (OSError, AssertionError) as error:
            last_error = error
            time.sleep(1)
    raise RuntimeError("TorrServer failed its readiness check") from last_error


def stream(info_hash, auth):
    first, last = 100, 648
    expected = FIXTURE.read_bytes()
    data, headers = request(
        f"/stream?link={info_hash}&index=1&play", headers={"Range": f"bytes={first}-{last}"},
        status=206, auth=auth,
    )
    assert headers["Content-Range"] == f"bytes {first}-{last}/{len(expected)}", headers
    assert data == expected[first:last + 1], "Ranged response differs from the original video"


def check(tag, stage):
    auth = stage == "auth"
    wait(tag, auth)
    html, headers = request("/", auth=auth)
    assert "text/html" in headers.get("Content-Type", "") and b"html" in html.lower()
    info_hash = FIXTURE.with_suffix(".hash").read_text()
    if stage == "initial":
        settings, _ = request("/settings", data={"action": "get"})
        settings = json.loads(settings)
        settings.update({"RetrackersMode": 0, "ConnectionsLimit": 17})
        request("/settings", data={"action": "set", "sets": settings})
        boundary = "torrserver-test"
        payload = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"save\"\r\n\r\ntrue\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            'filename="sample.torrent"\r\nContent-Type: application/x-bittorrent\r\n\r\n'
        ).encode() + FIXTURE.with_suffix(".torrent").read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        request("/torrent/upload", data=payload, headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        })
        stream(info_hash, auth=False)
        print("PASS web UI, version API, private BitTorrent seed and byte-exact HTTP 206")

    settings, _ = request("/settings", data={"action": "get"}, auth=auth)
    assert json.loads(settings)["ConnectionsLimit"] == 17
    saved, _ = request("/torrents", data={"action": "list"}, auth=auth)
    assert info_hash in {entry["hash"] for entry in json.loads(saved)}
    if stage == "restart":
        stream(info_hash, auth=False)
        print("PASS persisted settings, saved torrent and streaming after stop/start")
    if auth:
        for path, data in (("/", None), ("/settings", {"action": "get"})):
            _, headers = request(path, data=data, status=401)
            assert headers["WWW-Authenticate"].startswith("Basic")
            request(path, data=data, status=401, headers={"Authorization": "Basic d3Jvbmc6d3Jvbmc="})
        stream(info_hash, auth=True)
        print("PASS HTTP Basic auth for UI and API, plus authenticated streaming")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("stage", choices=["initial", "restart", "auth"])
    args = parser.parse_args()
    check(args.tag, args.stage)
