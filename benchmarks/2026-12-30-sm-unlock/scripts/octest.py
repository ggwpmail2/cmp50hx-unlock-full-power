import json, os, subprocess, sys, threading, time
import torch
g, mode, scale = int(sys.argv[1]), sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
d = torch.device(f"cuda:{g}")
ref_path = f"/root/oc50/ref{g}.pt"
samples, phase = [], ["init"]
mon = subprocess.Popen(["nvidia-smi", "-i", str(g), "--query-gpu=clocks.sm,clocks.mem,power.draw,temperature.gpu", "--format=csv,noheader,nounits", "-lms", "250"], stdout=subprocess.PIPE, text=True)
def rd():
    for l in mon.stdout:
        try: samples.append((phase[0], *[float(x) for x in l.split(",")]))
        except ValueError: pass
threading.Thread(target=rd, daemon=True).start()
gen = torch.Generator().manual_seed(7)
n = 6144
a = torch.randn(n, n, generator=gen); b = torch.randn(n, n, generator=gen)
A = {"fp16": (a.half().to(d) * 0.05, b.half().to(d) * 0.05), "fp32": (a.to(d), b.to(d))}
sm = 1536
S = {"small16": (A["fp16"][0][:sm, :sm].contiguous(), A["fp16"][1][:sm, :sm].contiguous())}
refs = {} if mode == "ref" else torch.load(ref_path, map_location=d)
out = {"gpu": g, "bad": {}}
def loop(name, x, y, sec):
    if mode == "ref": refs[name] = torch.mm(x, y).clone()
    c = torch.empty_like(refs[name]); bad = torch.zeros((), dtype=torch.long, device=d)
    phase[0] = name; torch.cuda.synchronize(d); t = time.time(); k = 0
    while time.time() - t < sec:
        for _ in range(8):
            torch.mm(x, y, out=c); bad += (c != refs[name]).sum(); k += 1
        torch.cuda.synchronize(d)
    out[name] = round(k * 2 * x.shape[0] ** 3 / (time.time() - t) / 1e12, 2); out["bad"][name] = int(bad)
loop("fp16", *A["fp16"], 7 * scale)
loop("fp32", *A["fp32"], 4 * scale)
loop("small16", *S["small16"], 4 * scale)
phase[0] = "sparse"; bad = 0; t = time.time()
while time.time() - t < 3 * scale:
    bad += int((torch.mm(*S["small16"]) != refs["small16"]).sum()); time.sleep(0.03)
out["bad"]["sparse"] = bad
del A
m = 1 << 30
x = torch.randint(-2**62, 2**62, (m // 8,), device=d, generator=torch.Generator(d).manual_seed(3))
buf = [torch.empty_like(x) for _ in range(6)]
phase[0] = "vram"; bad = torch.zeros((), dtype=torch.long, device=d); t = time.time(); k = 0; src = x; cp = 0
while time.time() - t < 6 * scale:
    torch.cuda.synchronize(d); t1 = time.time()
    for y in buf: y.copy_(src); src = y
    torch.cuda.synchronize(d); cp += time.time() - t1; k += len(buf)
    for y in buf: bad += (y != x).sum()
    src = x
out["vram"] = round(2 * k * m / cp / 1e9, 1); out["bad"]["vram"] = int(bad)
if mode == "ref": torch.save(refs, ref_path)
mon.terminate()
for p in ("fp16", "fp32", "small16", "vram"):
    s = [r for r in samples if r[0] == p][2:]
    if s: out[p + "_mhz"] = round(sum(r[1] for r in s) / len(s)); out[p + "_w"] = round(sum(r[3] for r in s) / len(s)); out["mem_mhz"] = s[-1][2]
out["temp"] = max(r[4] for r in samples); out["max_mhz"] = max(r[1] for r in samples)
print(json.dumps(out), flush=True)
