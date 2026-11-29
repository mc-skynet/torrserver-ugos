# TorrServer for UGOS Pro

An AMD64 NASync package for [YouROK/TorrServer](https://github.com/YouROK/TorrServer). The package embeds the official TorrServer image and launches its original web interface from the UGOS desktop. The first target is the UGREEN NASync DXP2800.

- [Install, configure, upgrade and roll back](docs/install.md)
- [Build and release](docs/distribution.md)
- [Acceptance results](docs/verification.md)
- [GitHub Releases](https://github.com/maxkonoplin/torrserver-ugos/releases)

The initial build uses TorrServer **MatriX.152** and UPK **1.52.0.0001**. Pending distribution review, maintainers can download it from the verified draft release. The Community App Store catalog gains an entry after the public release and asset are verified.

## Development

Use Linux AMD64, Docker Engine 28 or later with Compose and Buildx, Python 3.11 or later, Go, Git and curl. Use the pinned UGREEN SDK to build and run the isolated acceptance checks.

```sh
mkdir -p dist/tools
scripts/install-sdk.sh dist/tools/ugcli
UGCLI="$PWD/dist/tools/ugcli" python3 scripts/build.py --output dist/1.52.0.0001
python3 scripts/test_runtime.py dist/1.52.0.0001
(cd dist/1.52.0.0001 && sha256sum --check SHA256SUMS)
```

This repository is licensed under GPL-3.0. See [LICENSE](LICENSE) and [the distribution guide](docs/distribution.md) for the embedded project's attribution and image inventory.
