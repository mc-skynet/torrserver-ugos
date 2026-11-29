"""Build pending stable releases, keep unreviewed packages in drafts, and refresh the catalog."""

import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
from urllib.parse import urlsplit

from catalog import catalog_entry
from common import (
    INITIAL_TAG, ROOT, UPSTREAM, api, output, package_name, run, sha256, versions, write_json,
)

ASSETS = {
    "build-info.json", "SHA256SUMS", "icon.png", "LICENSE", "upk-manifest.json",
    "upstream-release-notes.md", "THIRD-PARTY-NOTICES.md", "image-packages.json", "ffmpeg-buildconf.txt",
}
SOURCE_ASSETS = {"corresponding-source.tar.gz", "license-texts-and-notices.tar.gz"}
RELEASE_PATTERN = r"upk-([0-9]+\.[0-9]+\.[0-9]+\.[0-9]{4})"
APPROVALS = ROOT / "distribution-approvals.json"


def summary(message):
    print(message, flush=True)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(path).open("a") as log:
            log.write(f"{message}\n\n")


def page_all(path):
    pages = json.loads(output("gh", "api", "--paginate", "--slurp", path))
    return [item for page in pages for item in page]


def release_version(release):
    match = re.fullmatch(RELEASE_PATTERN, release["tag_name"])
    return match[1] if match else None


def version_key(version):
    return tuple(map(int, version.split(".")))


def complete(release, version):
    assets = release_assets(release)
    return all(
        assets.get(name, {}).get("state") == "uploaded"
        and re.fullmatch(r"sha256:[a-f0-9]{64}", assets[name].get("digest") or "")
        for name in ASSETS | {package_name(version)}
    )


def release_assets(release):
    return {asset["name"]: asset for asset in release["assets"]}


def download(url, path, *, timeout="180"):
    if urlsplit(url).scheme != "https":
        raise ValueError("Release and source downloads must use HTTPS")
    run("curl", "--fail", "--silent", "--show-error", "--location",
        "--proto", "=https", "--proto-redir", "=https", "--retry", "4",
        "--retry-all-errors", "--connect-timeout", "15", "--max-time", timeout, url, "-o", str(path))


def ensure_uploaded(repo, release_id, files):
    assets = None
    for _ in range(5):
        assets = release_assets(api(f"repos/{repo}/releases/{release_id}"))
        if all(
            assets.get(path.name, {}).get("state") == "uploaded"
            and assets[path.name].get("digest") == f"sha256:{digest}"
            for path, digest in files
        ):
            return
        time.sleep(2)
    raise RuntimeError(f"Release {release_id} has assets missing or mismatched after upload")


def upload(repo, release, files):
    files = list(files)
    checksums = [(path, sha256(path)) for path in files]
    run("gh", "release", "upload", release["tag_name"], "--clobber", *map(str, files))
    ensure_uploaded(repo, release["id"], checksums)


def github_release(repo, tag, version, current, workspace):
    if current and complete(current, version):
        return current

    if not os.environ.get("UGCLI"):
        sdk = Path(os.environ["RUNNER_TEMP"]) / "ugcli"
        run(str(ROOT / "scripts/install-sdk.sh"), str(sdk))
        os.environ["UGCLI"] = str(sdk)
    result = workspace / "verified-package"
    run(sys.executable, str(ROOT / "scripts/build.py"), "--tag", tag,
        "--build", str(version_key(version)[3]), "--output", str(result))
    run(sys.executable, str(ROOT / "scripts/test_runtime.py"), str(result))
    release_tag = f"upk-{version}"
    if not current:
        request = {
            "tag_name": release_tag,
            "name": f"TorrServer {tag} · UGOS {version}",
            "target_commitish": os.environ["GITHUB_SHA"],
            "body": (result / "upstream-release-notes.md").read_text(),
            "draft": True,
        }
        current = json.loads(output("gh", "api", "--method", "POST",
                                    f"repos/{repo}/releases", "--input", "-",
                                    input=json.dumps(request)))
        for _ in range(6):
            if any(item["id"] == current["id"] for item in page_all(f"repos/{repo}/releases?per_page=100")):
                break
            time.sleep(2)
        else:
            raise RuntimeError(f"New draft {current['id']} has not propagated yet")
    if not current["draft"]:
        raise RuntimeError(f"Public release {release_tag} is incomplete")
    pending = sorted(ASSETS - {"build-info.json"}) + [package_name(version)]
    upload(repo, current, (result / name for name in pending))
    # Upload the marker only after every other expected asset has been verified.
    upload(repo, current, [result / "build-info.json"])
    summary(f"CI passed for {tag} / {version}: SDK check and pack, AMD64 image and version, "
            "UPK SHA-256, UI and API, private seed with HTTP range streaming, Basic auth and restart persistence.")
    return api(f"repos/{repo}/releases/{current['id']}")


