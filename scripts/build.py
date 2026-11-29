"""Build and verify a UGOS package from the versioned upstream image."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile

from common import (
    APP_ID, IMAGE, INITIAL_DIGEST, INITIAL_TAG, ROOT, SDK_VERSION, UPSTREAM,
    api, get_amd64_digest, output, package_name, run, sha256, versions, write_json,
)
from catalog import validate_manifest
from upk import package_files, member_name


def matching_commit(tag):
    ref = f"refs/tags/{tag}"
    refs = dict(
        (name, commit) for commit, name in (
            line.split() for line in output(
                "git", "ls-remote", f"https://github.com/{UPSTREAM}.git", ref, f"{ref}^{{}}"
            ).splitlines()
        )
    )
    return refs.get(f"{ref}^{{}}") or refs[ref]


def inspect_image_archive(stream, expected_tag, expected_config):
    with tarfile.open(fileobj=stream, mode="r|*") as archive:
        configs = set()
        manifest = None
        for member in archive:
            if member.name == "manifest.json":
                manifest = json.load(archive.extractfile(member))
            elif member.name in (f"blobs/sha256/{expected_config}", f"{expected_config}.json"):
                data = archive.extractfile(member).read()
                config = json.loads(data)
                if (hashlib.sha256(data).hexdigest() == expected_config
                        and config["architecture"] == "amd64" and config["os"] == "linux"):
                    configs.add(member.name)
        if (not manifest or len(manifest) != 1 or manifest[0]["RepoTags"] != [expected_tag]
                or manifest[0]["Config"] not in configs):
            raise ValueError("Embedded Docker archive does not match the pinned image and Compose tag")


def inspect_upk(path, project, image, expected_config):
    expected = {"config.json", "docker-compose.tmpl", "icon.png", "images/torrserver.tar"}
    matched = set()
    manifest = None
    with package_files(path) as archive:
        for member in archive:
            name = member_name(member)
            if name not in expected or not member.isfile():
                continue
            if name in matched:
                raise ValueError(f"Unexpected duplicate UPK member: {name}")
            matched.add(name)
            with archive.extractfile(member) as stream:
                if name == "config.json":
                    manifest = json.load(stream)
                elif name == "docker-compose.tmpl":
                    template = stream.read().decode()
                    if image not in template or "index .DATA_PATH 0" not in template:
                        raise ValueError("Packaged Compose template is missing the image or DATA_PATH")
                elif name == "icon.png":
                    if stream.read() != (project / "rootfs_common/icon.png").read_bytes():
                        raise ValueError("Packaged icon differs from the checked icon")
                else:
                    inspect_image_archive(stream, image, expected_config)
    if matched != expected:
        raise ValueError(f"Missing UPK members: {expected - matched}")
    return manifest


def build(tag, build_number, destination, sdk):
    base_version, version = versions(tag, build_number)
    release = api(f"repos/{UPSTREAM}/releases/tags/{tag}")
    if release["draft"] or release["prerelease"] or release["tag_name"] != tag:
        raise ValueError(f"{tag} is not a stable upstream release")

    commit = matching_commit(tag)
    tagged_image = f"{IMAGE}:{tag.lower()}"
    digest = get_amd64_digest(tagged_image)
    if tag == INITIAL_TAG and digest != INITIAL_DIGEST:
        raise ValueError(f"{tag} AMD64 digest changed from {INITIAL_DIGEST} to {digest}")
    pinned_image = f"{tagged_image}@{digest}"
    run("docker", "pull", "--platform", "linux/amd64", pinned_image)
    image = json.loads(output("docker", "image", "inspect", "--format", "{{json .}}", pinned_image))
    labels = image["Config"]["Labels"]
    if (image["Os"], image["Architecture"], labels["org.opencontainers.image.revision"],
            labels["org.opencontainers.image.version"]) != ("linux", "amd64", commit, tag):
        raise ValueError("Image platform or upstream provenance does not match the release")
    image_manifest = json.loads(output(
        "docker", "buildx", "imagetools", "inspect", "--raw", pinned_image
    ))
    config_digest = image_manifest["config"]["digest"].removeprefix("sha256:")
    if not config_digest or output(
        "docker", "run", "--rm", "--platform", "linux/amd64", "--network", "none",
        "--entrypoint", "/usr/bin/torrserver", pinned_image, "--version",
    ) != f"TorrServer {tag}":
        raise ValueError("Image binary does not report the expected TorrServer version")

    ffmpeg = output(
        "docker", "run", "--rm", "--platform", "linux/amd64", "--network", "none",
        "--entrypoint", "/usr/bin/ffmpeg", pinned_image, "-version",
    )
    alpine_inventory = output(
        "docker", "run", "--rm", "--platform", "linux/amd64", "--network", "none",
        "--entrypoint", "/bin/cat", pinned_image, "/lib/apk/db/installed",
    )
    packages = []
    for record in alpine_inventory.split("\n\n"):
        fields = dict(line.split(":", 1) for line in record.splitlines() if ":" in line)
        if "P" in fields:
            packages.append({key: fields.get(field) for key, field in (
                ("name", "P"), ("version", "V"), ("license", "L"), ("origin", "o"),
                ("aports_commit", "c"), ("url", "U"),
            )})
    alpine_version = output(
        "docker", "run", "--rm", "--platform", "linux/amd64", "--network", "none",
        "--entrypoint", "/bin/cat", pinned_image, "/etc/alpine-release",
    )
    print(ffmpeg, flush=True)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="package-", dir=destination.parent) as temp:
        workspace = Path(temp)
        project = workspace / "ugos"
        shutil.copytree(ROOT / "ugos", project)
        project_yaml = project / "project.yaml"
        project_yaml.write_text(project_yaml.read_text().replace('version: "1.52.0"', f'version: "{base_version}"'))
        compose = project / "rootfs_common/docker-compose.yaml"
        compose.write_text(compose.read_text().replace(f"{IMAGE}:{INITIAL_TAG.lower()}", tagged_image))
        image_dir = project / "rootfs_amd64/images"
        image_dir.mkdir(parents=True, exist_ok=True)
        archive = image_dir / "torrserver.tar"
        run("docker", "tag", pinned_image, tagged_image)
        run("docker", "image", "save", "--platform", "linux/amd64", "-o", str(archive), tagged_image)
        sdk_version = output(sdk, "--version", cwd=project)
        if SDK_VERSION not in sdk_version.split():
            raise ValueError(f"Unexpected SDK version: {sdk_version}")
        run(sdk, "check", cwd=project)
        run(sdk, "pack", "--arch", "amd64", "--product-series", "nasync",
            "--build", str(build_number), cwd=project)
        upk = project / "build_dir/pkgs/upk" / package_name(version)
        manifest = inspect_upk(upk, project, tagged_image, config_digest)
        validate_manifest(manifest, version)
        result = workspace / "verified-package"
        result.mkdir()
        write_metadata(result, tag, version, commit, pinned_image, ffmpeg, alpine_version,
                       packages, release, manifest)
        shutil.copyfile(project / "rootfs_common/icon.png", result / "icon.png")
        shutil.copyfile(ROOT / "LICENSE", result / "LICENSE")
        shutil.copyfile(upk, result / upk.name)
        (result / "SHA256SUMS").write_text(f"{sha256(result / upk.name)}  {upk.name}\n")
        if destination.exists():
            raise FileExistsError(f"Output already exists: {destination}")
        result.rename(destination)
    print(destination / upk.name)


def write_metadata(result, tag, version, commit, image, ffmpeg, alpine_version, packages, release, manifest):
    write_json(result / "upk-manifest.json", manifest)
    write_json(result / "image-packages.json", {"alpine_version": alpine_version, "packages": packages})
    (result / "ffmpeg-buildconf.txt").write_text(ffmpeg + "\n")
    (result / "upstream-release-notes.md").write_text(
        f"# TorrServer {tag}\n\n{release['html_url']}\n\n{release['body'] or ''}\n"
    )
    packaging_commit = os.environ.get("GITHUB_SHA") or output("git", "rev-parse", "HEAD", cwd=ROOT)
    write_json(result / "build-info.json", {
        "upstream_tag": tag,
        "upstream_commit": commit,
        "upstream_source": f"https://github.com/{UPSTREAM}/tree/{commit}",
        "image": image,
        "image_digest": image.split("@")[1],
        "platform": "linux/amd64",
        "upk_version": version,
        "ugcli_version": SDK_VERSION,
        "packaging_commit": packaging_commit,
        "run_url": (
            f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
            if os.environ.get("GITHUB_RUN_ID") else None
        ),
    })
    source = f"https://github.com/{UPSTREAM}/tree/{commit}"
    (result / "THIRD-PARTY-NOTICES.md").write_text(
        f"# Third-party notices\n\n"
        f"TorrServer {tag}, its web UI and the package icon originate from YouROK/TorrServer. "
        f"The TorrServer GPL-3.0 license is included as LICENSE. "
        f"[Exact upstream source and Docker build scripts]({source}).\n\n"
        f"The embedded image also contains Alpine {alpine_version}, FFmpeg and linked libraries. "
        f"See image-packages.json for package versions, declared licenses and aports recipes and "
        f"ffmpeg-buildconf.txt for flags reported by the shipped FFmpeg executable.\n\n"
        f"See docs/distribution.md in the packaging repository for the publication gate and source requirements.\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default=INITIAL_TAG)
    parser.add_argument("--build", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sdk = os.environ.get("UGCLI", "ugcli")
    if "/" in sdk:
        sdk = str(Path(sdk).resolve())
    build(args.tag, args.build, args.output.resolve(), sdk)
