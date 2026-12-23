"""Python judge (_finish) against the C++ judge (Native.run) on sets with rough, whole and decimal columns; and _round in both"""
import numpy as np, warnings, time, collections
warnings.simplefilter("ignore")
from mlcodec_auto import _engine as E, _laws as W
one=lambda i,m="id": ((i,m),)
sg=lambda x,d=1: np.array([float("%.*g"%(d,v)) for v in x])
res=collections.Counter(); t0=time.time()
for rep in range(40):
    g=np.random.default_rng([55,rep]); n=int(g.choice([15,25,40,100,400]))
    a=sg(10**g.uniform(1,4,n)); b=sg(10**g.uniform(1,4,n)); k=g.integers(1,60,n).astype(float); x=np.round(g.uniform(1,90,n),2); m=np.exp(g.uniform(0,5,n)); p=sg(m); q=sg(10*m*np.exp(.2*g.normal(0,1,n))); a2=sg(10**g.uniform(0,3,n),2)
    neg=-sg(10**g.uniform(1,4,n)); z=np.where(g.random(n)<.3,0,a)
    V=np.array([a,b,k,x,a+b,a+k,np.round(a+x,2),a-b+k,np.round(a*x,2),p,q,a2,a2+a,neg,neg+a,z,z+b,np.round(x*k,2),k+g.integers(1,60,n)])
    H=np.array([W._half(v) for v in V]); T=E.Table(V,H,slice(None)); J=E.Judge(T); N=E.Native(T,[bool(np.nanmin(v)<0) for v in V],1)
    # _round against a direct re-statement of the C++ rule
    for i,(v,h) in enumerate(zip(V,H)):
        lo,hi,least=np.inf,0.0,np.inf
        for vv,hh in zip(v,h):
            if np.isfinite(vv) and vv!=0: lo=min(lo,hh); hi=max(hi,hh); least=min(least,hh/abs(vv))
        cpp=hi>0 and hi>1.5*lo and least>=0.0049
        res["round same" if cpp==bool(T.round[i]) else "ROUND DIFFERS col %d"%i]+=1
    if rep==0: print("round:",T.round.astype(int).tolist(),"whole:",T.whole.astype(int).tolist())
    S=[(one(0),one(1),one(4)),(one(0),one(2),one(5)),(one(0),one(3),one(6)),(one(0),one(1),one(2),one(7)),(one(0,"log"),one(3,"log"),one(8,"log")),(one(9),one(10)),(one(9,"log"),one(10,"log")),(one(0),one(11),one(12)),(one(0),one(13),one(14)),(one(1),one(15),one(16)),
       (one(0),one(1),one(5)),(one(0),one(4)),(one(2),one(3),one(17)),(one(2,"log"),one(3,"log"),one(17,"log")),(one(2),one(18)),(one(0),one(2),one(18)),(one(0),one(3),one(8)),(one(1),one(4),one(9)),(one(9),one(10),one(0)),(one(0),((3,"id"),(0,"id")),one(8)),(one(8),one(3),one(0))]
    for s in S:
        for noisy in (False,True):
            fa=E._finish(J,s,1000,noisy); fb=N.run([[(s,noisy)]],1000,noisy)[0]
            if (fa is None)!=(fb is None): res["DIFFER found/none"]+=1; print("  differ",rep,n,s,noisy,[(f.level,f.target,f.c.tolist(),f.c0,round(f.share,3),round(f.bits,1)) if f else None for f in (fa,fb)])
            elif fa is None: res["both none"]+=1
            elif fa.level==fb.level and fa.target==fb.target and np.allclose(fa.c,fb.c,rtol=1e-9) and abs(fa.c0-fb.c0)<=1e-9*(1+abs(fa.c0)) and abs(fa.share-fb.share)<1e-9: res["same law"]+=1
            else: res["DIFFER law"]+=1; print("  differ",rep,n,s,noisy,[(f.level,f.target,f.c.tolist(),f.c0,round(f.share,3),round(f.bits,1)) for f in (fa,fb)])
for k in sorted(res): print(k,res[k])
print("sec %.0f"%(time.time()-t0))
