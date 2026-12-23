"""nvCOMP on the raw floats, and nvCOMP on the whole numbers behind them (grid found and rebuilt on the GPU).

    python gpu_bench.py ARRAYS_DIR OUT.jsonl [id-substring ...]        needs torch + nvidia-nvcomp-cu12, and gpu_proto.py beside it

One line per array and codec: bytes, exact, encode and decode seconds. Data start and end in GPU memory; the median of 7 runs after a
warm-up, the whole device synchronised around each. "grid+X" is timed whole: encode = step search + X on the integers, decode = X +
rebuild. It is written only for float32 arrays on which the search finds a grid that rebuilds every bit without corrections; for the
others a line with "no grid" says so."""
import glob, json, os, statistics, sys, time
import numpy as np, torch
from nvidia import nvcomp
_argv, sys.argv = sys.argv, ["gpu_proto.py", "cuda", "10"]
from gpu_proto import step_search
sys.argv = _argv
D, OUT, SUB = sys.argv[1], sys.argv[2], sys.argv[3:]
ALGO = {"bitcomp": lambda t: dict(algorithm="Bitcomp", data_type=t), "bitcomp-sparse": lambda t: dict(algorithm="Bitcomp", data_type=t, algorithm_type=1),
        "cascaded": lambda t: dict(algorithm="Cascaded", data_type=t), "ans": lambda t: dict(algorithm="ANS"), "zstd": lambda t: dict(algorithm="Zstd"),
        "lz4": lambda t: dict(algorithm="LZ4", data_type="|u1"), "gdeflate": lambda t: dict(algorithm="GDeflate")}


def med(f, k=7):
    f(); t = []
    for _ in range(k):
        torch.cuda.synchronize(); a = time.perf_counter(); r = f(); torch.cuda.synchronize(); t.append(time.perf_counter() - a)
    return statistics.median(t), r


def bits(t): return t.view(torch.int32 if t.element_size() == 4 else torch.int64)
def back(c, code, dtype, n): return torch.as_tensor(c.decode(code), device="cuda").view(torch.uint8)[:n * torch.empty(0, dtype=dtype).element_size()].view(dtype)


def planes(t): return t.view(torch.uint8).view(-1, t.element_size()).T.contiguous().ravel()
def unplanes(b, dtype, w): return b.view(w, -1).T.contiguous().view(dtype).ravel()


with open(OUT, "a") as out:
    def put(**k): out.write(json.dumps(k) + "\n"); out.flush()
    for p in sorted(glob.glob(os.path.join(D, "*.npy"))):
        name = os.path.basename(p)[:-4]
        if SUB and not any(s in name for s in SUB): continue
        x = np.load(p); x = np.ascontiguousarray(x.astype(x.dtype.newbyteorder("=")))
        v = torch.from_numpy(x.ravel().copy()).cuda(); w = x.itemsize; N = x.size; it = "<i%d" % w; idt = torch.int32 if w == 4 else torch.int64
        raw = dict(id=name, dtype=str(x.dtype), values=N, raw=x.nbytes)
        for a, make in ALGO.items():
            for shuffled in ((False, True) if a in ("ans", "zstd", "lz4", "gdeflate") else (False,)):
                try:
                    c = nvcomp.Codec(**make(it)); pre = planes if shuffled else (lambda t: t.view(torch.uint8)); post = (lambda b: unplanes(b, v.dtype, w)) if shuffled else (lambda b: b.view(v.dtype))
                    src = (lambda: nvcomp.as_array(pre(v))) if a not in ("bitcomp", "bitcomp-sparse", "cascaded") else (lambda: nvcomp.as_array(v.view(idt)))
                    te, code = med(lambda: c.encode(src())); td, y = med(lambda: post(back(c, code, torch.uint8, x.nbytes)))
                    put(**raw, codec=a + ("+shuffle" if shuffled else ""), size=int(code.buffer_size), exact=bool(torch.equal(bits(y), bits(v))), enc_s=te, dec_s=td)
                except Exception as e: put(**raw, codec=a + ("+shuffle" if shuffled else ""), error=repr(e)[:200])
        if v.dtype != torch.float32 or not bool(torch.isfinite(v).all()): put(**raw, codec="grid", note="not tried: float64 or not finite"); continue
        try: r = step_search(v)
        except Exception as e: put(**raw, codec="grid", error=repr(e)[:200]); continue
        good = r is not None and torch.equal(bits((r[0] + r[2].double() * r[1]).float()), bits(v))
        if not good: put(**raw, codec="grid", note="no grid" if r is None else "corrections needed"); continue
        ref, st = r[0], r[1]
        for a in ("bitcomp", "bitcomp-sparse", "cascaded", "ans", "zstd"):
            for delta in (False, True):
                try:
                    typed = a in ("bitcomp", "bitcomp-sparse", "cascaded"); c = nvcomp.Codec(**ALGO[a]("<i4"))

                    def enc():
                        q = step_search(v); n = q[2]
                        if delta: n = torch.diff(n, prepend=n.new_zeros(1)); n = (n << 1) ^ (n >> 31)
                        return c.encode(nvcomp.as_array(n if typed else planes(n)))

                    def dec():
                        b = back(c, code, torch.uint8, 4 * N); n = b.view(torch.int32) if typed else unplanes(b, torch.int32, 4)
                        if delta: n = torch.cumsum((n >> 1) ^ -(n & 1), 0, dtype=torch.int32)
                        return (ref + n.double() * st).float()
                    te, code = med(enc, 5); td, y = med(dec)
                    put(**raw, codec="grid+" + ("delta+" if delta else "") + a, size=int(code.buffer_size) + 24, exact=bool(torch.equal(bits(y), bits(v))), enc_s=te, dec_s=td)
                except Exception as e: put(**raw, codec="grid+" + ("delta+" if delta else "") + a, error=repr(e)[:200])
print("GPU BENCH DONE")
