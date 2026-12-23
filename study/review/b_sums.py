"""(a) sums and differences of amounts round by nature. python b_sums.py SEED0 SEED1"""
import numpy as np, warnings, sys, time, json, collections
import mlcodec_auto as ma
warnings.simplefilter("ignore")
POOLS=[[10,20,50,100,200,500,1000,2000,5000],[5,10,25,50,100,250,500],[100,200,300,400,500,1000,1500,2000,3000,10000],[1,2,5,10,20,50,100,200,500,1000,5000,20000],[0.5,1,2,5,10,25,100],[30,60,90,120,600,900,1200,6000]]
res=collections.Counter(); bad=[]; t0=time.time()
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    g=np.random.default_rng([2026,seed]); n=int(g.integers(15,101)); pool=POOLS[seed%len(POOLS)]; kind=["a+b","a-b","a+b+c","a+b-c","a-b, extra col","a+b, extra noise col"][seed//len(POOLS)%6]
    p=g.dirichlet(np.ones(len(pool))*2)
    a,b,c=(g.choice(pool,n,p=p).astype(float) for _ in range(3))
    if kind=="a+b": t=dict(a=a,b=b,y=a+b); want={"a","b","y"}
    elif kind=="a-b": t=dict(a=a,b=b,y=a-b); want={"a","b","y"}
    elif kind=="a+b+c": t=dict(a=a,b=b,c=c,y=a+b+c); want={"a","b","c","y"}
    elif kind=="a+b-c": t=dict(a=a,b=b,c=c,y=a+b-c); want={"a","b","c","y"}
    elif kind=="a-b, extra col": t=dict(a=a,b=b,c=c,y=a-b); want={"a","b","y"}
    else: t=dict(a=a,b=b,u=np.round(g.normal(50,20,n),1),y=a+b); want={"a","b","y"}
    L=ma.laws(t)
    right=[l for l in L if l.exact and {l.target,*l.inputs}==want]
    other=[l for l in L if not (l.exact and {l.target,*l.inputs}==want)]
    key="found" if right and right[0].share==1 else "found, share<1" if right else "MISSED"
    res[kind,key]+=1; res["all",key]+=1
    if right and right[0].rows<n: res["all","found but rows<n (largest amount taken as missing code)"]+=1
    if other: res["all","tables with another law"]+=1
    if not right or other or (right and right[0].share<1): bad.append((seed,kind,n,pool[:3],[(l.formula,round(l.share,3),l.rows,l.exact) for l in L]))
for k in sorted(res): print(k,res[k])
for b in bad: print("  ",b)
print("sec %.0f"%(time.time()-t0))
