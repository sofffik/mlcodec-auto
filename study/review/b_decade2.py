"""where the loss ends: y = a + b, amounts as multiples of a unit. python b_decade2.py"""
import numpy as np, warnings, sys, collections
warnings.simplefilter("ignore")
import mlcodec_auto as ma
res=collections.Counter()
K={"1..9 (whole numbers)":(1,10,1.),"10..90":(1,10,10.),"10..190 step 10":(1,20,10.),"10..490 step 10":(1,50,10.),"1000..99000 step 1000":(1,100,1000.),"10..90 and 100..900 mixed":None,"5..45 step 5":(1,10,5.),"0.5..4.5 step 0.5":(1,10,.5),"25..225 step 25":(1,10,25.)}
for kind,p in K.items():
    for seed in range(30):
        g=np.random.default_rng([8181,seed]); n=int(g.integers(15,101))
        if p: a,b=(g.integers(p[0],p[1],n)*p[2] for _ in range(2))
        else: a,b=(g.integers(1,10,n)*g.choice([10.,100.],n) for _ in range(2))
        L=ma.laws(dict(a=a,b=b,y=a+b)); right=[l for l in L if {l.target,*l.inputs}=={"a","b","y"}]
        res[kind,"exact" if right and right[0].exact else "approximate" if right else "not found"]+=1
for kind in K: print("%-28s"%kind,{k[1]:v for k,v in res.items() if k[0]==kind})
