"""round amounts, no law in the table: (1) a and y = a + b with b not in the table; (2) a, c independent round amounts and y = a + b (b hidden); (3) two independent one-digit columns.  python b_hidden.py SEED0 SEED1"""
import numpy as np, warnings, sys, time, collections
import mlcodec_auto as ma
warnings.simplefilter("ignore")
sg=lambda x,d=1: np.array([float("%.*g"%(d,v)) for v in x])
res=collections.Counter(); bad=[]; t0=time.time()
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    g=np.random.default_rng([909,seed]); n=int(g.integers(15,101)); kind=("a, y=a+b (b hidden)","a, c, y=a+b (b hidden)","two independent 1-digit columns","a, y=a+b+c (b, c hidden)")[seed%4]
    a,b,c=(sg(10**g.uniform(1,4,n)) for _ in range(3))
    t={"a, y=a+b (b hidden)":dict(a=a,y=a+b),"a, c, y=a+b (b hidden)":dict(a=a,c=c,y=a+b),"two independent 1-digit columns":dict(a=a,b=b),"a, y=a+b+c (b, c hidden)":dict(a=a,y=a+b+c)}[kind]
    L=ma.laws(t); ex=[l for l in L if l.exact]; res[kind,"tables"]+=1
    if ex: res[kind,"with a false exact law"]+=1; bad.append((seed,kind,n,[(l.formula,round(l.share,3),l.rows,round(l.bits,1)) for l in ex]))
    if any(not l.exact for l in L): res[kind,"with an approximate law"]+=1
for k in sorted(res): print(k,res[k])
for b in bad[:40]: print("  ",b)
print("sec %.0f"%(time.time()-t0))
