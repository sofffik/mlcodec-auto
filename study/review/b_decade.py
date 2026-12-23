"""sums and differences of round amounts that all lie in one decade (10..90, 100..900, 1000..9000, or 0.1..0.9). python b_decade.py SEED0 SEED1"""
import numpy as np, warnings, sys, collections
warnings.simplefilter("ignore")
import mlcodec_auto as ma
from mlcodec_auto import _laws as W, _engine as E
res=collections.Counter(); ex=[]
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    g=np.random.default_rng([8080,seed]); n=int(g.integers(15,101)); unit=(10.,100.,1000.,0.1)[seed%4]; kind=("a+b","a-b","a+b+c")[seed//4%3]
    a,b,c=(g.integers(1,10,n)*unit for _ in range(3))
    t=dict(a=a,b=b,y=np.round(a+b,1)) if kind=="a+b" else dict(a=a,b=b,y=np.round(a-b,1)) if kind=="a-b" else dict(a=a,b=b,c=c,y=np.round(a+b+c,1))
    L=ma.laws(t); want=set(t); right=[l for l in L if {l.target,*l.inputs}==want]
    key="exact, as it should be" if right and right[0].exact else "only approximate (~)" if right else "NOT FOUND"
    res[kind,key]+=1; res["all",key]+=1; res["unit %g"%unit,key]+=1
    if key!="exact, as it should be" and len(ex)<6: ex.append((seed,kind,unit,n,[(l.formula,round(l.share,3),l.exact) for l in L],"half a",sorted(set(W._half(a).tolist())),"half y",sorted(set(W._half(t["y"]).tolist()))))
for k in sorted(res): print(k,res[k])
for e in ex: print("  ",e)
