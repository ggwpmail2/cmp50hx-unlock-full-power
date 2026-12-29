#!/bin/bash
cd /root/bench50
L=$1; shift
R=/root/bench50/$L; mkdir -p $R
export CUDA_CACHE_MAXSIZE=4294967296 CUDA_DEVICE_ORDER=PCI_BUS_ID
nvidia-smi --query-gpu=timestamp,index,temperature.gpu,power.draw,clocks.sm,clocks_throttle_reasons.active,utilization.gpu,memory.used --format=csv,noheader,nounits -l 2 > $R/gpu.csv &
SMI=$!
trap 'kill $SMI; systemctl stop bench50-srv 2>/dev/null' EXIT
log(){ echo "$(date +%T) $*" | tee -a $R/suite.log; }
idle(){ for _ in $(seq 60); do [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | sort -n | tail -1)" -lt 500 ] && return; sleep 1; done; }
llm(){
  name=$1 port=$2 model=$3 sizes=$4; shift 4
  log "start $name"
  systemctl reset-failed bench50-srv 2>/dev/null
  systemd-run -q --unit=bench50-srv -p StandardOutput=append:$R/$name.server.log -p StandardError=append:$R/$name.server.log -E HOME=/root -E CUDA_CACHE_MAXSIZE=4294967296 -E CUDA_DEVICE_ORDER=PCI_BUS_ID -E PORT=$port "$@"
  t=$SECONDS; ok=
  while [ $((SECONDS-t)) -lt 1200 ]; do
    systemctl is-active -q bench50-srv || break
    curl -sf -m 3 -H "Authorization: Bearer x" http://127.0.0.1:$port/v1/models >/dev/null && { ok=1; break; }
    sleep 2
  done
  log "$name ready=${ok:-0} after $((SECONDS-t))s"
  if [ -n "$ok" ]; then for r in 1 2; do python3 llm.py $port $model $r $sizes | tee -a $R/$name.jsonl; done; else tail -25 $R/$name.server.log; fi
  systemctl stop bench50-srv 2>/dev/null; idle
}
for t in "$@"; do case $t in
 micro) for r in 1 2; do /root/dev/pascal-vllm/.venv/bin/python micro.py 2>>$R/micro.err | tee -a $R/micro.jsonl; done; tail -5 $R/micro.err;;
 qwen4) llm qwen4 18085 qwen4-35b-a3b-compact 2050,14000,45000 -E CONFIG=/root/bench50/qwen4-sm75.json -p WorkingDirectory=/root/dev/Strata-v0242 /root/llm/lab/run-swift-next.sh;;
 swiftnext) llm swiftnext 18095 swift-1.5-flash-next-iq3_s 2050,14000,45000 -E CONFIG=/root/bench50/swift-sm75.json /root/llm/lab/run-swift-next.sh;;
 musetp) llm musetp 18093 muse-glimmer 2050,14000 -E PYTHONPATH=/root/bench50/vllm75 /root/llm/lab/run-muse.sh tp;;
 musepp) llm musepp 18093 muse-glimmer 2050,14000 -E PYTHONPATH=/root/bench50/vllm75 /root/llm/lab/run-muse.sh pp;;
esac; done
log done
