#!/bin/bash
set -euo pipefail
d=/root/cmp50-gen3-v1
old=/root/cmp50-efi-native-v1/modules
k=7.0.14-25-pve
dst=/lib/modules/$k/updates
conf=/etc/modprobe.d/cmp50hx-unlock.conf
mods=(nvidia-drm nvidia-modeset nvidia-peermem nvidia-uvm nvidia)
[[ $(uname -r) == "$k" && $(hostname -s) == pve ]]
same() { for m in "${mods[@]}"; do cmp "$1/$m.ko" "$dst/$m.ko" || return 1; done; }
put() {
    for m in "${mods[@]}"; do
        install -m 0644 "$1/$m.ko" "$dst/$m.ko.new"
        cmp "$1/$m.ko" "$dst/$m.ko.new"
    done
    for m in "${mods[@]}"; do mv -f "$dst/$m.ko.new" "$dst/$m.ko"; done
    depmod -a "$k"
    same "$1"
}
rollback() {
    systemctl disable cmp50hx-gen3.service 2>/dev/null || true
    put "$old"
    install -m 0644 "$d/backup/cmp50hx-unlock.conf" "$conf"
    systemctl enable cmp50hx-gen2.service
    systemctl daemon-reload
    sync
}
(cd "$d/modules" && sha256sum --quiet -c checksums.sha256)
(cd "$old" && sha256sum --quiet -c /root/cmp50-efi-native-v1/modules.sha256)
case "${1-}" in
    check)
        same "$old" && echo "active: gen2 efi-native"
        cmp "$conf" "$d/backup/cmp50hx-unlock.conf" && echo "backup ok"
        for f in bin/cmp-governor bin/cmp50hx-rm-pcie bin/cmp50hx-gen3 bin/cmp50hx-gen3-train boot-train.sh; do test -x "$d/$f"; done
        echo READY ;;
    install)
        same "$old"
        cmp "$conf" "$d/backup/cmp50hx-unlock.conf"
        trap 'echo "failed, rolling back" >&2; trap - ERR; rollback; exit 1' ERR
        for b in cmp50hx-rm-pcie cmp50hx-gen3 cmp50hx-gen3-train; do install -m 0755 "$d/bin/$b" /usr/local/sbin/$b; done
        install -m 0644 "$d/cmp50hx-gen3.service" "$d/cmp-idle-governor.service" /etc/systemd/system/
        systemctl daemon-reload
        put "$d/modules"
        install -m 0644 "$d/cmp50hx-unlock.conf" "$conf"
        systemctl disable cmp50hx-gen2.service
        systemctl enable cmp50hx-gen3.service
        sync
        trap - ERR
        echo "INSTALLED, active after reboot" ;;
    rollback) rollback; echo "ROLLED BACK, active after reboot" ;;
    *) echo "usage: switch.sh check|install|rollback" >&2; exit 2 ;;
esac
