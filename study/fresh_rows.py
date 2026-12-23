"""Written by the independent reviewer. Tables whose rows are independent draws: the exact law found on the first n rows is checked on 5000 fresh rows
of the same source.   python fresh_rows.py PART SECONDS TAG [KIND,KIND...]   -> hold_TAG_PART.jsonl"""
import os; os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
import sys,time,json; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np; from mlcodec_auto import _engine as E, _laws as W
R=np.round; G={}
def kind(f): G[f.__name__]=f; return f
def factor(g,N,k,noise,sd=(3,12)):     # k scales following one hidden factor, whole numbers; noise (in units of the last digit) on each
    s=g.normal(0,1,N); return {"c%d"%i:R(g.uniform(20,60)+g.uniform(*sd)*s+noise*g.normal(0,1,N)) for i in range(k)}
@kind
def factor3_noise1(g,N): return g.integers(12,31),factor(g,N,3,1.)
@kind
def factor3_noise07(g,N): return g.integers(12,31),factor(g,N,3,.7)
@kind
def factor6_noise1(g,N): return g.integers(12,31),factor(g,N,6,1.)
@kind
def factor6_noise2(g,N): return g.integers(12,31),factor(g,N,6,2.)
@kind
def factor3_noise07_n60(g,N): return g.integers(40,120),factor(g,N,3,.7)
@kind
def factor3_noise05_n300(g,N): return g.integers(150,500),factor(g,N,3,.5)
@kind
def scores(g,N):                # clinical scores 0..k driven by one severity
    s=g.normal(0,1,N); f=lambda k: np.clip(R(k/2+k/5*(s+.17*g.normal(0,1,N))),0,k); return g.integers(12,61),dict(a=f(4),b=f(6),c=f(10),d=f(20))
@kind
def scores_n200(g,N):
    s=g.normal(0,1,N); f=lambda k: np.clip(R(k/2+k/5*(s+.12*g.normal(0,1,N))),0,k); return g.integers(100,400),dict(a=f(4),b=f(6),c=f(10),d=f(20))
@kind
def sensors(g,N):               # three thermometers of one room, own noise of one last digit, own gain and offset
    x=g.normal(21,2.5,N); f=lambda: R(g.uniform(.95,1.05)*x+g.uniform(-1,1)+.1*g.normal(0,1,N),1); return g.integers(12,41),dict(t1=f(),t2=f(),t3=f())
@kind
def growth(g,N):                # age and height of children, body sizes: smooth curve + noise near a last digit
    a=g.uniform(2,16,N); return g.integers(12,41),dict(age=R(a),height=R(77+6.2*a+g.normal(0,2,N)),weight=R(np.exp(2.2+.11*a)+g.normal(0,1,N)),shoe=R(20+1.1*a+g.normal(0,.7,N)),foot=R(12.5+.75*a+g.normal(0,.4,N)))
@kind
def loglog(g,N):                # two power relations with 5 % scatter, two digits
    m=np.exp(g.uniform(0,5,N)); sg=lambda x: np.array([float("%.2g"%v) for v in x]); f=lambda: sg(g.uniform(.5,20)*m**g.uniform(.3,1.2)*np.exp(.05*g.normal(0,1,N))); return g.integers(12,41),dict(m=sg(m),p=f(),q=f(),r=f())
@kind
def onedigit(g,N):              # 1 significant digit
    m=np.exp(g.uniform(0,5,N)); sg=lambda x: np.array([float("%.1g"%v) for v in x]); f=lambda: sg(g.uniform(.5,20)*m**g.uniform(.3,1.2)*np.exp(.2*g.normal(0,1,N))); return g.integers(12,61),dict(m=sg(m),p=f(),q=f(),r=f())
@kind
def total4(g,N):                # a total that is measured itself, other things in it too: y = .9a+1.1b+c + noise 1.5
    a,b,c=g.normal(50,8,N),g.normal(30,6,N),g.normal(20,5,N); return g.integers(12,31),dict(a=R(a),b=R(b),c=R(c),y=R(.93*a+1.06*b+c+g.uniform(-3,8)+g.normal(0,1.,N)))
@kind
def total4_n14(g,N): n,t=total4(g,N); return g.integers(12,16),t
@kind
def holes(g,N):                 # 12-14 rows, 10 or 11 of them complete
    t=factor(g,N,4,1.); n=int(g.integers(12,15)); k=list(t); 
    for i in range(n-int(g.integers(10,12))):
        for c in k: t[c][i]=np.nan if g.random()<.9 else t[c][i]
    return n,t
@kind
def sensors4(g,N): x=g.normal(21,2.5,N); f=lambda: R(g.uniform(.95,1.05)*x+g.uniform(-1,1)+.1*g.normal(0,1,N),1); return g.integers(12,41),{"t%d"%i:f() for i in range(6)}
def _mk(f,lo,hi,name):
    def h(g,N): return g.integers(lo,hi+1),f(g,N)[1]
    G[name]=h
def sens4(g,N): x=g.normal(21,2.5,N); f=lambda: R(g.uniform(.95,1.05)*x+g.uniform(-1,1)+.1*g.normal(0,1,N),1); return 0,{"t%d"%i:f() for i in range(4)}
for lo,hi in ((12,16),(20,25),(35,45),(60,80),(120,160)): _mk(sens4,lo,hi,"sens4_n%d-%d"%(lo,hi)); _mk(growth,lo,hi,"growth_n%d-%d"%(lo,hi))
def go(k,s):
    g=np.random.default_rng([s,sum(map(ord,k))]); n,t=G[k](g,6000); n=int(n); V=np.array(list(t.values())); H=np.array([W._half(v[:n]) for v in V[:,:n]]); H[~np.isfinite(V[:,:n])]=0
    f,bar,b,J=E.find_laws(V[:,:n],H,list(t)); o=[]
    for q,form,kn,c in f:
        if q.level==9: continue
        sh,bits,rows=q.share,q.bits,q.rows; V2=V[:,1000:]; H2=np.array([W._half(v) for v in V2]); E._everywhere(q,V2,H2,J.T.unit); o.append((form,round(sh,3),rows,round(bits,1),round(q.share,3)))
    return n,o
if __name__=="__main__":
    part,secs,tag=int(sys.argv[1]),float(sys.argv[2]),sys.argv[3]; ks=sys.argv[4].split(",") if len(sys.argv)>4 else list(G); fn="hold_%s_%d.jsonl"%(tag,part)
    i=sum(1 for _ in open(fn)) if os.path.exists(fn) else 0; out=open(fn,"a"); t0=time.time()
    while time.time()-t0<secs:
        k=ks[i%len(ks)]; s=i//len(ks)*3+part; i+=1; a=time.time(); n,o=go(k,s); out.write(json.dumps(dict(kind=k,seed=s,n=n,t=time.time()-a,laws=o))+"\n"); out.flush()
