#!/usr/bin/env bash
# No network or root needed. Exercise both delivery paths, even before the first release.
set -Eeuo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
source=$work/repo
mkdir -p "$source"/{dist,native}
sed '$d' install.sh > "$work/functions"
# shellcheck disable=SC1091
source "$work/functions"
dpkg() { echo "$cpu"; }
curl() {
  [[ $* == *"/native-v1/$asset "* ]] && cp "$work/download" "${!#}"
}
for pair in amd64:x86_64 arm64:aarch64; do
  cpu=${pair%:*}
  asset=sample-${pair#*:}
  printf '%s' "$asset" > "$work/download"
  cp "$work/download" "$source/dist/$asset"
  sha256sum "$work/download" > "$source/native/$asset.sha256"
  cp "$source/native/$asset.sha256" "$source/dist/"
  BONPLAND_SOURCE=$source native_program sample
  cmp "$work/download" "$work/sample"
  echo corrupt > "$source/dist/$asset"
  if BONPLAND_SOURCE=$source native_program sample; then exit 1; fi
  BONPLAND_SOURCE='' native_program sample
  cmp "$work/download" "$work/sample"
  echo corrupt > "$work/download"
  if BONPLAND_SOURCE='' native_program sample; then exit 1; fi
done
cpu=unsupported
if native_program sample; then exit 1; fi
