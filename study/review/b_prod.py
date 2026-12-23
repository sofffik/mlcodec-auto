"""products with a round amount: y = round(a * x, 2), a a round amount (1 digit, 10..9000), x a price with two decimals; and y = a * k with k a whole count. python b_prod.py SEED0 SEED1"""
import numpy as np, warnings, sys, collections, re
warnings.simplefilter("ignore")
import mlcodec_auto as ma
sg=lambda x,d=1: np.array([float("%.*g"%(d,v)) for v in x])
res=collections.Counter(); ex=[]
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    g=np.random.default_rng([4242,seed]); n=int(g.integers(15,101)); a=sg(10**g.uniform(1,4,n)); kind=("a*x","a*k","a/x? y=x/a")[seed%3]
    x=np.round(g.uniform(1,90,n),2); k=g.integers(2,60,n).astype(float)
    t=dict(a=a,x=x,y=np.round(a*x,2)) if kind=="a*x" else dict(a=a,k=k,y=a*k) if kind=="a*k" else dict(a=a,x=x,y=np.round(x/a,5))
    L=ma.laws(t); E=[l for l in L if l.exact and len({l.target,*l.inputs})==3]
    form="none" if not E else re.sub(r"[0-9.]+(?![a-z^])","#",E[0].formula)
    res[kind,form]+=1
    if len(L)>1 or not E: ex.append((seed,kind,n,[(l.formula,round(l.share,3),l.exact) for l in L]))
for k in sorted(res): print(k,res[k])
for e in ex[:12]: print("  ",e)
