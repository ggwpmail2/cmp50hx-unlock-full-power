#!/bin/bash
set -euo pipefail
commit=c44d8659b1aa404f6bffd62331263e2378051c54
here=$(cd "$(dirname "$0")" && pwd)
d=${1:-/root/cmp50-gen3-v1}
mkdir -p "$d"/{bin,backup,logs,modules}
[[ -d $d/repo/.git ]] || git clone https://github.com/xrip/cmp50hx-unlock "$d/repo"
git -C "$d/repo" checkout -q "$commit"
CMP_UNLOCK_ARTIFACT_DIR="$d/modules" bash "$d/repo/build.sh" > "$d/logs/build.log" 2>&1
gcc -O2 -Wall -o "$d/bin/cmp50hx-rm-pcie" "$d/repo/linux-gen3/cmp50hx-rm-pcie.c"
gcc -O2 -Wall -o "$d/bin/cmp-governor" "$d/repo/idle-governor/cmp-governor.c" -ldl
install -m 0755 "$d/repo/linux-gen3/cmp50hx-gen3-train" "$d/bin/cmp50hx-gen3-train"
install -m 0755 "$d/repo/cmp50hx/cmp50hx-gen2.sh" "$d/bin/cmp50hx-gen3"
install -m 0755 "$here"/{switch,check,boot-train}.sh "$d/"
install -m 0644 "$here"/{bw.py,integrity.py,modules.sha256,cmp50hx-unlock.conf,cmp50hx-gen3.service,cmp-idle-governor.service} "$d/"
echo "built in $d"
