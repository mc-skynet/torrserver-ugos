import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "YouROK/TorrServer"
IMAGE = "ghcr.io/yourok/torrserver"
INITIAL_TAG = "MatriX.152"
INITIAL_DIGEST = "sha256:6f753135c7fe73a32decd3e05ef0edbcc89bbcf08819ea1b645ce343c23df35b"
APP_ID = "com.personal.maxkonoplin.torrserver"
SDK_VERSION = "1.1.0.31"


def run(*argv, cwd=None, capture=False, **kwargs):
    return subprocess.run(
        argv, cwd=cwd, check=True, text=True, capture_output=capture, **kwargs
    ).stdout


def output(*argv, **kwargs):
    return run(*argv, capture=True, **kwargs).strip()


def versions(tag, build=1):
    match = re.fullmatch(r"MatriX\.([1-9][0-9]{0,2})(?:\.([1-9][0-9]?))?", tag)
    if not match or not 1 <= build <= 9999:
        raise ValueError(f"Ineligible MatriX tag or build number: {tag} / {build}")
    major, minor = divmod(int(match[1]), 100)
    release = f"{major}.{minor}.{match[2] or 0}"
    return release, f"{release}.{build:04d}"


def package_name(version):
    return f"amd64_nasync_{APP_ID}_{version}.upk"


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "torrserver-ugos"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(
        urllib.request.Request(f"https://api.github.com/{path}", headers=headers), timeout=45
    ) as response:
        return json.load(response)


def get_amd64_digest(image):
    index = json.loads(output("docker", "buildx", "imagetools", "inspect", "--raw", image))
    digests = [
        item["digest"] for item in index["manifests"]
        if item["platform"].get("os") == "linux"
        and item["platform"].get("architecture") == "amd64"
    ]
    if len(digests) != 1 or not re.fullmatch(r"sha256:[a-f0-9]{64}", digests[0]):
        raise ValueError(f"Expected one Linux AMD64 manifest for {image}")
    return digests[0]


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
