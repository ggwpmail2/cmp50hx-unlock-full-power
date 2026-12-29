#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c inputs.sha256 > logs/inputs.log
cd src
trap 'echo $? > ../logs/make.exit' EXIT
nice -n 10 make modules -j"$(nproc)" KERNEL_UNAME=7.0.14-25-pve > ../logs/make.log 2>&1
