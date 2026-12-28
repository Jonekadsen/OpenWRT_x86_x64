set -eu
A=$1
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
cd "$D"
mkdir keys db fs
touch repos
openssl ecparam -name prime256v1 -genkey -noout -out key
openssl pkey -in key -pubout -out keys/pub.pem
apk(){ "$A" --root "$D/db" --keys-dir "$D/keys" --repositories-file "$D/repos" --no-network "$@"; }
makepkg(){ "$A" mkpkg --sign-key key -I "name:$1" -I "version:$2" -I arch:noarch -I "depends:$3" -F fs -o "$1-$2.apk"; }
for v in 1 2; do
makepkg pve-core "$v" '!core'
makepkg pve-ui "$v" "pve-core=$v !ui"
makepkg pve-zh "$v" "pve-ui=$v"
makepkg pve-set "$v" "pve-core=$v pve-ui=$v pve-zh=$v"
apk add --usermode --initdb --no-scripts "$D"/pve-*-"$v".apk
test "$(grep -c '><' db/etc/apk/world)" = 4
apk add --no-scripts pve-core pve-ui pve-zh pve-set
apk del --no-scripts pve-core pve-ui pve-zh
test "$(cat db/etc/apk/world)" = pve-set
for n in core ui zh set; do apk list --installed | grep "^pve-$n-$v "; done
done
makepkg ui 99 ''
if apk add --no-scripts "$D/ui-99.apk"; then exit 1; fi
test "$(cat db/etc/apk/world)" = pve-set
apk list --installed | grep '^pve-ui-2 '
