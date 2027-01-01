import ctypes as c, os, sys, time
cu = c.CDLL('libcuda.so.1')
def call(n, *a):
    r = getattr(cu, n)(*a)
    if r: raise SystemExit(f'{n} error {r}')
i = int(sys.argv[1]); S = 256 << 20
call('cuInit', 0)
ctx, a, b, d = c.c_void_p(), c.c_void_p(), c.c_void_p(), c.c_uint64()
call('cuCtxCreate_v2', c.byref(ctx), 0, i)
for h in (a, b): call('cuMemAllocHost_v2', c.byref(h), c.c_size_t(S))
call('cuMemAlloc_v2', c.byref(d), c.c_size_t(S))
c.memmove(a, os.urandom(S), S)
libc = c.CDLL(None); t = time.time(); n = bad = 0
while time.time() - t < 30:
    c.memset(b, 0, S)
    call('cuMemcpyHtoD_v2', d, a, c.c_size_t(S)); call('cuMemcpyDtoH_v2', b, d, c.c_size_t(S))
    bad += libc.memcmp(a, b, c.c_size_t(S)) != 0; n += 1
print(f'gpu{i} roundtrips {n} ({2*n*S/1e9:.0f} GB) mismatches {bad}')
