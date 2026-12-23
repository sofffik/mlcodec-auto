"""ALP through its own benchmark program: size = the program's own estimate (it writes no file), so this row favours ALP.
    python alp_run.py ARRAYS OUT.jsonl"""
import glob, json, os, subprocess, sys
import numpy as np
W = os.environ["WORK"]; A, O = sys.argv[1], sys.argv[2]
exe = [p for p in glob.glob(W + "/alp/build/**/bench_your_dataset", recursive=True) if os.path.isfile(p)][0]
man = [json.loads(l) for l in open(A + "/manifest.jsonl")]
C, R = W + "/alp/benchmarks/your_own_dataset.csv", W + "/alp/benchmarks/your_own_dataset_result.csv"
with open(O, "a") as f:
    for m in man:
        a = np.load(A + "/" + m["id"] + ".npy").ravel(); n = a.size // 1024 * 1024; r = dict(id=m["id"], codec="alp", raw=a.nbytes, values=a.size, estimate=True)
        a[:n].tofile("/dev/shm/x.bin")
        open(C, "w").write("id,column_name,data_type,path,file_type\n0,x,%s,/dev/shm/x.bin,binary\n" % ("float" if a.itemsize == 4 else "double"))
        if os.path.exists(R): os.remove(R)
        p = subprocess.run([exe], capture_output=True, text=True)
        try:
            h, v = [l.split(",") for l in open(R).read().strip().splitlines()[:2]]; d = dict(zip(h, v)); r["alp"] = d
            k = [x for x in h if "size" in x.lower() or "bits" in x.lower()][0]; r["size"] = int(float(d[k]) * a.size / 8) + 1; r["exact"] = p.returncode == 0
        except Exception as e:
            r["error"] = "%s rc=%d %s" % (e, p.returncode, (p.stdout + p.stderr)[-200:])
        f.write(json.dumps(r) + "\n"); print(r["id"], r.get("size"), r.get("error", ""), flush=True)
