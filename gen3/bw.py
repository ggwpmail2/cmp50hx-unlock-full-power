import ctypes as c, time
cu = c.CDLL('libcuda.so.1')
def call(n, *a):
    r = getattr(cu, n)(*a)
    if r: raise SystemExit(f'{n} error {r}')
call('cuInit', 0)
n = c.c_int(); call('cuDeviceGetCount', c.byref(n))
S = 512 << 20
for i in range(n.value):
    ctx, h, d = c.c_void_p(), c.c_void_p(), c.c_uint64()
    b = c.create_string_buffer(32); sm = c.c_int()
    call('cuDeviceGetPCIBusId', b, 32, i)
    call('cuDeviceGetAttribute', c.byref(sm), 16, i)
    call('cuCtxCreate_v2', c.byref(ctx), 0, i)
    call('cuMemAllocHost_v2', c.byref(h), c.c_size_t(S))
    call('cuMemAlloc_v2', c.byref(d), c.c_size_t(S))
    r = {}
    for name, f in (('h2d', lambda: call('cuMemcpyHtoD_v2', d, h, c.c_size_t(S))), ('d2h', lambda: call('cuMemcpyDtoH_v2', h, d, c.c_size_t(S)))):
        f(); v = []
        for _ in range(8):
            t = time.perf_counter(); f(); v.append(S / (time.perf_counter() - t) / 1e9)
        r[name] = sorted(v)[4]
    print(b.value.decode(), 'SM', sm.value, ' '.join(f'{k} {x:.2f} GB/s' for k, x in r.items()))
    call('cuCtxDestroy_v2', ctx)
