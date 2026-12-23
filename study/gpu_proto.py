"""Step search and grid rebuild on a GPU, against the CPU code of the package. Synthetic fields of the kind a weather archive
holds: float32(ref + n * step).      python gpu_proto.py DEVICE [log2 sizes ...]

Every number is the median of 7 runs after one warm-up. "with copies": host -> device before and device -> host after;
"on the device": data already there. The CPU side is the package: C step search (one thread) and the numpy interval fit."""
import json, os, statistics, sys, time
sys.path.insert(0, os.environ.get("PKG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import numpy as np, torch
from mlcodec_auto import _core as C, _fdlr, _fit
dev = torch.device(sys.argv[1] if len(sys.argv) > 1 else "cpu"); SZ = [int(s) for s in sys.argv[2:]] or [20, 24]
sync = (lambda: torch.cuda.synchronize()) if dev.type == "cuda" else (lambda: None)


def med(f, k=7):
    f(); t = []
    for _ in range(k):
        sync(); a = time.perf_counter(); r = f(); sync(); t.append(time.perf_counter() - a)
    return statistics.median(t), r


def intervals(v):
    x = v.double(); inf = torch.tensor(float("inf"), device=v.device)
    L, U = (x + torch.nextafter(v, -inf).double()) / 2, (x + torch.nextafter(v, inf).double()) / 2
    odd = (v.view(torch.int32) & 1).bool(); dinf = torch.tensor(float("inf"), device=v.device, dtype=torch.float64)
    return torch.where(odd, torch.nextafter(L, dinf), L), torch.where(odd, torch.nextafter(U, -dinf), U)


def step_search(v):
    """float32 tensor -> (ref, step, n int32, gap, evaluations) or None: the C search and the interval fit, in data-parallel steps"""
    x = v.double().ravel(); s = torch.sort(v.ravel()).values.double(); g = s[1:] - s[:-1]; g = g[g > 1e-9 * s.abs().max()]
    if g.numel() < 4: return None
    st = float(torch.topk(g, min(50, g.numel()), largest=False).values.median()); anchor = float(s[s.numel() // 2])
    k = torch.round(g / st); use = (k >= 1) & (k <= 16); st = float((g[use] * k[use]).sum() / (k[use] ** 2).sum())
    y = x - anchor; ay = y.abs(); top = float(ay.max()); m = 64.0
    while True:                                                     # refine near the anchor first, then ever further out
        w = (ay <= st * m).double(); n = torch.round(y / st) * w; den = float((n * n).sum())
        if den > 0: st = float((y * n).sum() / den)
        if st * m >= top: break
        m *= 2
        if m > 2.0 ** 40: return None
    n = torch.round(y / st)
    if float((y / st - n).abs().max()) > 0.25: return None
    L, U = intervals(v.ravel()); ev = 0

    def f(q):
        a, b = L - n * q, U - n * q; i, j = a.argmax(), b.argmin()
        r = torch.stack([a[i] - b[j], n[j] - n[i], (a[i] + b[j]) / 2]).tolist(); return r
    lo, hi = st * (1 - 1e-3), st * (1 + 1e-3); fl, fh = f(lo), f(hi); best = min((fl[0], lo, fl), (fh[0], hi, fh))
    for ev in range(3, 60):
        if fh[1] == fl[1]: break
        q = (fl[0] - fh[0] + fh[1] * hi - fl[1] * lo) / (fh[1] - fl[1]); q = q if lo < q < hi else (lo + hi) / 2
        if not lo < q < hi: break
        r = f(q); best = min(best, (r[0], q, r))
        if r[1] < 0: lo, fl = q, r
        elif r[1] > 0: hi, fh = q, r
        else: break
        if best[0] <= 0: break                                      # a certificate: no need for the minimum itself
    gap, st, r = best; nm = n.min(); return float(r[2] + float(nm) * st), st, (n - nm).to(torch.int32), gap, ev


if __name__ == "__main__":
    rng = np.random.default_rng(3)
    for lg in SZ:
        N = 1 << lg; n = np.clip(np.cumsum(rng.standard_normal(N)) * 3 + rng.normal(0, 300, N), -30000, 30000).astype(np.int64); n -= n.min(); step, ref = 0.00390625 * 1.2371, 243.118
        a = (ref + n * step).astype(np.float32); T = {}
        pin = torch.from_numpy(a); pin = pin.pin_memory() if dev.type == "cuda" else pin
        d = pin.to(dev); t, r = med(lambda: step_search(d)); T["search_dev"] = t; assert r is not None, "no step found"
        ok = bool(((r[0] + r[2].double() * r[1]).float().view(torch.int32) == d.view(torch.int32)).all())
        T["search_copies"], _ = med(lambda: (lambda q: (q[0], q[1], q[2].cpu()))(step_search(pin.to(dev, non_blocking=True))))
        def cpu():
            q = C._refit(a, C.detect(a)); return q
        T["search_cpu"], q = med(cpu, 3)
        n32 = torch.from_numpy(q["n"].astype(np.int32)); n32 = n32.pin_memory() if dev.type == "cuda" else n32; nd = n32.to(dev); R, S = float(q["ref"]), float(q["step"])
        T["rebuild_dev"], z = med(lambda: (R + nd.double() * S).float())
        back = torch.empty(N, dtype=torch.float32); back = back.pin_memory() if dev.type == "cuda" else back
        T["rebuild_to_dev"], _ = med(lambda: (R + n32.to(dev, non_blocking=True).double() * S).float())
        T["rebuild_copies"], _ = med(lambda: back.copy_((R + n32.to(dev, non_blocking=True).double() * S).float()))
        T["rebuild_cpu"], _ = med(lambda: _fdlr.apply(q["n"], q["ref"], q["step"], q["form"], a.dtype, q["corr"], q["levels"], q["nmin"]))
        print(json.dumps(dict(device=torch.cuda.get_device_name() if dev.type == "cuda" else "cpu", values=N, exact_gpu=ok, gap=r[3], evals=r[4], step_error=abs(r[1] / step - 1), cpu_corrections=int(np.count_nonzero(q["corr"])),
                              same_n=bool((r[2].cpu().numpy() == q["n"]).all()), same_bits=bool((z.cpu().numpy().view(np.int32) == a.view(np.int32)).all()), ms={k: round(1e3 * v, 3) for k, v in T.items()}, MBps={k: round(a.nbytes / v / 1e6) for k, v in T.items()})), flush=True)
