#!/usr/bin/env bash
set -euo pipefail
umask 022

sdk=$1
incoming=$2
output=$3
export MIGRATION_APK_KEY=$4
shift 4
cd "$sdk"
mkdir -p "$output" package/migration
# Sign each SDK package as it is created, using the ImageBuilder's local key.
python3 - <<'PYSDK'
from pathlib import Path
path = Path('include/package-pack.mk')
content = path.read_text()
original = '/bin/apk mkpkg '
signed = '/bin/apk mkpkg --sign-key "$(MIGRATION_APK_KEY)" '
if signed not in content:
    if content.count(original) != 1:
        raise SystemExit('Unexpected APK packaging recipe')
    path.write_text(content.replace(original, signed))
PYSDK

# Only package recipes used by the adapters are installed. The SDK feed refs
# are checked against the release metadata before invoking this script.
./scripts/feeds update base packages luci
./scripts/feeds install luci-base luci-compat dnsmasq-full curl ca-bundle ip-full ruby-yaml kmod-tun unzip golang

selected=()
recipes=()
for plugin in "$@"; do
    source_dir=$(mktemp -d "$incoming/$plugin.XXXXXX")
    tar -xzf "$incoming/$plugin-source.tar.gz" -C "$source_dir" --strip-components=1
    case "$plugin" in
        openclash)
            cp -a "$source_dir/luci-app-openclash" package/migration/
            recipe=package/migration/luci-app-openclash
            sed -i 's/^\s*PKGARCH:=.*$/\tPKGARCH:=$(ARCH_PACKAGES)/' "$recipe/Makefile"
            mkdir -p "$recipe/root/etc/openclash/core"
            gzip -dc "$incoming/mihomo.gz" > "$recipe/root/etc/openclash/core/clash_meta"
            chmod 0755 "$recipe/root/etc/openclash/core/clash_meta"
            readelf -h "$recipe/root/etc/openclash/core/clash_meta" | grep 'X86-64'
            if readelf -l "$recipe/root/etc/openclash/core/clash_meta" | grep -q INTERP; then
                echo 'The pinned Mihomo core must be statically linked' >&2
                exit 1
            fi
            make -C "$recipe/tools/po2lmo"
            export PATH="$sdk/$recipe/tools/po2lmo:$PATH"
            selected+=(luci-app-openclash)
            recipes+=(luci-app-openclash)
            ;;
        lucky)
            cp -a "$source_dir/lucky" "$source_dir/luci-app-lucky" package/migration/
            tarball=lucky_3.8.1_Linux_x86_64.tar.gz
            cp "$incoming/$tarball" dl/
            hash=$(sha256sum "$incoming/$tarball" | cut -d' ' -f1)
            sed -i -e 's/^PKG_VERSION:=3.5.0$/PKG_VERSION:=3.8.1/' \
                -e 's|^PKG_SOURCE_URL:=.*|PKG_SOURCE_URL:=https://release.66666.host/v3.8.1/3.8.1_lucky/|' \
                -e "s/^PKG_HASH:=skip$/PKG_HASH:=$hash/" package/migration/lucky/Makefile
            selected+=(lucky luci-app-lucky luci-i18n-lucky-zh-cn)
            recipes+=(lucky luci-app-lucky)
            ;;
        openlist)
            cp -a "$source_dir/openlist" "$source_dir/luci-app-openlist" package/migration/
            # Initialize a fresh database at service start and retain restored data.
            sed -i '\|$(CURDIR)/files/data.db|d' package/migration/openlist/Makefile
            sed -i "s/option tls_insecure_skip_verify '1'/option tls_insecure_skip_verify '0'/" \
                package/migration/openlist/files/openlist.config
            selected+=(openlist luci-app-openlist luci-i18n-openlist-zh-cn)
            recipes+=(openlist luci-app-openlist)
            ;;
    esac
done

make defconfig
for name in "${selected[@]}"; do
    printf 'CONFIG_PACKAGE_%s=m\n' "$name" >> .config
done
printf '%s\n' CONFIG_USE_APK=y CONFIG_PACKAGE_firewall4=m >> .config
make defconfig
grep -qx CONFIG_USE_APK=y .config
for name in "${selected[@]}"; do
    if ! grep -Eq "^CONFIG_PACKAGE_${name}=[my]$" .config; then
        echo "SDK failed to select $name" >&2
        exit 1
    fi
done

jobs=$(nproc)
(( jobs <= 4 )) || jobs=4
for name in "${recipes[@]}"; do
    make "package/migration/$name/compile" -j"$jobs" V=s
done
for name in "${selected[@]}"; do
    mapfile -t files < <(find bin/packages -type f -name "$name-[0-9]*.apk")
    if (( ${#files[@]} != 1 )); then
        echo "Expected exactly one SDK APK for $name, found ${#files[@]}" >&2
        exit 1
    fi
    cp "${files[0]}" "$output/"
done
