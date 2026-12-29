#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
test "$(cat logs/make.exit)" = 0
python3 verify-source.py
for m in nvidia nvidia-drm nvidia-modeset nvidia-uvm nvidia-peermem; do
    f=src/kernel-open/$m.ko
    v=$(modinfo -F version "$f")
    vermagic=$(modinfo -F vermagic "$f")
    echo "$m $v $vermagic"
    [[ $v == 610.43.03 && $vermagic == '7.0.14-25-pve '* && $vermagic == "$(modinfo -F vermagic "/root/no01-modules/$m.ko")" ]]
    install -m 0644 "$f" modules/
done
for s in CMP50_STOCKFLOW_EFI_V1 CMP50_GSP_READY_EFI_V1 CMP50_REBAR CMP50_GEN2 CMP50_PCIE_DIAG_V1 P2P; do
    grep -aq "$s" modules/nvidia.ko && echo "$s present" || exit 1
done
if grep -aEq 'SIGNED_EXACT_STATE_MISMATCH|POST_FWSEC_COMMIT_FAIL|kgspCmp50ReplaceSignature|CMP50_COMPUTE_UNLOCK' modules/nvidia.ko; then exit 1; fi
nm modules/nvidia.ko > logs/nm.txt
grep -E ' (nv_cmp50hx_early_gen2_retrain|s_cmp50ApplyGen2Policy|kbusCreateP2PMappingForBar1P2P_GH100|_kp2pCapsGetStatusOverPcieBar1)([.]|$)' logs/nm.txt
for s in nv_cmp50hx_early_gen2_retrain s_cmp50ApplyGen2Policy kbusCreateP2PMappingForBar1P2P_GH100; do grep -q "$s" logs/nm.txt; done
grep -q 'pKernelBif->p2pOverride = 0x11' src/src/nvidia/src/kernel/gpu/bif/kernel_bif.c
grep -q 'data = 56U' src/src/nvidia/src/kernel/gpu/gr/kernel_graphics.c
modinfo -p modules/nvidia.ko | grep cmp50
readelf -n modules/nvidia.ko | grep 'Build ID'
(cd modules && sha256sum *.ko) > modules.sha256
cat modules.sha256
