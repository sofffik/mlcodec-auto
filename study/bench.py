"""Sizes and times of every codec on every array of the manifest; one JSON line a result, resumable.

    python bench.py ARRAYS OUT.jsonl [--codecs a,b,...] [--jobs N] [--time]      --time: one process, best of 3, single thread

Every output is decoded and compared bit for bit; a mismatch is written as exact=false, never dropped.
"""
import argparse, json, lzma, os, subprocess, sys, tempfile, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("RAYON_NUM_THREADS", "1")
import multiprocessing as mp
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np

W = os.environ.get("WORK", "/content")


def _pco(level):
    from pcodec import standalone, ChunkConfig
    return (lambda a: standalone.simple_compress(a.ravel(), ChunkConfig(compression_level=level))), (lambda b, a: standalone.simple_decompress(b))


def _fpzip():
    import fpzip
    def sh(a): return a.reshape((1,) * (4 - a.ndim) + a.shape) if a.ndim < 4 else a
    return (lambda a: fpzip.compress(sh(a), precision=0, order="C")), (lambda b, a: fpzip.decompress(b, order="C"))


def _blosc():
    import blosc2
    def enc(a):
        b = a.tobytes(); return blosc2.compress2(b, typesize=a.itemsize, clevel=9, codec=blosc2.Codec.ZSTD, filters=[blosc2.Filter.SHUFFLE], nthreads=1)
    return enc, (lambda b, a: np.frombuffer(blosc2.decompress2(b, nthreads=1), a.dtype))


def _zstd():
    import zstandard
    return (lambda a: zstandard.ZstdCompressor(level=19).compress(a.tobytes())), (lambda b, a: np.frombuffer(zstandard.ZstdDecompressor().decompress(b), a.dtype))


def _xz():
    return (lambda a: lzma.compress(a.tobytes(), preset=9 | lzma.PRESET_EXTREME)), (lambda b, a: np.frombuffer(lzma.decompress(b), a.dtype))


def _rules():
    import mlcodec.rules as R
    return (lambda a: R.encode(a, threads=1)), (lambda b, a: R.decode(b, threads=1))


def _auto():
    import auto_adapter as A                       # written once the archive is there
    return A.encode, A.decode


def _mca():
    import mlcodec_auto as ma
    def e(a):
        b, i = ma.compress(a, threads=1); e.info = {k: v for k, v in i.to_dict().items() if k not in ("parts",) and v is not None}
        return b
    return e, (lambda b, a: ma.decompress(b, threads=1))


def _cli(enc, dec):
    """a codec that only exists as a command-line tool; the time includes process start and file access"""
    def e(a):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            i, o = d + "/i", d + "/o"; a.tofile(i); subprocess.run(enc(i, o, a), check=True, capture_output=True); return open(o, "rb").read()
    def f(b, a):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            i, o = d + "/i", d + "/o"; open(i, "wb").write(b); subprocess.run(dec(i, o, a), check=True, capture_output=True); return np.fromfile(o, a.dtype)
    return e, f


def _ndzip():
    t = lambda a: ["-t", "float" if a.itemsize == 4 else "double", "-n"] + [str(s) for s in a.shape]
    x = W + "/ndzip/build/compress"
    return _cli(lambda i, o, a: [x, "-i", i, "-o", o] + t(a), lambda i, o, a: [x, "-d", "-i", i, "-o", o] + t(a))


def _zli(trained):
    x = W + "/ozl/zli"
    if not trained:
        return _cli(lambda i, o, a: [x, "compress", "--profile", "le-i%d" % (8 * a.itemsize), i, "--force", "--output", o], lambda i, o, a: [x, "decompress", i, "--force", "--output", o])
    def e(a):                                      # trained on the first half of this very array, compressor size not counted
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            os.mkdir(d + "/t"); a.ravel()[:a.size // 2].tofile(d + "/t/h"); a.tofile(d + "/i")
            subprocess.run([x, "train", "--profile", "le-i%d" % (8 * a.itemsize), d + "/t", "-o", d + "/c", "--max-time-secs", "60"], check=True, capture_output=True)
            subprocess.run([x, "compress", "--compressor", d + "/c", d + "/i", "--force", "--output", d + "/o"], check=True, capture_output=True); return open(d + "/o", "rb").read()
    return e, _cli(lambda *q: [], lambda i, o, a: [x, "decompress", i, "--force", "--output", o])[1]


CODECS = {"pcodec8": lambda: _pco(8), "pcodec12": lambda: _pco(12), "fpzip": _fpzip, "blosc2": _blosc, "zstd19": _zstd, "xz9e": _xz, "rules": _rules, "auto": _auto, "mca": _mca, "ndzip": _ndzip,
          "openzl": lambda: _zli(False), "openzl-trained": lambda: _zli(True)}


def one(path, rec, codec, reps):
    a = np.load(path); r = dict(id=rec["id"], codec=codec, raw=a.nbytes, values=a.size)
    try:
        enc, dec = CODECS[codec]()
        te = td = 1e18
        for _ in range(reps):
            t = time.perf_counter(); b = enc(a); te = min(te, time.perf_counter() - t)
        for _ in range(reps):
            t = time.perf_counter(); o = dec(b, a); td = min(td, time.perf_counter() - t)
        r.update(size=len(b), exact=np.asarray(o).tobytes() == a.tobytes(), enc_s=te, dec_s=td)
        if hasattr(enc, "info"): r["info"] = enc.info
    except Exception as e:
        r["error"] = "%s: %s" % (type(e).__name__, str(getattr(e, "stderr", b"") or e)[-300:])
    return r


def guarded(*q):
    """one() in its own process: a codec that crashes (fpzip does) costs its own row and nothing else"""
    if not hasattr(os, "fork"): return one(*q)
    c = mp.get_context("fork"); r, w = c.Pipe(False)
    p = c.Process(target=lambda: (w.send(one(*q)), w.close())); p.start(); w.close()
    try: o = r.recv()
    except EOFError: o = None
    p.join()
    return o if o is not None else dict(id=q[1]["id"], codec=q[2], error="CRASH exit code %s" % p.exitcode)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("arrays"); ap.add_argument("out"); ap.add_argument("--codecs", default=",".join(c for c in CODECS if c not in ("auto", "mca"))); ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--time", action="store_true"); ap.add_argument("--only", default=""); q = ap.parse_args()
    man = [json.loads(l) for l in open(os.path.join(q.arrays, "manifest.jsonl"))]
    if q.only: man = [m for m in man if q.only in m["id"]]
    done = set()
    if os.path.exists(q.out): done = {(d["id"], d["codec"]) for d in map(json.loads, open(q.out)) if "error" not in d}
    todo = [(m, c) for c in q.codecs.split(",") for m in man if (m["id"], c) not in done]
    print(len(todo), "runs", flush=True)
    with ThreadPoolExecutor(1 if q.time else q.jobs) as ex, open(q.out, "a") as f:
        fu = [ex.submit(guarded, os.path.join(q.arrays, m["id"] + ".npy"), m, c, 3 if q.time else 1) for m, c in todo]
        for k, x in enumerate(as_completed(fu)):
            r = x.result(); r["timed"] = q.time; f.write(json.dumps(r) + "\n"); f.flush()
            if "error" in r or not r.get("exact"): print("BAD", r["id"], r["codec"], r.get("error"), flush=True)
    print("BENCH DONE")
