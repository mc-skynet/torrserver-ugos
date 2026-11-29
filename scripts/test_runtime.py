"""Test the packaged Compose and Docker archive without external network access."""

import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid

from check_http import CREDENTIALS
from common import ROOT, output, package_name, run, sha256
from upk import package_files, member_name

PYTHON_IMAGE = "python:3.12-slim@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217"


def check(result):
    metadata = json.loads((result / "build-info.json").read_text())
    package = result / package_name(metadata["upk_version"])
    if (result / "SHA256SUMS").read_text() != f"{sha256(package)}  {package.name}\n":
        raise ValueError("UPK checksum does not match SHA256SUMS")
    run("docker", "pull", "--platform", "linux/amd64", PYTHON_IMAGE)
    with tempfile.TemporaryDirectory(prefix="runtime-", dir=result.parent) as temp:
        work = Path(temp)
        data = work / "data"
        for directory in ("config", "logs", "torrents", "cache"):
            (data / directory).mkdir(parents=True)
        fixture = work / "fixture"
        fixture.mkdir()
        dependencies = work / "test-dependencies"
        dependencies.mkdir()
        run(
            "docker", "run", "--rm", "--platform", "linux/amd64",
            "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{dependencies}:/test-dependencies", "-v", f"{ROOT / 'scripts'}:/tests:ro",
            PYTHON_IMAGE, "python", "-m", "pip", "install", "--disable-pip-version-check",
            "--only-binary=:all:", "--require-hashes", "--target", "/test-dependencies",
            "-r", "/tests/test-requirements.txt",
        )
        container_id = f"torrserver-test-{uuid.uuid4().hex[:10]}"
        compose = work / "docker-compose.yaml"
        override = work / "isolated.json"
        template = work / "docker-compose.tmpl"
        with package_files(package) as upk:
            for member in upk:
                if member_name(member) == "docker-compose.tmpl":
                    template.write_bytes(upk.extractfile(member).read())
                if member_name(member) == "images/torrserver.tar":
                    with (work / "image.tar").open("wb") as destination:
                        shutil.copyfileobj(upk.extractfile(member), destination)
        compose.write_text(output("go", "run", str(ROOT / "scripts/render_compose.go"),
                                  str(template), str(data)) + "\n")
        run("docker", "load", "-i", str(work / "image.tar"))
        image = metadata["image"].split("@")[0]
        run(
            "docker", "run", "--rm", "--network", "none", "--platform", "linux/amd64",
            "-v", f"{fixture}:/fixture", "--entrypoint", "ffmpeg", image,
            "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=20",
            "-t", "3", "-c:v", "mpeg4", "-movflags", "+faststart", "/fixture/sample.mp4",
        )
        override.write_text(json.dumps({
            "services": {
                "torrserver": {"platform": "linux/amd64"},
                "seed": {
                    "image": PYTHON_IMAGE, "platform": "linux/amd64", "pull_policy": "never",
                    "command": ["python", "/tests/torrent_fixture.py"],
                    "environment": {"PYTHONPATH": "/test-dependencies"},
                    "volumes": [f"{fixture}:/fixture", f"{ROOT / 'scripts'}:/tests:ro",
                                f"{dependencies}:/test-dependencies:ro"],
                },
            },
            "networks": {"default": {"internal": True}},
        }))
        command = ("docker", "compose", "-p", container_id, "-f", str(compose), "-f", str(override))
        try:
            run(*command, "up", "-d", "--pull", "never", cwd=work)
            for stage in ("initial", "restart", "auth"):
                if stage == "restart":
                    run(*command, "stop", "torrserver", cwd=work)
                    run(*command, "start", "torrserver", cwd=work)
                if stage == "auth":
                    run(*command, "stop", "torrserver", cwd=work)
                    credentials_path = data / "config/accs.db"
                    credentials_path.touch(mode=0o600)
                    credentials_path.write_text(json.dumps(CREDENTIALS))
                    run(*command, "start", "torrserver", cwd=work)
                run(*command, "exec", "-T", "seed", "python", "/tests/check_http.py",
                    metadata["upstream_tag"], stage, cwd=work)
        except Exception:
            run(*command, "logs", "--tail", "60", cwd=work)
            log = data / "logs/torrserver.log"
            if os.access(log, os.R_OK):
                print("\n".join(log.read_text(errors="replace").splitlines()[-60:]), flush=True)
            raise
        finally:
            run(*command, "down", "--volumes", cwd=work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    check(args.build.resolve())
