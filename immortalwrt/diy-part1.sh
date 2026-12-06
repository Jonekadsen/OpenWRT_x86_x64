#!/bin/bash

# Merge_package
function merge_package(){
    repo=`echo $1 | rev | cut -d'/' -f 1 | rev`
    pkg=`echo $2 | rev | cut -d'/' -f 1 | rev`
    # find package/ -follow -name $pkg -not -path "package/openwrt-packages/*" | xargs -rt rm -rf
    git clone --depth=1 --single-branch $1
    [ -d package/openwrt-packages ] || mkdir -p package/openwrt-packages
    mv $2 package/openwrt-packages/
    rm -rf $repo
}

rm -rf feeds/luci/applications/luci-app-passwall
rm -rf feeds/luci/applications/luci-app-passwall2
rm -rf feeds/luci/themes/luci-theme-argon
rm -rf feeds/luci/applications/luci-app-argon-config

# Clone community packages to package/community
mkdir package/community
pushd package/community
git clone --depth=1 https://github.com/fw876/helloworld
# 不再编 passwall / passwall2：它们的 INCLUDE_Shadowsocks_Rust_* 会 select 出 rust 工具链，
# 而 rust/host 单编就要 4 小时，直接把 6 小时上限撑爆。用户只需要 openclash + ssr-plus。
git clone --depth=1 https://github.com/nikkinikki-org/OpenWrt-nikki
git clone --depth=1 https://github.com/DHDAXCW/dhdaxcw-app
git clone --depth=1 https://github.com/jerrykuku/luci-theme-argon
git clone --depth=1 https://github.com/jerrykuku/luci-app-argon-config
git clone --depth=1 https://github.com/DHDAXCW/istore
git clone --depth=1 https://github.com/Siriling/5G-Modem-Support && rm -rf 5G-Modem-Support/rooter
git clone --depth=1 https://github.com/gdy666/luci-app-lucky
popd

# add luci-app-mosdns
# 25.12 用 apk，文件所有权严格：feeds 里的 mosdns 5.3.3 与本仓克隆的 sbwml mosdns(5.3.3)
# 都会装 etc/init.d/mosdns，装包时报 trying to overwrite -> 直接删掉 feeds 版，只留 sbwml 版
rm -rf feeds/packages/net/v2ray-geodata
rm -rf feeds/packages/net/mosdns
git clone https://github.com/sbwml/luci-app-mosdns -b v5 package/mosdns
git clone https://github.com/sbwml/v2ray-geodata package/v2ray-geodata


# 默认界面语言设为简体中文（不覆盖用户已设置的值）
mkdir -p package/base-files/files/etc/uci-defaults
cat > package/base-files/files/etc/uci-defaults/99-luci-lang <<'UCIEOF'
#!/bin/sh
[ -n "$(uci -q get luci.main.lang)" ] || {
    uci -q set luci.main.lang='zh_cn'
    uci -q commit luci
}
exit 0
UCIEOF
chmod +x package/base-files/files/etc/uci-defaults/99-luci-lang
