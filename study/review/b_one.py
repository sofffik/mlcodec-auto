"""(b) two unrelated but correlated columns, one significant digit, about a factor ten apart, 15-60 rows. python b_one.py SEED0 SEED1 [cols]"""
import numpy as np, warnings, sys, time, collections
import mlcodec_auto as ma
warnings.simplefilter("ignore")
sg=lambda x,d=1: np.array([float("%.*g"%(d,v)) for v in x])
res=collections.Counter(); bad=[]; t0=time.time()
def make(seed,N):
    g=np.random.default_rng([31337,seed]); noise=(0.15,0.2,0.3,0.5)[seed%4]; shape=("lognormal","loguniform","gamma")[seed//4%3]; k=(10.0,float(g.uniform(7,14)))[seed//12%2]
    m={"lognormal":lambda: np.exp(g.normal(3,1.2,N)),"loguniform":lambda: 10**g.uniform(0,3,N),"gamma":lambda: 5+g.gamma(1.5,60,N)}[shape]()
    x=sg(m*np.exp(noise*g.standard_t(5,N)/1.3)); y=sg(k*m*np.exp(noise*g.normal(0,1,N)))
    return x,y,(noise,shape,round(k,2))
if __name__=="__main__":
    for seed in range(int(sys.argv[1]),int(sys.argv[2])):
        g=np.random.default_rng([4,seed]); n=int(g.integers(15,61)); x,y,info=make(seed,n+5000)
        L=ma.laws(dict(x=x[:n],y=y[:n])); ex=[l for l in L if l.exact]
        res["tables"]+=1; res["tables, noise %g"%info[0]]+=1
        if ex:
            res["with a false exact law"]+=1; res["false, noise %g"%info[0]]+=1; bad.append((seed,n,info,[(l.formula,round(l.share,3),l.rows) for l in ex]))
        if any(not l.exact for l in L): res["with an approximate law"]+=1
    for k in sorted(res): print(k,res[k])
    for b in bad: print("  ",b)
    print("sec %.0f"%(time.time()-t0))
