"""TaCLe and Virtual on a list of csv and parquet files.   python rivals_run.py PACKAGE_DIR OUT PROCESSES FILE..."""
import sys, json, os, multiprocessing
LIMIT = 300                                             # seconds a job
SILENCE = 2700                                          # no result for this long: the jobs still open died with their worker


def load(path):
    if path.lower().endswith((".parquet", ".pq")):
        d = pd.read_parquet(path)
    else:
        d = pd.read_csv(path, float_precision="round_trip")
    d.columns = [str(c) for c in d.columns]
    return d.select_dtypes(include=["number", "bool"])  # both tools take numbers only


def small(g):
    return len(g) < 30 or g.shape[1] < 2


def thin(d):                                            # drop the columns with most holes, one at a time
    while d.shape[1] > 1 and len(d.dropna()) < 30:
        d = d.drop(columns=d.isna().sum().idxmax())
    return d.dropna()


def views(d, most=8):
    """parts of a table with holes: every column is in one of them, together with the columns that are filled on (at least half of) the same rows"""
    ok = d.notna().to_numpy(); d = d.loc[:, ok.sum(0) >= 30]; ok = d.notna().to_numpy(); left = set(range(d.shape[1])); out = []
    while left and len(out) < most:
        s = max(left, key=lambda i: ok[:, i].sum()); rows = ok[:, s].copy(); need = max(30, rows.sum() / 2); v = [s]
        for i in sorted(set(range(d.shape[1])) - {s}, key=lambda i: -(ok[:, i] & ok[:, s]).sum()):
            if (rows & ok[:, i]).sum() >= need:
                rows &= ok[:, i]; v.append(i)
        left -= set(v)
        if len(v) > 1:
            out.append(d.iloc[:, sorted(v)][rows])
    return out


def prepare(d, tool):
    out = []
    for g in views(d):
        if tool == "tacle":                             # 60 columns and 120 rows at a time, it does not finish on more
            for a in range(0, g.shape[1], 60):
                q = g.iloc[:, a:a + 60].sample(min(120, len(g)), random_state=1); out.append((tacle, {c: q[c].to_numpy(float) for c in q.columns}, len(q)))
        else:
            out.append((virt, {c: g[c].to_numpy(float) for c in g.columns}, min(len(g), 20000)))
    if not out:
        raise ValueError("nothing left")
    return out


def record(path, tool, rows=0, cols=0, sec=0.0, fail=None, laws=()):
    name = os.path.splitext(os.path.basename(path))[0]
    return dict(table=name, tool=tool, rows=rows, cols=cols, sec=sec, fail=fail, laws=list(laws))


def job(task):                                          # runs in the main thread of a worker, as limit's signals need
    i, path, tool = task
    rows = cols = 0
    try:
        q, sec, bad, seen = {}, 0.0, [], set()
        for f, t, n in prepare(load(path), tool):       # the finds of all parts together
            rows = max(rows, n); seen |= set(t); x, s = limit(lambda: f(t, n), LIMIT); sec += s
            if isinstance(x, str):
                bad.append(x)
            else:
                q.update({tuple(sorted(a)): b for a, b in x})
        cols = len(seen); r = record(path, tool, rows, cols, sec, "; ".join(bad) or None, [(list(a), b) for a, b in q.items()])
        json.dumps(r)                                   # fails here, inside the job, and not in the writer
    except BaseException as e:
        r = record(path, tool, rows, cols, fail="error %s %s" % (type(e).__name__, str(e)[:200]))
    return i, r


if __name__ == "__main__":
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    P, OUT, processes = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3])
    files = [os.path.abspath(x) for x in sys.argv[4:]]  # absolute: virt changes the working folder
    sys.path[:0] = [P, P + "/study"]; sys.argv = ["race.py", "x"]
    exec(open(P + "/study/laws_race.py").read().split("if __name__")[0].replace('"/content/pkg5", "/content/pkg5/study"', "P, P + '/study'"))
    tasks = [(i, path, tool) for i, (path, tool) in enumerate((p, t) for p in files for t in ("tacle", "virtual"))]
    out = open(OUT, "w")

    def emit(r):
        out.write(json.dumps(r) + "\n"); out.flush()
        print("%s %s %dx%d %.1f s %s" % (r["table"], r["tool"], r["rows"], r["cols"], r["sec"], r["fail"] or "%d laws" % len(r["laws"])), flush=True)

    pending = {i: (path, tool) for i, path, tool in tasks}
    # fork: the workers inherit the functions defined by exec above
    with multiprocessing.get_context("fork").Pool(processes, maxtasksperchild=1) as pool:
        results = pool.imap_unordered(job, tasks)
        while pending:
            try:
                i, r = results.next(timeout=SILENCE)
            except multiprocessing.TimeoutError:
                break
            except StopIteration:
                break
            except Exception as e:                      # a result that could not be sent back
                print("lost result: %s %s" % (type(e).__name__, str(e)[:200]), flush=True)
                continue
            del pending[i]
            emit(r)
    for path, tool in pending.values():
        emit(record(path, tool, fail="no result: the worker process crashed or hung"))
    out.close()
    print("RIVALS DONE")
