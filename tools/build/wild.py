# 残余私用区代码/乱码「防」: 以他书相同上下文求中间字
from cite import *
import cite,random,csv,dzg
KN=np.array(sorted({int(F[ord(v[0])]) for v in dzg._j['map'].values()}),np.uint32)
def pos_of(i):
    x=D[i];hs,bs=loadD(x);a=np.frombuffer(''.join(bs).encode('utf-32-le'),np.uint32).copy();fa=F[a];p=np.nonzero(fa)[0];return x,hs,bs,a,fa[p],p,a[p]
def qh(f,p):
    o=[]
    for c in CFG:
        l,r=CFG[c];h=ctx(f,p,1,c);bad=np.zeros(len(p),bool)
        for k in list(range(-l,0))+list(range(1,r+1)):
            q=np.clip(p+k,0,len(f)-1);bad|=(f[q]==0x3013)|(f[q]==0x25a1)
        h[bad]=0;o.append(h)
    return np.stack(o,1)
def gather(i):
    x,hs,bs,a,f,p,c=pos_of(i);u=np.nonzero((c>=0xe000)&(c<0xf900))[0];g=np.nonzero(c==FANG)[0]
    rng=np.random.default_rng(i);t=np.nonzero(np.isin(f,KN))[0] if x['id'] in dzg.PB else np.zeros(0,int)
    if len(t)>60: t=np.sort(rng.choice(t,60,replace=False))
    return i,(u,qh(f,u)),(g,qh(f,g)),(t,qh(f,t),f[t])
RW=collections.Counter()   # 归一字 -> 证本原字计数
def judge(T,hs,ex):
    d=collections.defaultdict(dict);nc=0;RW.clear()
    for h in hs.tolist():
        r=T.get(h,ex);nc+=bool(r)
        for m,w in r.items():
            f_=int(F[m]) if m<len(F) else 0
            if f_ and f_ not in(0x3013,0x25a1,0x4e28): d[f_].update(w);RW[f_,m]+=len(w)
    return d,nc
def cls(d,nc):
    if len(d)!=1: return None
    n=len(next(iter(d.values())));return ('2+' if n>=2 else '1')+('多式' if nc>=2 else '单式')
def apply(z):
    i,U,G=z;ex=set();cand=[];fix=[];hi=collections.defaultdict(set)
    for (p,h),kind in((U,'码'),(G,'防')):
        for q,hh in zip(p.tolist(),h):
            if not hh.any(): continue
            d,nc=judge(TT,hh,ex);k=cls(d,nc)
            if not k or k not in OKC: continue
            m=next(iter(d))
            if kind=='防' and (m not in AX or m in NOF): continue
            z_=wr(chr(max((n_,r_) for (f_,r_),n_ in RW.items() if f_==m)[1]));cand.append((q,ord(z_),kind,k,d[m]))
    if not cand: return i,0,0,[]
    x,hs,bs,a,f,p,c=pos_of(i)
    for q,m,kind,k,w in cand:
        if kind=='码' and k.startswith('2+'): hi[int(c[q])].add(m)
    for q,m,kind,k,w in cand:
        # 书内一致性防护: 若同书同 PUA 码已由多证稳定指向唯一字, 拦截冲突的单证孤补(1多式)
        if kind=='码' and k=='1多式' and len(hi[int(c[q])])==1 and m not in hi[int(c[q])]: continue
        fix.append((q,m,kind,k,w))
    if not fix: return i,0,0,[]
    H=heads(''.join(bs),p);hp=[h[0] for h in H];rows=[];nf=nd=0;a0=c.copy()
    for q,m,kind,k,w in fix:
        a[p[q]]=m;nf+=kind=='防';nd+=kind=='码';j=bisect.bisect_right(hp,q)-1
        rows.append([x['path'],H[j][1] if j>=0 else '',sh(a0[max(0,q-6):q]),'防' if kind=='防' else f'U+{int(a0[q]):04X}',chr(m),sh(a0[q+1:q+7]),len(w),'、'.join(list(w.values())[:4])])
    save(x,hs,bs,a,[],nf,nd);return i,nf,nd,rows
OKC=set('2+多式 2+单式 1多式'.split())
if __name__=='__main__':
    t=time.time();cite.RAWMID=True
    with Pool(4) as p: Z=p.map(gather,range(len(D)),chunksize=16)
    print('代码',sum(len(z[1][0]) for z in Z),'防',sum(len(z[2][0]) for z in Z),'检验样本',sum(len(z[3][0]) for z in Z),round(time.time()-t))
    Q=np.concatenate([q.ravel() for z in Z for q in(z[1][1],z[2][1],z[3][1])]);H,M,W=run(Q,[(0,1),(1,1),(2,1)]);print('命中',len(H),round(time.time()-t))
    TT=Tab(H,M,W);R=collections.defaultdict(collections.Counter);bad=collections.Counter()
    for i,_,_,(p_,h,y) in Z:
        if not len(p_): continue
        ex=TT.excl(i)
        for hh,yy in zip(h,y.tolist()):
            d,nc=judge(TT,hh,ex);k=cls(d,nc)
            if k: ok=next(iter(d))==yy;R[k][ok]+=1;(not ok) and bad.update([chr(yy)+chr(next(iter(d)))])
    print('留出检验(不含同书):',{k:(round(v[True]/sum(v.values()),4),sum(v.values())) for k,v in R.items()},bad.most_common(20))
    if 'dry' not in sys.argv:
        with Pool(4) as p: O=p.map(apply,[z[:3] for z in Z if len(z[1][0]) or len(z[2][0])],chunksize=8)
        json.dump({i:[a,b] for i,a,b,_ in O if a or b},open(S+'/work/wild.json','w'))
        with open(S+'/work/wild.csv','w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['路径','篇章','前文','原代码','补为','后文','佐证书数','佐证书名(节)']);[w.writerow(r) for o in O for r in o[3]]
        print('防',sum(o[1] for o in O),'码',sum(o[2] for o in O),round(time.time()-t))
