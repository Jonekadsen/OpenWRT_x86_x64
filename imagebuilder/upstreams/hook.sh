# Only sourced by a disposable copy of sdk-build.sh in the feed job.
./scripts/feeds install -p packages adguardhome
mkdir "$incoming/agh"
tar -xzf "$incoming/agh.tgz" -C "$incoming/agh" --strip-components=1
python3 "$UPSTREAM_CODE/adapt.py" "$incoming/agh" package/migration/luci-app-adguardhome
node --check package/migration/luci-app-adguardhome/htdocs/luci-static/resources/view/AdGuardHome/base.js
selected+=(luci-app-adguardhome luci-i18n-adguardhome-zh-cn)
recipes+=(luci-app-adguardhome)
sed -i 's|$(FAKEROOT) $(STAGING_DIR_HOST)/bin/apk mkpkg|$(FAKEROOT) python3 $(UPSTREAM_CODE)/pack.py $(STAGING_DIR_HOST)/bin/apk mkpkg|' include/package-pack.mk
grep -Fq 'pack.py' include/package-pack.mk
# No packaged replacement for a user's separately provisioned core.
oc=package/migration/luci-app-openclash/root
if [[ -z ${FIRMWARE_SUITE:-} ]]; then rm "$oc/etc/openclash/core/clash_meta"; fi
printf '%s\n' '#!/bin/sh' 'echo "Use APK to update OpenClash" >&2' 'exit 1' > "$oc/usr/share/openclash/openclash_update.sh"
python3 - <<'PYSDK'
from pathlib import Path
f=Path('package/migration/luci-app-lucky/root/usr/lib/lua/luci/lucky_core.lua')
s=f.read_text()
start=s.index('function M.install(work, token, stop, start, running)')
end=s.index('\nend',start)
f.write_text(s[:start]+'function M.install() error("Use APK for core updates")'+s[end:])
PYSDK
# A removal of the new package must not erase profiles or firewall state.
python3 - <<'PYOC'
from pathlib import Path
p=Path('package/migration/luci-app-openclash/Makefile')
s=p.read_text()
start=s.index('define Package/$(PKG_NAME)/postrm')
end=s.index('\nendef',start)
assert 'rm -rf /etc/openclash' in s[start:end]
p.write_text(s[:start]+'define Package/$(PKG_NAME)/postrm\n#!/bin/sh\n\texit 0'+s[end:])
PYOC
