#!/bin/bash
# Run as root on pve after the operator's test boot.
set -uo pipefail
cd "$(dirname "$0")"
rc=0
k=7.0.14-25-pve
[[ $(uname -r) == "$k" ]] || { uname -r; exit 2; }
printf 'Boot ID %s\n' "$(cat /proc/sys/kernel/random/boot_id)"
if [[ -d /sys/firmware/efi/efivars ]]; then
    current=$(od -An -j4 -N2 -tx2 /sys/firmware/efi/efivars/BootCurrent-* | tr -d '[:space:]')
    echo "BootCurrent $current"
    [[ $current == 0003 ]] || rc=1
else
    echo "BootCurrent unavailable"
    rc=1
fi
(cd "/lib/modules/$k/updates" && sha256sum -c /root/cmp50-efi-native-v1/modules.sha256) || rc=1
nvidia-smi --query-gpu=pci.bus_id,name,driver_version,pcie.link.gen.current,pcie.link.gen.max --format=csv || rc=1
for f in modules/*.ko; do
    m=$(basename "$f" .ko); m=$(echo "$m" | tr '-' '_')
    note=/sys/module/$m/notes/.note.gnu.build-id
    if [[ ! -r $note ]]; then
        echo "$m not loaded"
        if [[ $m == nvidia ]]; then rc=1; fi
        continue
    fi
    id=$(readelf -n "$f" | awk '/Build ID:/{print $3}')
    live=$(tail -c 20 "$note" | od -An -tx1 | tr -d ' \n')
    echo "$m build_id=$live expected=$id"
    [[ -n $id && $live == "$id" ]] || rc=1
done
python3 - <<'PY' || rc=1
import ctypes as c
cuda=c.CDLL('libcuda.so.1')
def call(name,*args):
    status=getattr(cuda,name)(*args)
    if status: raise SystemExit(f'{name} error {status}')
def get(name,*args):
    v=c.c_int()
    call(name,c.byref(v),*args)
    return v.value
call('cuInit',0)
n=get('cuDeviceGetCount')
print('CUDA devices',n)
dev=[get('cuDeviceGet',i) for i in range(n)]
sms={}
for d in dev:
    b=c.create_string_buffer(32)
    call('cuDeviceGetPCIBusId',b,len(b),d)
    sm=get('cuDeviceGetAttribute',16,d)
    print(b.value.decode(),'SM',sm)
    sms[b.value.decode().lower()]=sm
ok=n==2 and sms=={'0000:03:00.0':66,'0000:04:00.0':68}
for a in dev:
    for b in dev:
        if a==b: continue
        p=get('cuDeviceCanAccessPeer',a,b)
        print(f'P2P {a}->{b} = {p}')
        ok &= p==1
raise SystemExit(0 if ok else 1)
PY
for bus in 0000:03:00.0 0000:04:00.0; do
    out=$(LC_ALL=C lspci -D -vv -s "$bus") || rc=1
    echo "$bus"
    grep -E 'LnkCap:|LnkSta:|Region 1:|BAR 1:' <<< "$out"
    grep -Eq 'LnkSta:.*Speed 5(\.0)?GT/s, Width x16' <<< "$out" || rc=1
    grep -Eq 'Region 1:.*size=32G' <<< "$out" || rc=1
done
log=$(journalctl -k -b -o cat --no-pager | grep -E 'CMP50_(STOCKFLOW_|GSP_READY_|GEN2:|REBAR)|SIGNED_EXACT_STATE_MISMATCH|POST_FWSEC_COMMIT_FAIL|RmInitAdapter|NVRM: Xid' || true)
tail -60 <<< "$log"
for gpu in GPU0 GPU1; do
    grep -Eq "$gpu .*CMP50_STOCKFLOW_EFI_V1: .*preos_hint=1" <<< "$log" || rc=1
    grep -Eq "$gpu .*CMP50_GSP_READY_EFI_V1: CAP=00453d02" <<< "$log" || rc=1
done
if grep -Eq 'SIGNED_EXACT_STATE_MISMATCH|POST_FWSEC_COMMIT_FAIL|RmInitAdapter failed|NVRM: Xid' <<< "$log"; then rc=1; fi
journalctl -b -u cmp50hx-gen2.service -n 10 -o cat --no-pager
echo "Check exit=$rc"
exit "$rc"
