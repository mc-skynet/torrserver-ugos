# Builds and distribution

## Upstream and package versions

Accept stable `MatriX.N` and `MatriX.N.P` releases where N is 1–999 and an explicit P is 1–99. Divide N by 100. The quotient is the UGOS major and the remainder is the minor. The patch is P or zero. For instance, **MatriX.152 → 1.52.0.0001** and **MatriX.147.2 → 1.47.2.0001**. The official SDK rejected a three-digit minor component. Repackaging the same tag increments the final four-digit build number. The exact upstream tag appears in the release title, build metadata and catalog.

The initial package locks the Linux AMD64 manifest to `sha256:6f753135c7fe73a32decd3e05ef0edbcc89bbcf08819ea1b645ce343c23df35b`. Later builds resolve and use the per-architecture digest from the exact versioned tag. The build checks the image labels against the tagged upstream commit, checks the executable's reported version with networking disabled, and packages a single-tag Docker archive. It verifies the contents of the SDK-generated UPK and tests the packaged Compose template and embedded image.

## Release automation

GitHub Actions checks stable upstream releases every six hours and on relevant pushes to `main`. Scheduled checks start at MatriX.152. Use **Run workflow** to request a stable tag and an explicit build number. Release runs are serialized. A build remains eligible until the checked assets are uploaded. GitHub's job summary reports whether a release was retained as a draft or made public. Review the run linked in `build-info.json` for the tests for that exact build.

The workflow only lists a UPK in the public catalog after checking its release and direct assets without an authentication token. It downloads the UPK and compares its hash with the published checksum. It derives the catalog entry from the checked UPK manifest. A higher public UPK takes precedence over an older manually rebuilt package.

## Redistributing the official image

The initial image contains TorrServer and its upstream web interface under GPL-3.0, Alpine Linux 3.24.4, FFmpeg 8.1.3 and FFmpeg's linked libraries. The shipped FFmpeg reports `--enable-gpl` and `--enable-version3` with no `--enable-nonfree`. Its license report identifies GPL version 3 or later. The package inventory in the draft provides exact APK package versions, declared licenses and aports recipe commits. It also contains the original GPL-3.0 text, upstream commit, build metadata, and a runtime capture of the FFmpeg configuration.

Before public upload, reconcile the exact image inventory with applicable license texts and notices, and prepare the complete corresponding source. Include the exact TorrServer server and frontend sources, applicable dependency sources, installer and build instructions, the pinned Alpine packages' sources, patches and build scripts, and the matching FFmpeg sources and Alpine build recipe. Retain licensing and attribution from the distributed components. Use the build-info commit to locate the exact TorrServer and UPK build scripts. Record the extraction or retrieval procedure so the archive can be audited against the image inventory. [GPLv3 section 6](https://www.gnu.org/licenses/gpl-3.0.en.html#section6) · [FFmpeg legal information](https://ffmpeg.org/legal.html) · [Alpine aports](https://gitlab.alpinelinux.org/alpine/aports) · [Official TorrServer image](https://github.com/yourok/TorrServer/pkgs/container/torrserver)

The approval file stays empty until that review is complete. To authorize automatic publication for a reviewed digest, add an entry to `distribution-approvals.json` keyed by the full `sha256:…` image digest. The entry must include `upstream_commit` and an `assets` object with `corresponding-source.tar.gz` and `license-texts-and-notices.tar.gz`. Each asset specifies its HTTPS `url` and lowercase hex `sha256`. The workflow verifies and attaches those archives before changing the draft to public. If the official image is found unsuitable for redistribution, keep the draft and qualify a replacement built from the pinned upstream source and redistributable dependencies against the same checks.
