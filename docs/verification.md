# Acceptance record

## Automated checks

The [successful Linux AMD64 GitHub Actions run](https://github.com/maxkonoplin/torrserver-ugos/actions/runs/46303603996) verified MatriX.152 and uploaded the checked 1.52.0.0001 assets to [the maintainer draft](https://github.com/maxkonoplin/torrserver-ugos/releases/tag/untagged-d178277f299089193c03).

| Check | Result |
| --- | --- |
| Pinned AMD64 manifest and reported upstream version | Passed |
| UGREEN SDK check and pack, embedded image and UPK SHA-256 | Passed |
| Original web UI and API, private BitTorrent seed and byte-exact HTTP 206 | Passed |
| Upstream Basic authentication, settings and saved torrent list after stop/start | Passed |
| Anonymous public UPK download and live catalog link | Pending publication |

## Physical DXP2800

Read-only checks on 2026-11-29 identified an AMD64 DXP2800 with UGOS Pro 1.21.1.0016, Docker suite 1.21.0.0054 and Docker Engine 29.6.2. TCP 8090 was free. App Center accepted the package file selection and displayed “Please check the device (or app package) security signature.” Installation is pending UGREEN device authorization.

| Check | Status |
| --- | --- |
| App Center manual install and folder picker | Pending device authorization |
| Desktop launch, UGOS Stop and Start, LAN playback | Pending device authorization |
| Restart after NAS reboot | Pending physical test in a maintenance window |
| Upgrade with state and credentials preserved, rollback from backup | Pending device authorization |
| Uninstall with two existing shared-folder sentinel files preserved | Pending device authorization |
| Community Store source, folder prompt, install and detection of a higher UPK version | Pending device authorization and public catalog entry |