def publish_if_approved(repo, release, tag, approvals, workspace):
    if not release["draft"]:
        return
    if not approvals:
        summary(f"Verified draft retained for {tag} ({release['html_url']}). "
                "Corresponding source and license review are pending.")
        return
    run("gh", "release", "download", release["tag_name"], "-p", "build-info.json", "-D", str(workspace))
    build = json.loads((workspace / "build-info.json").read_text())
    approval = approvals.get(build["image_digest"])
    if not approval:
        summary(f"Verified draft retained for {build['upstream_tag']} ({release['html_url']}). "
                "Corresponding source and license review are pending.")
        return

    # The review record is tied to the exact image and identifies the audited artifacts.
    if approval["upstream_commit"] != build["upstream_commit"]:
        raise ValueError("Distribution approval refers to a different source commit")
    files = []
    for name in sorted(SOURCE_ASSETS):
        item = approval["assets"][name]
        path = workspace / name
        download(item["url"], path, timeout="900")
        if sha256(path) != item["sha256"]:
            raise ValueError(f"Approved asset checksum mismatch: {name}")
        files.append(path)
    upload(repo, release, files)
    notes = workspace / "public-notes.md"
    notes.write_text(
        (release.get("body") or "") + "\n\n"
        "## Corresponding source and licenses\n\n"
        "- Download `corresponding-source.tar.gz` and `license-texts-and-notices.tar.gz` "
        "alongside the UPK in the release assets.\n"
    )
    run("gh", "release", "edit", release["tag_name"], "--draft=false", "--notes-file", str(notes))
    summary(f"Public release published ({release['html_url']}).")


def refresh_catalog(repo, branch, releases, workspace):
    eligible = [
        (version_key(version), release, version) for release in releases
        if (version := release_version(release)) and not release["draft"] and not release["prerelease"]
        and complete(release, version) and SOURCE_ASSETS <= release_assets(release).keys()
    ]
    if not eligible:
        summary("Catalog has no public UPK. Anonymous asset verification is pending publication.")
        return

    _, release, version = max(eligible, key=lambda entry: entry[0])
    publicly_visible = output(
        "curl", "--fail", "--silent", "--show-error", "--retry", "4", "--retry-all-errors",
        "--max-time", "30", f"https://api.github.com/repos/{repo}/releases/tags/{release['tag_name']}",
    )
    public = json.loads(publicly_visible)
    if public["id"] != release["id"] or public["draft"] or public["prerelease"]:
        raise ValueError("Release is not anonymously accessible")
    assets = release_assets(public)
    for name in (package_name(version), "icon.png", "build-info.json", "upk-manifest.json", "SHA256SUMS"):
        path = workspace / name
        download(assets[name]["browser_download_url"], path)
        if "sha256:" + sha256(path) != assets[name]["digest"]:
            raise ValueError(f"Public {name} differs from the verified release asset")
    name = package_name(version)
    if (workspace / "SHA256SUMS").read_text() != f"{sha256(workspace / name)}  {name}\n":
        raise ValueError("Public UPK checksum does not match SHA256SUMS")
    build = json.loads((workspace / "build-info.json").read_text())
    manifest = json.loads((workspace / "upk-manifest.json").read_text())
    entry = catalog_entry(build, manifest, assets)
    current_path = ROOT / "apps.json"
    previous = current_path.read_text()
    write_json(current_path, {"apps": [entry]})
    if current_path.read_text() != previous:
        # Rebase onto the branch tip in case a source change landed during the build.
        run("git", "config", "user.name", "github-actions[bot]", cwd=ROOT)
        run("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com", cwd=ROOT)
        run("git", "add", "apps.json", cwd=ROOT)
        run("git", "commit", "-m", f"Update catalog for {build['upstream_tag']} ({version})", cwd=ROOT)
        run("git", "pull", "--rebase", "origin", branch, cwd=ROOT)
        run("git", "push", "origin", f"HEAD:refs/heads/{branch}", cwd=ROOT)
    summary(f"Catalog asset verified anonymously for {version} ({assets[name]['browser_download_url']}).")


def eligible_candidates(current, approvals, manual_tag, manual_build):
    if manual_tag:
        if not re.fullmatch(r"[0-9]{1,4}", manual_build):
            raise ValueError("Manual builds require a build number from 1 to 9999")
        return [(manual_tag, versions(manual_tag, int(manual_build))[1])]
    candidates = []
    floor = version_key(versions(INITIAL_TAG)[1])
    for release in page_all(f"repos/{UPSTREAM}/releases?per_page=100"):
        if release["draft"] or release["prerelease"]:
            continue
        tag = release["tag_name"]
        try:
            _, version = versions(tag)
        except ValueError:
            continue
        if version_key(version) >= floor:
            known = current.get(version)
            if not known or not complete(known, version) or (known["draft"] and approvals):
                candidates.append((tag, version))
    return sorted(candidates, key=lambda item: version_key(item[1]))


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    branch = os.environ["DEFAULT_BRANCH"]
    approvals = json.loads(APPROVALS.read_text())
    releases = page_all(f"repos/{repo}/releases?per_page=100")
    current = {release_version(release): release for release in releases if release_version(release)}
    candidates = eligible_candidates(current, approvals, os.environ.get("UPSTREAM_TAG", ""),
                                    os.environ.get("BUILD_NUMBER", ""))
    if not candidates:
        summary("No eligible upstream release needs a build.")
    failures = []
    ROOT.joinpath("dist").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="release-", dir=ROOT / "dist") as temporary:
        root = Path(temporary)
        for tag, version in candidates:
            workspace = root / version
            workspace.mkdir()
            try:
                release = github_release(repo, tag, version, current.get(version), workspace)
                publish_if_approved(repo, release, tag, approvals, workspace)
            except Exception as error:
                failures.append(version)
                summary(f"{tag} / {version} is eligible for retry. {type(error).__name__}: {error}")
            finally:
                shutil.rmtree(workspace)
        refresh_catalog(repo, branch, page_all(f"repos/{repo}/releases?per_page=100"), root)
    if failures:
        raise SystemExit(f"Release processing failed for {', '.join(failures)}")


if __name__ == "__main__":
    main()
