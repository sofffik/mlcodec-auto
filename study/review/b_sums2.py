"""(a) harder: random one- and two-digit round amounts over decades (not from a pool), few rows, 4 terms, spoiled rows, decimals"""
import numpy as np, warnings, sys, time, collections
import mlcodec_auto as ma
warnings.simplefilter("ignore")
res=collections.Counter(); bad=[]; t0=time.time(); lost=[]
def amounts(g,n,d,lo,hi):   # d significant digits, log-uniform over 10^lo..10^hi
    return np.array([float("%.*g"%(d,v)) for v in 10**g.uniform(lo,hi,n)])
KINDS=["1dig a+b","1dig a-b","1dig a+b+c","2dig a+b","2dig a+b+c","1dig a+b+c+d","1dig a+b 15-20 rows","1dig a+b, 10% spoiled","1dig small decimals a+b","1dig+2dig a-b","1dig a+b, narrow decades","1dig a+b with 20% blanks"]
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    g=np.random.default_rng([777,seed]); kind=KINDS[seed%len(KINDS)]; n=int(g.integers(15,101)); lo,hi=1,4
    if "15-20" in kind: n=int(g.integers(15,21))
    d=2 if kind.startswith("2dig") else 1
    if "small decimals" in kind: lo,hi=-3,0
    if "narrow" in kind: lo,hi=1,2.3
    a,b,c,e=(amounts(g,n,d,lo,hi) for _ in range(4))
    if kind.startswith("1dig+2dig"): b=amounts(g,n,2,lo,hi)
    if "a+b+c+d" in kind: t=dict(a=a,b=b,c=c,d=e,y=a+b+c+e)
    elif "a+b+c" in kind: t=dict(a=a,b=b,c=c,y=a+b+c)
    elif "a-b" in kind: t=dict(a=a,b=b,y=a-b)
    else: t=dict(a=a,b=b,y=a+b)
    if "small decimals" in kind: t["y"]=np.round(t["y"],6)
    want=set(t)
    if "spoiled" in kind:
        k=g.random(n)<.1; t["y"]=t["y"]+k*amounts(g,n,1,1,3)
    if "blanks" in kind:
        t["a"]=np.where(g.random(n)<.2,np.nan,t["a"])
    L=ma.laws(t)
    right=[l for l in L if l.exact and {l.target,*l.inputs}==want]
    other=[l for l in L if not (l.exact and {l.target,*l.inputs}==want)]
    key="found" if right else "MISSED"
    res[kind,key]+=1; res["all",key]+=1
    if right: lost.append(right[0].rows/n)
    if other: res["all","tables with another law"]+=1
    if not right or other: bad.append((seed,kind,n,[(l.formula,round(l.share,3),l.rows,l.exact) for l in L]))
for k in sorted(res): print(k,res[k])
for b in bad: print("  ",b)
print("rows/n min %.2f median %.2f"%(min(lost),np.median(lost)) if lost else "", "sec %.0f"%(time.time()-t0))
