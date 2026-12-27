#!/bin/bash
# Disposable keys only. Verify the exact tested feed can be re-signed before
# uploading a verified candidate; this directory is never published.
set -euo pipefail
umask 077
here=$(dirname "$0")
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
export ADBSIGN="$d/sign-tool"
bash "$here/sign-tool.sh" "$ADBSIGN"
python3 -B "$here/test_sign.py" "$1/ib/staging_dir/host/bin/apk"
openssl ecparam -name prime256v1 -genkey -noout -out "$d/private"
SIGNING_KEY=$(cat "$d/private")
PUBLIC_SHA256=$(openssl pkey -in "$d/private" -pubout | sha256sum | cut -d' ' -f1)
export SIGNING_KEY PUBLIC_SHA256
python3 -B "$here/promote.py" "$1" "$d/site"
unset SIGNING_KEY
python3 -B "$here/check-site.py" "$d/site" local "$1/ib/staging_dir/host/bin/apk"
cd "$d/site/25.12.2/x86_64"
sha256sum -c SHA256SUMS
"$1/ib/staging_dir/host/bin/apk" --keys-dir "$PWD/keys" verify packages.adb *.apk
