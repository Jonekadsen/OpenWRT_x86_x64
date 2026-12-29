#!/usr/bin/env bash
set -euo pipefail
umask 022

sdk=$1
incoming=$2
output=$3
export MIGRATION_APK_KEY=$4
lucky_url=$5
shift 5
here=$(cd "$(dirname "$0")" && pwd)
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

# The SDK feed refs are checked against the release metadata before use.
# Feed installation makes runtime dependency metadata available to the SDK.
./scripts/feeds update base packages luci
./scripts/feeds install -p base firewall4
# feeds treats toolchain as a core recipe and skips creating its feed link.
# The SDK redistributes the checked toolchain, and this matching recipe exports its APK metadata.
ln -sfn ../../../feeds/base/libs/toolchain package/feeds/base/toolchain
test -f package/feeds/base/toolchain/Makefile
./scripts/feeds install luci-base luci-compat dnsmasq-full curl ca-bundle ip-full ruby-yaml kmod-tun unzip

if [[ ${NATIVE_NETDATA:-0} == 0 ]]; then
./scripts/feeds install -p packages netdata
nd=feeds/packages/admin/netdata
grep -qx 'PKG_VERSION:=1.38.1' "$nd/Makefile"
grep -qx 'PKG_RELEASE:=3' "$nd/Makefile"
grep -qx 'PKG_HASH:=e32a5427f0c00550210dbbf0046c2621313955256edf836db686e2bc270b8d10' "$nd/Makefile"
cp "$here/netdata-loop.patch" "$nd/patches/005-close-loop-once.patch"
sed -i 's/^PKG_RELEASE:=3$/PKG_RELEASE:=4/' "$nd/Makefile"
selected=(netdata)
else
    selected=()
fi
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
            tar -xOzf "$incoming/developer.tar.gz" clash > "$recipe/root/etc/openclash/core/clash_meta"
            sed -i "s/option release_branch 'master'/option release_branch 'dev'/" "$recipe/root/etc/config/openclash"
            sed -i 's/CORE_ARCH="linux-amd64-v1"/CORE_ARCH="linux-amd64-v3"/' "$recipe/root/etc/uci-defaults/luci-openclash"
            grep -q 'CORE_ARCH="linux-amd64-v3"' "$recipe/root/etc/uci-defaults/luci-openclash"
            # Upstream boot() calls restart, whose stop_service rewrites DNS/firewall.
            # With no profile or configured subscription, wait for provisioning.
            python3 - "$recipe/root/etc/init.d/openclash" <<'PYBOOT'
import sys
from pathlib import Path
init = Path(sys.argv[1])
source = init.read_text()
anchor = 'boot()\n{\n   delay_start='
if source.count(anchor) != 1:
    raise SystemExit('Unexpected OpenClash boot implementation')
guard = '''boot()
{
   local profile
   if [ "$(uci_get_config enable)" = 1 ]; then
      profile=$(uci_get_config config_path)
      if [ ! -s "$profile" ]; then
         for profile in /etc/openclash/config/*; do
            [ -f "$profile" ] && [ -s "$profile" ] && break
         done
         if [ ! -s "$profile" ] && ! uci -q show openclash | grep -q '=config_subscribe$'; then
            logger -t openclash "Waiting for a profile"
            return 0
         fi
      fi
   fi
   delay_start='''
