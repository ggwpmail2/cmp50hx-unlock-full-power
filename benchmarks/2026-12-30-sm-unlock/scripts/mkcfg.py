import json
def mk(src, exe, out, split, log):
    c = json.load(open(src))
    c["exe"] = exe
    c["cwd"] = "/root/dev/Strata-v0242"
    c["env"] = {k: v for k, v in c["env"].items() if k.startswith("STRATA_PREFILL_CPU_SHARE")}
    c["layer_split"] = split
    c["log"] = log
    json.dump(c, open(out, "w"), indent=1)
B = "/root/bench50/"
mk("/root/dev/Strata-sm61-turbo/strata-qwen4-compact-2gpu-128k-p8192-turbo.json", B + "build-q4geo-sm75/strata", B + "qwen4-sm75.json", "3", B + "qwen4-engine.log")
mk("/root/qwen38/swift-131k.json", B + "build-flash-sm75/strata", B + "swift-sm75.json", "25", B + "swift-engine.log")
