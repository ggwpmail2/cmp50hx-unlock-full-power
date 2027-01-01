#!/bin/bash
sed 's#/root/cmp50-efi-native-v1/modules.sha256#/root/cmp50-gen3-v1/modules.sha256#; s#^cd "$(dirname "$0")"#cd /root/cmp50-gen3-v1#' /root/cmp50-efi-native-v1/check.sh | bash
for g in 0000:03:00.0 0000:04:00.0; do
    u=$(basename "$(dirname "$(readlink -f /sys/bus/pci/devices/$g)")")
    for b in $g $u; do echo "$b $(cat /sys/bus/pci/devices/$b/current_link_speed) x$(cat /sys/bus/pci/devices/$b/current_link_width) max $(cat /sys/bus/pci/devices/$b/max_link_speed)"; done
done
cat /sys/module/nvidia/parameters/cmp50_p{cie_gen3,reunlocked_handoff}
journalctl -b -u cmp50hx-gen3 --no-pager -n 40
dmesg | grep -E 'CMP50_EXTERNAL|CMP50_GEN3|Xid|AER' | tail -40
