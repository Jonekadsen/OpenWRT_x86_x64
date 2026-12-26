#!/bin/sh
# 3.0.5 adbsign references ac->trust before loading --keys-dir. Load the
# supplied build public key before processing the input. Verification stays on.
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
curl -fsSL --proto '=https' https://codeload.github.com/alpinelinux/apk-tools/tar.gz/refs/tags/v3.0.5 -o "$d/src.tgz"
echo "8795712ce02457d29c0beb18f82851b408d1d47f98a0cbbbd33ab5ea496f665d  $d/src.tgz" | sha256sum -c
tar -xf "$d/src.tgz" --strip-components=1 -C "$d"
sed -i 's/\&ctx->ac->trust, NULL, process_block/apk_ctx_get_trust(ctx->ac), NULL, process_block/' "$d/src/app_adbsign.c"
grep -Fq 'apk_ctx_get_trust(ctx->ac), NULL, process_block' "$d/src/app_adbsign.c"
sed -i "s|^subdirs.*:= libfetch.*|subdirs := src/|" "$d/Makefile"
make -C "$d" -j2 URL_BACKEND=wget STATIC=y LUA=no CFLAGS="-Os -g0" LDFLAGS=-s
install -m755 "$d/src/apk.static" "$1"
