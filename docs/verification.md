# Acceptance record

## Automated checks

The workflow checks the pinned Linux AMD64 image and executable version, runs the official UGREEN SDK check and pack, and verifies the output UPK and checksum. It loads the image from the UPK, renders the packaged UGOS Compose template and tests the web UI, API, HTTP byte ranges from a private self-seeded torrent, Basic authentication, and settings and torrent-list persistence across a stop/start. Anonymous catalog checks run once a release is publicly accessible.

## Physical DXP2800

Read-only checks on 2026-11-29 identified an AMD64 DXP2800 with UGOS Pro 1.21.1.0016, Docker suite 1.21.0.0054 and Docker Engine 29.6.2. TCP 8090 was free.

| Check | Status |
| --- | --- |
| App Center manual install and folder picker | Pending physical installation |
| Desktop launch, UGOS Stop and Start, LAN playback | Pending physical installation |
| Restart after NAS reboot | Pending physical installation |
| Upgrade with state and credentials preserved, rollback from backup | Pending physical installation |
| Uninstall with two existing shared-folder sentinel files preserved | Pending physical installation |
| Community Store source, folder prompt, install and detection of a higher UPK version | Pending physical installation and public catalog entry |
