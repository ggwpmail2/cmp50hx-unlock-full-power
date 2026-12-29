import json, sys, time, torch
out = {}
def rate(fn, sync, secs=3):
    for _ in range(3):
        fn()
    sync()
    n = 0
    t = time.time()
    while time.time() - t < secs:
        for _ in range(4):
            fn()
        sync()
        n += 4
    return n / (time.time() - t)
def syncall():
    for i in range(torch.cuda.device_count()):
        torch.cuda.synchronize(i)
G = 1 << 28
for i in range(torch.cuda.device_count()):
    d = f"cuda:{i}"
    p = torch.cuda.get_device_properties(i)
    r = {"name": p.name, "sm": p.multi_processor_count}
    for name, dt in (("fp32", torch.float32), ("fp16", torch.float16)):
        n = 6144
        a = torch.randn(n, n, device=d, dtype=dt)
        b = torch.randn(n, n, device=d, dtype=dt)
        c = torch.empty(n, n, device=d, dtype=dt)
        r[name + "_tflops"] = round(rate(lambda: torch.mm(a, b, out=c), syncall) * 2 * n**3 / 1e12, 2)
    x = torch.empty(G, dtype=torch.uint8, device=d)
    y = torch.empty(G, dtype=torch.uint8, device=d)
    h = torch.empty(G, dtype=torch.uint8).pin_memory()
    r["vram_copy_gbs"] = round(rate(lambda: y.copy_(x), syncall, 2) * 2 * G / 1e9, 1)
    r["h2d_gbs"] = round(rate(lambda: x.copy_(h, non_blocking=True), syncall, 2) * G / 1e9, 2)
    r["d2h_gbs"] = round(rate(lambda: h.copy_(x, non_blocking=True), syncall, 2) * G / 1e9, 2)
    out[d] = r
    del a, b, c, x, y, h
    torch.cuda.empty_cache()
if torch.cuda.device_count() > 1:
    for s, t in ((0, 1), (1, 0)):
        x = torch.empty(G, dtype=torch.uint8, device=f"cuda:{s}")
        y = torch.empty(G, dtype=torch.uint8, device=f"cuda:{t}")
        out[f"p2p_{s}{t}_gbs"] = round(rate(lambda: y.copy_(x, non_blocking=True), syncall, 2) * G / 1e9, 2)
        out[f"peer_{s}{t}"] = torch.cuda.can_device_access_peer(s, t)
print(json.dumps(out))
