#!/bin/sh
set -eu
sdk_version=1.1.0.31
sha256=1156e7d5a980cfad4bd6f3bc08f09fd14918f2ae8a7e6632e8e052d24a87b3b6
destination=${1:?Specify an output path for the Linux AMD64 ugcli}
download=$(mktemp)
trap 'rm -f "$download"' EXIT HUP INT TERM
curl --fail --show-error --silent --location --ipv4 --retry 3 --connect-timeout 90 --max-time 240 \
  "https://osswaf.ugnas.com/pro/ugcli/download/ugcli-v${sdk_version}-linux-amd64" -o "$download"
printf '%s  %s\n' "$sha256" "$download" | sha256sum --check -
install -m 0755 "$download" "$destination"
