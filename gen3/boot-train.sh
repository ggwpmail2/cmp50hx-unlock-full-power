#!/bin/bash
set -uo pipefail
/usr/local/sbin/cmp50hx-gen3-train
rc=$?
systemctl stop cmp-idle-governor.service
exit "$rc"
