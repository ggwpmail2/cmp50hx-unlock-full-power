#!/bin/bash
# Disk only. No driver unloading, services, firmware variables or initramfs.
set -euo pipefail
d=/root/cmp50-efi-native-v1
cd "$d"
k=7.0.14-25-pve
dst=/lib/modules/$k/updates
[[ $(uname -r) == "$k" && $(hostname -s) == pve ]]
case "$1" in
    install) from=/root/no01-modules; old=no01; to="$d/modules"; new=modules ;;
    rollback) from="$d/modules"; old=modules; to=/root/no01-modules; new=no01 ;;
    *) exit 2 ;;
esac
(cd "$from" && sha256sum -c "$d/$old.sha256")
(cd "$to" && sha256sum -c "$d/$new.sha256")
(cd "$dst" && sha256sum -c "$d/$old.sha256")
mods=(nvidia-drm nvidia-modeset nvidia-peermem nvidia-uvm nvidia)
if [[ ${2-} == --check ]]; then exit 0; fi
staging=$(mktemp -d "$dst/.cmp50-stage.XXXXXXXX")
trap 'rm -f -- "$staging"/*.tmp; rmdir "$staging"' EXIT
for m in "${mods[@]}"; do
    install -m 0644 "$to/$m.ko" "$staging/$m.tmp"
    cmp "$to/$m.ko" "$staging/$m.tmp"
done
restore() {
    trap - ERR
    echo "Install failed, restoring $old" >&2
    for m in "${mods[@]}"; do
        install -m 0644 "$from/$m.ko" "$staging/$m.tmp"
        mv -f "$staging/$m.tmp" "$dst/$m.ko"
    done
    depmod -a "$k"
    exit 1
}
trap restore ERR
for m in "${mods[@]}"; do mv -f "$staging/$m.tmp" "$dst/$m.ko"; done
depmod -a "$k"
(cd "$dst" && sha256sum -c "$d/$new.sha256")
for m in "${mods[@]}"; do
    path=$(modinfo -k "$k" -n "$m")
    echo "$path"
    test "$path" -ef "$dst/$m.ko"
done
trap - ERR
echo "Verified $new on disk"
