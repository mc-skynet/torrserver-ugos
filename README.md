# TorrServer for UGOS Pro

An AMD64 NASync package for [YouROK/TorrServer](https://github.com/YouROK/TorrServer). It embeds the official TorrServer image and launches the upstream web interface from the UGOS desktop. The first hardware target is the UGREEN NASync DXP2800.

## Release status

TorrServer **MatriX.152** (UPK **1.52.0.0001**) passed the Linux AMD64 build and runtime checks, including HTTP range playback from a private test seed, authentication, and data persistence across a restart. The UPK and `SHA256SUMS` are available to repository maintainers in the draft release. Public downloads and catalog installation are pending publication. UPK 1.52.0.0001 is installed on a DXP2800 and its web interface responds (checked 2026-12-05); playback on that device has not been verified. [CI run](https://github.com/mc-skynet/torrserver-ugos/actions/runs/46303603996) · [Maintainer draft](https://github.com/mc-skynet/torrserver-ugos/releases/tag/untagged-d178277f299089193c03) · [Acceptance results](docs/verification.md)

## Installation

1. Install the **Docker** suite from App Center. The package declares UGOS Pro **1.21.1.0016** and Docker suite **1.21.0.0054** as its minimum versions. Leave TCP **8090** available.
2. Download the AMD64 NASync UPK and verify it against the matching `SHA256SUMS`. [GitHub Releases](https://github.com/mc-skynet/torrserver-ugos/releases)
3. Create a dedicated private folder in UGOS Files. In **App Center → Manual Install**, select the UPK and choose that folder in **TorrServer data folder**.
4. Start TorrServer from App Center and open it from the UGOS desktop. The LAN address is `http://<NAS-LAN-address>:8090/`.

See the [installation guide](docs/install.md) for developer authorization, HTTP authentication, and the optional torrent peer port.

## Community App Store

In **Settings → App Sources** of the UGOS Pro Community App Store, add the [TorrServer catalog URL](https://raw.githubusercontent.com/mc-skynet/torrserver-ugos/main/apps.json) and refresh the source. TorrServer appears after its public AMD64 UPK is verified. During installation, select the same kind of dedicated private data folder. The store uses the four-part UPK version to offer updates. [Community App Store instructions](docs/install.md#community-app-store)

## Updates and recovery

Stop TorrServer in App Center before upgrading and copy the complete data folder to a separate backup location. Keep the previous UPK and its checksum. Install the new package using the same data folder. For rollback, restore the backup that matches the previous UPK into a fresh folder. [Upgrade, rollback, and uninstall](docs/install.md#upgrade-and-roll-back)

## Development

Use Linux AMD64, Docker Engine 28 or later with Compose and Buildx, Python 3.11 or later, Go, Git and curl. Use the pinned UGREEN SDK to build and run the isolated acceptance checks.

```sh
mkdir -p dist/tools
scripts/install-sdk.sh dist/tools/ugcli
UGCLI="$PWD/dist/tools/ugcli" python3 scripts/build.py --output dist/1.52.0.0001
python3 scripts/test_runtime.py dist/1.52.0.0001
(cd dist/1.52.0.0001 && sha256sum --check SHA256SUMS)
```

[GitHub Actions](.github/workflows/release.yml) builds verified stable MatriX releases and uploads them to a draft GitHub Release. Public publication requires matching source and license archives for the exact image digest. This repository is licensed under GPL-3.0. [License](LICENSE) · [Build and distribution guide](docs/distribution.md)
