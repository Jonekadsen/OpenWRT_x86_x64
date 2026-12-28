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
for v in 1 2; do
"$A" mkpkg --sign-key key -I name:pve-example -I version:$v -I arch:noarch -F fs -o pve-example-$v.apk
apk add --usermode --initdb --no-scripts "$D/pve-example-$v.apk"
grep -q "^pve-example><" db/etc/apk/world
apk add --no-scripts pve-example
grep -x pve-example db/etc/apk/world
apk list --installed | grep "^pve-example-$v "
done
