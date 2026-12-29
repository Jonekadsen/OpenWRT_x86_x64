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
makepkg upstream-core "$v" '!core'
makepkg upstream-ui "$v" "upstream-core=$v !ui"
makepkg upstream-zh "$v" "upstream-ui=$v"
makepkg upstream-set "$v" "upstream-core=$v upstream-ui=$v upstream-zh=$v"
apk add --usermode --initdb --no-scripts "$D"/upstream-*-"$v".apk
test "$(grep -c '><' db/etc/apk/world)" = 4
apk add --no-scripts upstream-core upstream-ui upstream-zh upstream-set
apk del --no-scripts upstream-core upstream-ui upstream-zh
test "$(cat db/etc/apk/world)" = upstream-set
for n in core ui zh set; do apk list --installed | grep "^upstream-$n-$v "; done
done
makepkg ui 99 ''
if apk add --no-scripts "$D/ui-99.apk"; then exit 1; fi
test "$(cat db/etc/apk/world)" = upstream-set
apk list --installed | grep '^upstream-ui-2 '
