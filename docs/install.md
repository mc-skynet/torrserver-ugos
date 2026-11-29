# Install and operate TorrServer

## App Center manual installation

1. Sign in to UGOS on the local network as a NAS administrator. Install or update the UGOS **Docker** suite in App Center. The package declares UGOS Pro **1.21.1.0016** and Docker suite **1.21.0.0054** as conservative minimums for the first target.
2. On a test NAS, complete developer authorization if App Center asks for it. See the separate instructions below.
3. Download the AMD64 NASync UPK and `SHA256SUMS` for the same release. Compare the UPK's SHA-256 with the published value using your computer's file checksum utility.
4. In UGOS **Files**, create a dedicated folder within a share that only intended administrators can access, for example `appdata/TorrServer`. Create its `config` subfolder in Files if you plan to manage the credentials file from UGOS.
5. Open **App Center → Manual Install**, select the UPK, and choose the dedicated data folder in the **TorrServer data folder** picker. Select the same folder for subsequent versions.
6. Start TorrServer from **App Center** and click **TorrServer** on the UGOS desktop. It opens the upstream interface at `http://<NAS-LAN-address>:8090/`. App Center provides the service's Start and Stop controls.

TCP 8090 serves the web interface, API, and streaming. If Start reports that 8090 is occupied or Docker logs a bind or port allocation error, free that port in UGOS and start again. Keep router port forwarding for TorrServer disabled.

### Developer authorization for physical testing

Sign in to the [UGREEN Developer Center](https://developer.ugnas.com/) and submit the target NAS's administrator name, device serial number and built-in LAN 1 MAC address under **Device Signature Application**. Use the values from UGOS **Control Panel → About**. After approval, save the supplied signature as `ugdev.sig` directly in the administrator's **Personal Folder**. On recent firmware open **App Center → Settings → App Development Settings → Authorize**. The administrator can then run the manual-install flow. [UGREEN testing guide](https://developer.ugnas.com/doc/backend/quick-start/testing.html)

## Community App Store

In the **UGOS Pro Community App Store** application, open **Settings → App Sources** and add the following catalog URL.

```text
https://raw.githubusercontent.com/maxkonoplin/torrserver-ugos/main/apps.json
```

Refresh the store, open **TorrServer**, and choose the dedicated folder when prompted. To upgrade, refresh the same source and use **Update** when the store shows a higher four-part UPK version. Make the backup described below before installing the update. The catalog starts empty and lists the AMD64 build once its public download has been verified. [Community App Store catalog and source instructions](https://club.ugnas.com/forum.php?mod=viewthread&tid=6529)

## Persistent files and authentication

| Path relative to the selected folder | Purpose |
| --- | --- |
| `config/` | Persistent upstream state under `/opt/ts/config`. Includes `settings.json`, `config.db` with saved torrent metadata, and any upstream-generated configuration or certificates. Back up this directory. |
| `config/accs.db` | Optional upstream HTTP Basic credentials file. It is a JSON object mapping usernames to plaintext passwords. Protect the folder and its backups. |
| `logs/torrserver.log` | Upstream server log. |
| `torrents/` | Drop a `.torrent` file here to use upstream's watched-folder importer. |
| `cache/` | Optional transient disk cache. TorrServer caches in RAM by default. To use disk, enable disk caching in upstream Settings and set the container path to `/opt/ts/cache`. |

To enable authentication, stop TorrServer in App Center. Use a local editor to create a file named `accs.db` with a JSON object such as `{"your-user":"your-unique-password"}`, then upload it into `config/` with UGOS Files and start the app. Open the UI in a fresh private window and verify that it prompts for credentials and rejects an incorrect password. Restrict the file and backups to administrators, and keep plaintext HTTP traffic on a trusted LAN. Remove the file while TorrServer is stopped if you intend to disable authentication.

### Optional inbound BitTorrent peers

The standard UPK publishes only TCP 8090. It can initiate outbound peer connections with that configuration. For incoming peer connections in an advanced deployment, set a fixed **Peers Listen Port** in TorrServer, for example 16881, and publish that same container port separately for **TCP** (BitTorrent peers) and **UDP** (uTP peers and DHT). Docker port examples are `16881:16881/tcp` and `16881:16881/udp`. These optional mappings require a custom deployment or UPK rebuild. Keep the NAS on your LAN and leave router forwarding disabled.

## Upgrade and roll back

1. Download the new UPK and verify its checksum. Keep the previous UPK and checksum.
2. Stop TorrServer in App Center. In UGOS Files, copy the complete selected data folder to a separate backup location using an administrator account with access to the app files and label the copy with the installed UPK version. Keep the backup outside the folder passed to TorrServer.
3. Install the newer UPK from App Center or use the Community App Store update. If prompted, pick the original dedicated data folder.
4. Start TorrServer from App Center. Verify the version in the web UI, check that settings and the saved torrent list are intact, test credentials if enabled, and play a video from a LAN client.
5. To roll back, stop the new package. Keep a separate copy of its data, then uninstall it in App Center. Restore the old backup into a fresh dedicated folder and manually install the previous UPK. Select the restored folder and check settings, credentials, the saved torrent list and playback.

Uninstall is intended to remove the app, its UGOS-managed container and shortcut. Treat the image as a Docker-suite-managed cache. The selected shared folder and separately stored backups are outside the package. During the first hardware test, place a sentinel file in each folder and verify both files survive uninstall before trusting this behavior with live data.
