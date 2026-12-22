#!/bin/bash
set -euo pipefail
out=$1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
gzip -dc "$out"/*.img.gz >"$work/image"
for file in www/luci-static/resources/openclash/css/{oc-client,oc-common}.css usr/lib/lua/luci/view/openclash/status.htm; do
    unsquashfs -offset $((66048*512)) -cat "$work/image" "$file" >"$work/${file##*/}"
done
python3 -m venv "$work/python"
"$work/python/bin/pip" install -q playwright==1.52.0
"$work/python/bin/python" imagebuilder/ui-check.py "$work/oc-client.css" "$work/status.htm" "$out/openclash-ui.json"
