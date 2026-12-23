"""Counts the known laws found.   python score_laws.py [-v] RESULT.jsonl...   (of engine_run.py or rivals_run.py)"""
import json, sys, collections; from truths import known
loud = "-v" in sys.argv; R = [json.loads(l) for f in sys.argv[1:] if f != "-v" for l in open(f)]; G = collections.defaultdict(list)
for r in R:
    t = known(r["table"], r.get("names") or [c for x in (known.__globals__["T"].get(r["table"]) or []) if isinstance(x, list) for c in x]); S = [frozenset(q[0]) for q in r.get("laws", [])]; pair = {}
    for a in t:                                                # two columns that are one quantity in two units: either may stand in a law
        if len(a) == 2: x, y = sorted(a); pair[y] = pair.get(x, x)
    one = lambda s: frozenset(pair.get(c, c) for c in s); U = {one(s) for s in S if len(one(s)) > 1}; I = [frozenset(x) for x in r.get("implied", [])]
    miss = [x for x in t if not (frozenset(x) in I or frozenset(x) in S or (len(x) > 2 and one(x) in U))]; said = sum(frozenset(x) in S or (len(x) > 2 and one(x) in U) for x in t); G[r.get("tool", "ours")].append((r["table"], len(t) - len(miss), len(t), len(r.get("laws", [])), len(r.get("twin", [])), r.get("sec") or 0, r.get("fail"), said))
    if loud:
        print("== %s %s | %s x %s | %.0f s | %d of %d | missed %s %s" % (r.get("tool", ""), r["table"], r.get("rows"), r.get("cols"), r.get("sec") or 0, len(t) - len(miss), len(t), [" ".join(x) for x in miss], r.get("fail") or ""))
        for q in r.get("laws", []) if "tool" not in r else (): print("   %s   [%.1f %% of %d%s]" % (q[1][:170], 100 * q[3], q[4], ", approximate, %.3g roundings" % q[7] if q[6] == 9 else ""))
for k, L in G.items():
    P = [a / b for _, a, b, *_ in L if b]; print("%s: %d of %d known laws (%d named, the others follow from laws found; for rivals not worked out) in %d tables; mean over the %d tables with known laws %.2f; laws reported %d; on twins %d; median %.0f s, longest %.0f s; failed: %s" % (k, sum(x[1] for x in L), sum(x[2] for x in L), sum(x[7] for x in L), len(L), len(P), sum(P) / max(len(P), 1), sum(x[3] for x in L), sum(x[4] for x in L), sorted(x[5] for x in L)[len(L) // 2], max(x[5] for x in L), [x[0] for x in L if x[6]]))
