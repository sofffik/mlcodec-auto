"""Peak memory and time of one search.   python study/memory.py COLUMNS ROWS   (from the root of the repository; needs psutil)"""
import sys, time, threading
sys.path[:0] = ["."]
import numpy as np, psutil
import mlcodec_auto as ma

K, N = int(sys.argv[1]), int(sys.argv[2]); g = np.random.default_rng(1); b = np.round(g.normal(50, 12, (K - 2, N)), 2)
t = {"c%d" % i: b[i] for i in range(K - 2)}; t["s"] = np.round(b[0] + b[1], 2); t["p"] = np.round(b[2] * b[3], 2)      # two planted laws
p = psutil.Process(); base = p.memory_info().rss; top = [base]; go = [1]


def watch():
    while go:
        top[0] = max(top[0], p.memory_info().rss); time.sleep(.02)


h = threading.Thread(target=watch); h.start(); a = time.time(); L = ma.laws(t); s = time.time() - a; go.clear(); h.join()
print("%d columns x %d rows: table %.0f MB, before %.0f MB, peak %.0f MB, extra %.0f MB, %.1f s, laws %s" % (K, N, K * N * 8 / 1e6, base / 1e6, top[0] / 1e6, (top[0] - base) / 1e6, s, [l.formula for l in L][:3]))
