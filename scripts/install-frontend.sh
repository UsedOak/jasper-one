#!/bin/bash
# Publish only the current Vite build. Retain the previous tree outside WhiteNoise's root.
set -euo pipefail
target=${1:?Supply the frontend installation directory}
source_dir=frontend/dist
[[ -d $target && ! -L $target && ! -L $target/dist ]]
[[ ! -e $target/dist || -d $target/dist ]]
[[ -s $source_dir/index.html && -d $source_dir/assets ]]
unexpected=$(find "$source_dir" ! -type d ! -type f -print -quit)
[[ -z $unexpected ]]
stage=$(mktemp -d "$target/.release.XXXXXXXX")
cp -R "$source_dir" "$stage/dist"
chmod -R u=rwX,go=rX "$stage/dist"
diff -qr "$source_dir" "$stage/dist"
if [[ -d $target/dist ]]; then
    mv -T --exchange "$stage/dist" "$target/dist"
    echo "Previous frontend retained in $stage/dist"
else
    mv -T "$stage/dist" "$target/dist"
    rmdir "$stage"
fi
