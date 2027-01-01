import csv, json, os
from statistics import mean
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A, B, C, P = (R + "/data/" + x + "/" for x in ("56sm", "66-68sm", "66-68sm-oc215", "66-68sm-oc225"))
load = lambda p: [json.loads(l) for l in open(p)]
def llm(key, name, eng):
    S = [load(d + key + ".jsonl") for d in (A, B, C)]
    lab = {"short": "короткий", "ctx2050": "2,4k", "ctx14000": "16k" if key in ("qwen4", "swiftnext") else "15k", "ctx45000": "51k"}
    val = lambda s, n, k: [r[k] for r in s if r["name"] == n]
    return {"name": name, "eng": eng, "rows": [{"n": lab[n], "pp": [val(s, n, "pp") for s in S], "tg": [val(s, n, "tg") for s in S]}
            for n in dict.fromkeys(r["name"] for r in S[0]) if n != "warm"]}
mm = [load(d + "micro.jsonl") for d in (A, B, C)]
gpu = lambda k: [[[r[f"cuda:{g}"][k] for r in s] for s in mm] for g in (0, 1)]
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
        a, b, c, p = clk(A, "gpu.csv", key, g), clk(B, f, key, g), clk(C, "gpu.csv", key, g), clk(P, "gpu.csv", key, g)
        if a and b and c:
            clocks.append({"m": name, "g": g, "a": a, "b": b, "c": c, "p": p})
data = {"llm": [llm("qwen4", "Qwen4-35B-A3B Compact", "Strata"), llm("swiftnext", "Swift 1.5 Flash-Next IQ3_S", "Strata"),
                llm("musetp", "Muse Glimmer 30B INT4, TP2", "vLLM"), llm("musepp", "Muse Glimmer 30B INT4, PP2", "vLLM")],
        "micro": {"fp32": gpu("fp32_tflops"), "fp16": gpu("fp16_tflops"), "vram": gpu("vram_copy_gbs"), "h2d": gpu("h2d_gbs"), "d2h": gpu("d2h_gbs"),
                  "p2p": [[r["p2p_01_gbs"] for r in s] for s in mm]}, "clk": clocks}
ttft = lambda d, m, n: [r["ttft"] for r in load(d + m + ".jsonl") if r["name"] == n]
data["wait"] = [{"n": l, "v": [ttft(d, m, n) for d in (A, B, C)]} for m, n, l in (("qwen4", "ctx45000", "51k"), ("swiftnext", "ctx45000", "51k"), ("musetp", "ctx14000", "15k"), ("musepp", "ctx14000", "15k"))]
avg = lambda d, m, n, k: mean(r[k] for r in load(d + m + ".jsonl") if r["name"] == n)
pairs = [(m, r["name"], k) for m in ("qwen4", "swiftnext", "musetp", "musepp") for r in load(C + m + ".jsonl") if r["run"] == 1 and r["name"] != "warm" for k in ("pp", "tg") if (k, r["name"]) != ("pp", "short")]
data["p225"] = round(-100 * mean(avg(C, m, n, k) / avg(P, m, n, k) - 1 for m, n, k in pairs), 1)
data["g3"] = json.load(open(R + "/data/pcie3.json"))
g3 = data["g3"]
def path(key, size, g):
    step = lambda n, k: [avg(d, key, n, k) for d in (A, B, C)]
    grow = lambda s, m: [round(100 * x / s[0], 1) for x in s + [s[2] * m]]
    read = mean(n / o for o, n in g3["short_prompts"][g])
    write = next(x["prose"][1] / x["prose"][0] for x in g3["gain"] if x["m"].startswith({"muse": "Muse Glimmer на двух", "qwen4": "Qwen4"}[g]))
    return grow(step(size, "pp"), read), grow(step("short", "tg"), write)
bus = lambda k: [round(mean(r[f"cuda:{g}"][k + "_gbs"] for r in s for g in (0, 1)), 2) for s in mm] + [round(mean(g3["bus"][k][1]), 2)]
m, q = path("musetp", "ctx14000", "muse"), path("qwen4", "ctx14000", "qwen4")
data["path"] = [{"t": "Шина: в карту", "s": "измерено, ГБ/с", "v": bus("h2d")}, {"t": "Шина: из карты", "s": "измерено, ГБ/с", "v": bus("d2h")},
                {"t": "Muse читает промпт", "s": "две карты, 15k токенов", "v": m[0], "e": 1}, {"t": "Muse пишет ответ", "s": "две карты, обычный текст", "v": m[1], "e": 1},
                {"t": "Qwen4 читает промпт", "s": "две карты, 16k токенов", "v": q[0], "e": 1}, {"t": "Qwen4 пишет ответ", "s": "две карты, обычный текст", "v": q[1], "e": 1}]
print(json.dumps(data["path"], ensure_ascii=False))
h = open(R + "/scripts/template.html").read().replace("/*FONTS*/", open(R + "/scripts/fonts.css").read()).replace("/*DATA*/", json.dumps(data, ensure_ascii=False))
open(R + "/index.html", "w").write(h)
print(json.dumps(clocks, ensure_ascii=False))
