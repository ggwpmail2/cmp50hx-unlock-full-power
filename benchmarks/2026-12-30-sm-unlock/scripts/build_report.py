import csv, json, os
from statistics import mean
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A, B = R + "/data/56sm/", R + "/data/66-68sm/"
load = lambda p: [json.loads(l) for l in open(p)]
def llm(key, name, eng):
    a, b = load(A + key + ".jsonl"), load(B + key + ".jsonl")
    lab = {"short": "короткий", "ctx2050": "2,4k", "ctx14000": "16k" if key in ("qwen4", "swiftnext") else "15k", "ctx45000": "51k"}
    val = lambda s, n, k: [r[k] for r in s if r["name"] == n]
    return {"name": name, "eng": eng, "rows": [{"n": lab[n], "pp": [val(a, n, "pp"), val(b, n, "pp")], "tg": [val(a, n, "tg"), val(b, n, "tg")]}
            for n in dict.fromkeys(r["name"] for r in b) if n != "warm"]}
ma, mb = load(A + "micro.jsonl"), load(B + "micro.jsonl")
gpu = lambda k: [[[r[f"cuda:{g}"][k] for r in s] for s in (ma, mb)] for g in (0, 1)]
sec = lambda s: sum(float(x) * m for x, m in zip(s.split(":"), (3600, 60, 1)))
def clk(d, f, key, g):
    ev = [(sec(l.split()[0]), l.split(None, 1)[1].strip()) for l in open(d + "suite.log")]
    t0 = max(t for t, n in ev if n.startswith(key + " ready=1"))
    t1 = min(t for t, n in ev if t > t0 and (n.startswith("start") or n == "done"))
    v = []
    for r in csv.reader(open(d + f)):
        try:
            t = sec(r[0].split()[1])
            if t0 <= t < t1 and int(r[1]) == g and int(r[6]) >= 80:
                v.append((float(r[2]), float(r[3]), int(r[4]), int(r[5].strip(), 16) & 4))
        except (ValueError, IndexError):
            pass
    if len(v) < 3:
        return None
    return {"mhz": round(mean(x[2] for x in v)), "w": round(mean(x[1] for x in v)), "t": round(max(x[0] for x in v)), "cap": round(100 * sum(x[3] > 0 for x in v) / len(v))}
clocks = []
for key, name, f in (("qwen4", "Qwen4", "gpu.strata.csv"), ("swiftnext", "Swift Next", "gpu.strata.csv"), ("musetp", "Muse TP2", "gpu.muse.csv"), ("musepp", "Muse PP2", "gpu.muse.csv")):
    for g in (0, 1):
        a, b = clk(A, "gpu.csv", key, g), clk(B, f, key, g)
        if a and b:
            clocks.append({"m": name, "g": g, "a": a, "b": b})
data = {"llm": [llm("qwen4", "Qwen4-35B-A3B Compact", "Strata"), llm("swiftnext", "Swift 1.5 Flash-Next IQ3_S", "Strata"),
                llm("musetp", "Muse Glimmer 30B INT4, TP2", "vLLM"), llm("musepp", "Muse Glimmer 30B INT4, PP2", "vLLM")],
        "micro": {"fp32": gpu("fp32_tflops"), "fp16": gpu("fp16_tflops"), "vram": gpu("vram_copy_gbs"), "h2d": gpu("h2d_gbs"), "d2h": gpu("d2h_gbs"),
                  "p2p": [[r["p2p_01_gbs"] for r in s] for s in (ma, mb)]}, "clk": clocks}
ttft = lambda d, m, n: [r["ttft"] for r in load(d + m + ".jsonl") if r["name"] == n]
data["wait"] = [{"n": l, "v": [ttft(A, m, n), ttft(B, m, n)]} for m, n, l in (("qwen4", "ctx45000", "51k"), ("swiftnext", "ctx45000", "51k"), ("musetp", "ctx14000", "15k"), ("musepp", "ctx14000", "15k"))]
h = open(R + "/scripts/template.html").read().replace("/*FONTS*/", open(R + "/scripts/fonts.css").read()).replace("/*DATA*/", json.dumps(data, ensure_ascii=False))
open(R + "/index.html", "w").write(h)
print(json.dumps(clocks, ensure_ascii=False))
