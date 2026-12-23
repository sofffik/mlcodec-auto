"""G-ALP and ndzip-cuda on the raw floats: the published programs, device to device, kernel time only.

    python gpu_cards.py ARRAYS_DIR OUT.jsonl GPUBIN_DIR [id-substring ...]

G-ALP (the FastLanesGpu-Damon2025 code) decodes on the GPU and encodes on the CPU, so only its decode time is given: the median of 5 starts
of the program. It takes whole vectors of 1024 values and rebuilds them right only when their number divides by 4 (it decodes 4 at once), so the
size is that of the longest prefix of a multiple of 4096 values. Its size leaves out the offsets of
the vectors, which flatters it a little. "refused" = its encoder gives up (data for ALP-RD); "exact" is a comparison of the whole output.
ndzip: median of at least 10 repetitions of its own benchmark program."""
import glob, json, os, statistics, subprocess, sys, tempfile
import numpy as np
D, OUT, BIN, SUB = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3]), sys.argv[4:]
ONLY = os.environ.get("ONLY_CUT")                    # only G-ALP, on the arrays that have to be cut
ENV = dict(os.environ, LD_LIBRARY_PATH=BIN + ":" + os.environ.get("LD_LIBRARY_PATH", ""))


def run(cmd):
    try: return subprocess.run(cmd, cwd=BIN, env=ENV, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired: return None


def galp(raw, t, scheme, n):
    ms, last, full = [], None, None
    for _ in range(5):
        r = run(["./compressors-benchmarks", t, "decompression", scheme, raw, "0"])
        if r is None: return dict(note="more than 120 s")
        if r.returncode: return dict(note="refused" if "EncodingException" in r.stderr else "exit %d %s" % (r.returncode, r.stderr[-120:]))
        last = [l for l in r.stdout.splitlines() if l.startswith("decompression,")][-1].split(",")
        full = [l for l in r.stderr.splitlines() if l.startswith("FULL_CHECK")][-1].split(",")[1] == "1"
        ms.append(float(last[5]))
    b = int(last[4]); s = statistics.median(ms) / 1000
    return dict(raw=b, size=round(b / float(last[6])), exact=full, dec_s=s, values_left_out=n % 4096)


def ndzip(raw, t, shape, tmp):
    link = os.path.join(tmp, "data.bin")
    if os.path.lexists(link): os.remove(link)
    os.symlink(raw, link); m = os.path.join(tmp, "m.csv")
    open(m, "w").write("data.bin;%s;%s\n" % ("float" if t == "f32" else "double", " ".join(map(str, shape))))
    r = run(["./benchmark", m, "-a", "ndzip-cuda", "-r", "10", "-R", "100", "-t", "1000"])
    if r is None: return dict(note="more than 120 s")
    l = r.stdout.strip().splitlines()
    if r.returncode or len(l) < 2: return dict(note="exit %d %s" % (r.returncode, (r.stderr or r.stdout)[-160:]))
    f = l[-1].split(";"); us = lambda x: statistics.median(float(v) for v in x.split(",") if v) / 1e6
    return dict(raw=int(f[8]), size=int(f[9]), exact=True, enc_s=us(f[6]), dec_s=us(f[7]))


with open(OUT, "a") as o, tempfile.TemporaryDirectory() as tmp:
    for p in sorted(glob.glob(os.path.join(D, "*.npy"))):
        i = os.path.basename(p)[:-4]
        if SUB and not any(s in i for s in SUB): continue
        a = np.load(p); t = {"<f4": "f32", "<f8": "f64"}.get(a.dtype.str)
        if t is None: continue
        shape = a.shape if a.ndim <= 3 else (int(np.prod(a.shape[:-2])),) + a.shape[-2:]
        raw, cut = os.path.join(tmp, "raw.bin"), os.path.join(tmp, "cut.bin"); np.ascontiguousarray(a).tofile(raw)
        a.ravel()[:a.size // 4096 * 4096].tofile(cut)
        if ONLY and a.size % 4096 == 0: continue
        for name, f in (("alp", lambda: galp(cut, t, "ALP", a.size)), ("galp", lambda: galp(cut, t, "GALP", a.size)), ("ndzip-cuda", lambda: ndzip(raw, t, shape, tmp))):
            if ONLY and name == "ndzip-cuda": continue
            try: r = f()
            except Exception as e: r = dict(note="%s: %s" % (type(e).__name__, str(e)[:160]))
            r = dict(id=i, codec=name, dtype=t, values=int(a.size), **r); o.write(json.dumps(r) + "\n"); o.flush()
            print(i, name, r.get("note") or "%.2f bits exact %s dec %.2f GB/s" % (8 * r["size"] / (r["raw"] / a.itemsize), r["exact"], r["raw"] / r["dec_s"] / 1e9), flush=True)
print("CARDS DONE")
