#!/bin/bash
set -euo pipefail
while systemctl is-active -q bench50-suite; do sleep 3; done
export PATH=/root/.local/bin:/root/.cargo/bin:/usr/local/cuda-12.4/bin:/usr/local/bin:/usr/bin:/bin
export CARGO_HOME=/root/.cargo RUSTUP_HOME=/root/.rustup CUDA_HOME=/usr/local/cuda-12.4 CUDAHOSTCXX=/usr/bin/g++-13 CC=/usr/bin/gcc-13 CXX=/usr/bin/g++-13
export TORCH_CUDA_ARCH_LIST="7.5" MAX_JOBS=16 SETUPTOOLS_SCM_PRETEND_VERSION=0.32.0 VLLM_RS_BUILD_VERSION=0.32.0
export NVCC_PREPEND_FLAGS="-Xcompiler=-include,/usr/local/cuda-12.4/glibc_c23_math_compat.h"
S=/root/dev/pascal-vllm; D=/root/bench50/vllm-src
[ -e "$D" ] && { echo "$D exists"; exit 1; }
mkdir -p $D
tar -C $S --exclude=./.venv --exclude=./build --exclude='./.deps/*-subbuild' --exclude='./.deps/*-build' -cf - . | tar -C $D -xf -
cd $D
export CMAKE_ARGS="-DFETCHCONTENT_FULLY_DISCONNECTED=ON"
source $S/.venv/bin/activate
uv pip install --no-build-isolation --no-deps --target /root/bench50/vllm75 . > /root/bench50/vllm75.log 2>&1 || { tail -30 /root/bench50/vllm75.log | cut -c1-400; exit 1; }
for f in /root/bench50/vllm75/vllm/*.so; do echo "$f $(/usr/local/cuda-12.9/bin/cuobjdump --list-elf $f 2>/dev/null | grep -oE 'sm_[0-9]+' | sort | uniq -c | tr '\n' ' ')"; done
echo BUILD_OK