init.write_text(source.replace(anchor, guard))
PYBOOT
            sh -n "$recipe/root/etc/init.d/openclash"
            chmod 0755 "$recipe/root/etc/openclash/core/clash_meta"
            readelf -h "$recipe/root/etc/openclash/core/clash_meta" | grep 'X86-64'
            if readelf -l "$recipe/root/etc/openclash/core/clash_meta" | grep -q INTERP; then
                echo 'The pinned Mihomo core must be statically linked' >&2
                exit 1
            fi
            make -C "$recipe/tools/po2lmo"
            install -Dm755 "$recipe/tools/po2lmo/src/po2lmo" "$sdk/staging_dir/hostpkg/bin/po2lmo"
            export PATH="$sdk/staging_dir/hostpkg/bin:$PATH"
            selected+=(luci-app-openclash)
            recipes+=(luci-app-openclash)
            ;;
        lucky)
            cp -a "$source_dir/lucky" "$source_dir/luci-app-lucky" package/migration/
            tarball=${lucky_url##*/}
            [[ "$tarball" =~ ^lucky_([0-9]+[.][0-9]+[.][0-9]+)_Linux_x86_64[.]tar[.]gz$ ]]
            version=${BASH_REMATCH[1]}
            [[ "$lucky_url" == "https://release.66666.host/v$version/${version}_lucky/$tarball" || "$lucky_url" == "https://release.66666.host/v3.10.0beta/3.10.0_lucky/lucky_3.10.0_Linux_x86_64.tar.gz" ]]
            cp "$incoming/$tarball" dl/
            hash=$(sha256sum "$incoming/$tarball" | cut -d' ' -f1)
            sed -i -e "s/^PKG_VERSION:=.*/PKG_VERSION:=$version/" \
                -e "s|^PKG_SOURCE_URL:=.*|PKG_SOURCE_URL:=${lucky_url%/*}/|" \
                -e "s/^PKG_HASH:=skip$/PKG_HASH:=$hash/" package/migration/lucky/Makefile
            if [[ ${PUBLISHER_LUCKY:-} != 1 ]]; then
                selected+=(lucky)
                recipes+=(lucky)
            fi
            selected+=(luci-app-lucky luci-i18n-lucky-zh-cn)
            recipes+=(luci-app-lucky)
            ;;
        openlist)
            # Use the official Go host binary for the same compiler release as
            # the pinned SDK feed. The SDK Go recipe uses its musl cross compiler.
            grep -qx 'GO_VERSION_MAJOR_MINOR:=1.26' feeds/packages/lang/golang/golang1.26/Makefile
            grep -qx 'GO_VERSION_PATCH:=8' feeds/packages/lang/golang/golang1.26/Makefile
            go_host="$sdk/staging_dir/hostpkg/lib/go-1.26"
            mkdir -p "$go_host" "$sdk/staging_dir/hostpkg/bin"
            tar -xzf "$incoming/go-openlist.tar.gz" -C "$go_host" --strip-components=1
            ln -sfn ../lib/go-1.26/bin/go "$sdk/staging_dir/hostpkg/bin/go"
            cp -a "$source_dir/openlist" "$source_dir/luci-app-openlist" package/migration/
            sed -i '/^GO_PKG:=/a GO_PKG_BUILD_PKG:=$(GO_PKG)/v4\nGO_PKG_INSTALL_ALL:=1' \
                package/migration/openlist/Makefile
            sed -i -e '\|/golang-package.mk$|a GO_MOD_ARGS += -buildvcs=false' \
                -e 's/DEPENDS:=$(GO_ARCH_DEPENDS) +ca-bundle/DEPENDS:=$(GO_ARCH_DEPENDS) +ca-bundle +libgcc/' \
                package/migration/openlist/Makefile
            # Initialize a fresh database at service start and retain restored data.
            sed -i '\|$(CURDIR)/files/data.db|d' package/migration/openlist/Makefile
            sed -i "s/option tls_insecure_skip_verify '1'/option tls_insecure_skip_verify '0'/" \
                package/migration/openlist/files/openlist.config
            sed -i 's/config_get tls_insecure_skip_verify $1 tls_insecure_skip_verify 1/config_get tls_insecure_skip_verify $1 tls_insecure_skip_verify 0/' \
                package/migration/openlist/files/openlist.init
            selected+=(openlist luci-app-openlist luci-i18n-openlist-zh-cn)
            recipes+=(openlist luci-app-openlist)
            ;;
    esac
done

if [[ -n ${FIRMWARE_SUITE:-} ]]; then
    . "$UPSTREAM_CODE/hook.sh"
fi
printf '%s\n' '# CONFIG_ALL is not set' '# CONFIG_ALL_NONSHARED is not set' \
    '# CONFIG_ALL_KMODS is not set' CONFIG_USE_APK=y > .config
for name in "${selected[@]}"; do
    printf 'CONFIG_PACKAGE_%s=m\n' "$name" >> .config
done
printf '%s\n' CONFIG_PACKAGE_firewall4=y CONFIG_PACKAGE_libc=y CONFIG_PACKAGE_libgcc=y >> .config
make defconfig
export PATH="$sdk/staging_dir/host/bin:$PATH"
export HOST_OS=$(uname -s) HOST_ARCH=$(uname -m)
grep -qx CONFIG_USE_APK=y .config
grep -qx 'CONFIG_ARCH="x86_64"' .config
# A direct SDK recipe needs the target staging directory for its install stamp.
mkdir -p "$sdk/staging_dir/target-x86_64_musl/stamp"
for name in "${selected[@]}"; do
    if ! grep -Eq "^CONFIG_PACKAGE_${name}=[my]$" .config; then
        echo "SDK failed to select $name" >&2
        exit 1
    fi
done

jobs=$(nproc)
(( jobs <= 4 )) || jobs=4
if [[ " ${recipes[*]} " == *" openlist "* ]]; then
    # Stage the SDK toolchain's musl and libgcc dependency metadata for ELF checks.
    make -C "$sdk/package/feeds/base/toolchain" TOPDIR="$sdk" SDK=1 compile -j"$jobs" V=s
fi
if [[ ${NATIVE_NETDATA:-0} == 0 ]]; then make package/feeds/packages/netdata/compile -j"$jobs" V=s; fi
for name in "${recipes[@]}"; do
    # Target runtime dependencies come from the signed distribution indexes.
    # Build the selected recipe with the SDK cross toolchain and preserve its
    # dependency metadata for the ImageBuilder solver to enforce.
    make -C "$sdk/package/migration/$name" TOPDIR="$sdk" SDK=1 compile -j"$jobs" V=s
done
for name in "${selected[@]}"; do
    mapfile -t files < <(find bin/packages -type f -name "$name-[0-9]*.apk")
    if (( ${#files[@]} != 1 )); then
        echo "Expected exactly one SDK APK for $name, found ${#files[@]}" >&2
        exit 1
    fi
    if [[ -n ${FIRMWARE_SUITE:-} && $name == *adguardhome* ]]; then continue; fi
    cp "${files[0]}" "$output/"
done
