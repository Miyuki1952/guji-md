# 篇段互校: 给没有整部证本的殆知阁书, 在全部参考书里找相同篇段, 逐段对齐计票
#  python3 seg.py find  -> seg/*.pkl (每部参考书: 段落与异文);  python3 seg.py sum -> 校勘文件 + cand/s*.pkl + seg.json
import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
from match import nt
import pickle,cite,coll,bisect
_uq=coll.uniq
SD=S+'/work/seg/';os.makedirs(SD,exist_ok=True)
MOD=np.uint64(8)
def targets():
    C={q['i'] for q in json.load(open(S+'/work/coll.json'))}
    Q=set(json.load(open(S+'/work/drycov.json')))   # 已有整部证本者(multi.py dry 写出)
    return [i for i in range(len(D)) if i not in C and i not in Q and D[i]['chars']>=150]
SIMP=lambda s:sum(map(s.count,'国说为这时来对学书会'))>sum(map(s.count,'國說説為爲這時來對學書會'))
def refs():
    'kind, 归票键, 题名, 取文参数'
    R=[('kr',nt(x['title']),x['title'],x['id']) for x in KR.values() if x.get('chars')]
    for k in('ws','ws2','sbp','pg2','poem'):
        for m in json.load(open(f'{S}/wit/{k}.json')):
            if m['n']>=100: R.append(('sx' if m.get('simp') else k,nt(m['title'].split('/')[-1]),m['title'],m['f']))
    for k in('tcm','wiki'):   # 来源未注明的简体转贴: 只用来复原阙字、乱码, 不计票
        for m in json.load(open(f'{S}/wit/{k}.json')):
            if m['n']>=1000: R.append(('sx',nt(m['title']),m['title'],m['f']))
    R+=[('dz',nt(x['title']),x['title'],i) for i,x in enumerate(D) if x['chars']>=100]
    R+=[('ws1','维基单篇','维基文库单篇',f) for f in sorted(os.listdir(S+'/wit/ws1'))] if os.path.exists(S+'/wit/ws1') else []
    R+=[('gj',nt('古今圖書集成'),'古今圖書集成','gj'),('yl',nt('永樂大典'),'永樂大典','yl')]
    return R
def rtext(r):
    'list of (题名, 码位数组, 归一数组)'
    k,_,t,a=r
    if k=='kr': return [(t,*cps(re.sub(r'&KR\d+;','〓',body(KR[a]))))]
    if k=='dz': return [(t,*cps(''.join(loadD(D[a])[1])))]
    if k=='ws1': return [(n,*cps(x)) for n,x in pickle.load(open(f'{S}/wit/ws1/{a}','rb'))]
    if k in('gj','yl'):
        V=pickle.load(open(f'{S}/wit/{a}.pkl','rb'));V.sort(key=lambda z:(z[0],z[1]));o=[];b=[];n=0
        for z in V:
            b.append(z[2]);n+=len(z[2])
            if n>6e6: o.append((t,*cps(re.sub(r'\d{3,}','〓','\n'.join(b)))));b=[];n=0
        return o+[(t,*cps(re.sub(r'\d{3,}','〓','\n'.join(b))))]
    return [(t,*cps('〓'.join(pickle.load(open(a,'rb'))[0])))]
def fold1(i): return cps(''.join(loadD(D[i])[1]))[1]
def build():
    global FA,OFF,TI,H,PO,BM
    TI=targets()
    with Pool(4) as p: L=p.map(fold1,TI,chunksize=8)
    OFF=np.concatenate([[0],np.cumsum([len(x) for x in L])]).astype(np.int64);FA=np.concatenate(L)
    hs=[];ps=[]
    for o,x in zip(OFF,L):
        h=hashes(x);j=np.nonzero(h%MOD==0)[0]
        if len(j): hs.append(h[j]);ps.append(j+o)
    H=np.concatenate(hs);PO=np.concatenate(ps);o=np.argsort(H,kind='stable');H=H[o];PO=PO[o]
    st=np.concatenate([[True],H[1:]!=H[:-1]]);ix=np.nonzero(st)[0];n=np.diff(np.concatenate([ix,[len(H)]]));k=np.repeat(n<=12,n);H=H[k];PO=PO[k]
    BM=np.zeros(1<<27,np.uint8);j=(H>>np.uint64(34)).astype(np.int64);np.bitwise_or.at(BM,j>>3,(1<<(j&7)).astype(np.uint8))
def scan1(f,me=-1):
    '-> [(a0,a1,ops,eq)] 全局坐标'
    if len(f)<40: return []
    h=hashes(f);b=np.nonzero(h%MOD==0)[0];q=h[b];j=(q>>np.uint64(34)).astype(np.int64);m=(BM[j>>3]>>(j&7).astype(np.uint8))&1;b=b[m==1];q=q[m==1]
    if len(q)<3: return []
    lo=np.searchsorted(H,q,'left');n=np.searchsorted(H,q,'right')-lo;m=n>0;lo=lo[m];n=n[m];b=b[m]
    if len(b)<3: return []
    ix=np.repeat(lo-np.concatenate([[0],np.cumsum(n)[:-1]]),n)+np.arange(n.sum());a=PO[ix];b=np.repeat(b,n)
    d=a-b;o=np.lexsort((b,d));a=a[o];b=b[o];d=d[o];bk=np.searchsorted(OFF,a,'right')
    br=np.nonzero((np.diff(d)!=0)|(np.diff(b)>120)|(np.diff(bk)!=0))[0]+1;s=np.concatenate([[0],br]);e=np.concatenate([br,[len(a)]])
    A0=a[s];A1=a[e-1]+8;B0=b[s];B1=b[e-1]+8;C=e-s;K=bk[s];o=np.lexsort((B0,A0));out=[];open_=[]
    for z in zip(A0[o].tolist(),A1[o].tolist(),B0[o].tolist(),B1[o].tolist(),C[o].tolist(),K[o].tolist()):
        best=None
        for w in open_[-6:]:
            if w[5]==z[5] and -8<=z[0]-w[1]<=150 and -8<=z[2]-w[3]<=150 and z[0]>w[0] and z[2]>w[2] and abs((z[0]-z[2])-(w[1]-w[3]))<=60:
                if best is None or z[0]-w[1]<z[0]-best[1]: best=w
        if best is not None: best[1]=max(best[1],z[1]);best[3]=max(best[3],z[3]);best[4]+=z[4]
        else: open_.append(list(z))
        if len(open_)>400: out+=open_[:-60];open_=open_[-60:]
    out+=open_;R=[];nf=len(f)
    for a0,a1,b0,b1,c,k in out:
        if c<4 or a1-a0<50 or TI[k-1]==me: continue
        lo,hi=OFF[k-1],OFF[k]
        while a0>lo and b0>0 and FA[a0-1]==f[b0-1]: a0-=1;b0-=1
        while a1<hi and b1<nf and FA[a1]==f[b1]: a1+=1;b1+=1
        x=FA[a0:a1];y=f[b0:b1];r,eq=diff(x,y)
        if r is None: continue
        bad=sum(max(v[1]-v[0],v[3]-v[2]) for v in r if not((x[v[0]:v[1]]==FANG).all() or (x[v[0]:v[1]]==0x3013).all()) or v[0]==v[1])
        if eq<50 or bad>.18*eq: continue
        R.append((int(a0),int(a1),int(eq),[(int(a0+v[0]),int(a0+v[1]),int(b0+v[2]),int(b0+v[3])) for v in r]))
    return R
def bwpairs():
    '注本与白文候选: 题名互含, 或白文指纹大半见于底本'
    J={i:j for j,i in enumerate(TI)};W=collections.defaultdict(set);TT_=[(j,nt(D[i]['title'])) for i,j in J.items()];ix=collections.defaultdict(list);kf={}
    for ri,r in enumerate(RF):
        if r[0] in('kr','ws','ws2','sbp','dz') and len(r[1])>=2: ix[r[1]].append(ri)
        if r[0] in('kr','ws','ws2'): kf[r[3]]=ri
    for j,t in TT_:
        for a in range(len(t)):
            for b in range(a+2,len(t)+1):
                for ri in ix.get(t[a:b],()):
                    if not(RF[ri][0]=='dz' and RF[ri][3]==TI[j]): W[ri].add(j)
    P=json.load(open(S+'/work/pairs.json'))
    for i,k,s_,ca,cb in P['pairs']:
        if i in J and s_>=10 and cb>=.2 and P['K'][k] in kf: W[kf[P['K'][k]]].add(J[i])
    for i,f in json.load(open(S+'/work/relw.json')) if os.path.exists(S+'/work/relw.json') else []:
        if i in J and f in kf: W[kf[f]].add(J[i])
    return W
def bw(j,f):
    '整体单调对齐后, 在大段注文处切开, 得正文碎段'
    o0=int(OFF[j]);fa=FA[OFF[j]:OFF[j+1]]
    if len(fa)>9e6 or len(f)>9e6: return []
    R,eq=diff(fa,f);RR=[R]
    if (R is None or eq<.45*len(f)) and len(f)>=1500:
        # 源文件有整卷重复录入者(如论衡校释): 分别取锚点的第一、第二次出现来对齐
        h=hashes(fa);u,c_=np.unique(h,return_counts=True);g=np.unique(hashes(f));i_=np.searchsorted(u,g);i_[i_==len(u)]=0;k_=u[i_]==g;RR=[]
        if k_.sum()>.3*len(g) and np.median(c_[i_[k_]])>=2:
            for p in(0,1):
                st_=[p]
                def occ(z):
                    if st_[0]<0: return _uq(z)
                    q=st_[0];st_[0]=-1;o=np.argsort(z,kind='stable');v=z[o];x0=np.nonzero(np.concatenate([[True],v[1:]!=v[:-1]]))[0];n_=np.diff(np.concatenate([x0,[len(v)]]));m=(n_>q)&(n_<=4);return v[x0[m]],o[x0[m]+q]
                coll.uniq=occ
                try: R,eq=diff(fa,f)
                finally: coll.uniq=_uq
                if R is not None and eq>=.45*len(f): RR.append(R)
        if not RR: return []
    elif R is None or eq<1500: return []
    out=[]
    for R in RR: out+=cut_(R,len(fa),o0)
    return out
def cut_(R,nfa,o0):
    out=[];s=0;ops=[]
    def cl(e):
        n=e-s-sum(x[1]-x[0] for x in ops);bad=sum(max(x[1]-x[0],x[3]-x[2]) for x in ops)
        if n>=14 and bad<=.18*n: out.append((s+o0,e+o0,n,[(x[0]+o0,x[1]+o0,x[2],x[3]) for x in ops]))
    for a0,a1,b0,b1 in R:
        if a1-a0>12 or b1-b0>12: cl(a0);s=a1;ops=[]
        else: ops.append((a0,a1,b0,b1))
    cl(nfa);return out
nb=[0]
_th={}
def TH(j):
    if j not in _th:
        if len(_th)>40: _th.clear()
        h=hashes(FA[OFF[j]:OFF[j+1]]);_th[j]=np.unique(h[h%MOD==0])
        if not len(_th[j]): _th[j]=np.zeros(1,np.uint64)
    return _th[j]
def work(ri):
    try:
        r=RF[ri];o=[]
        for n,(t,c,f) in enumerate(rtext(r)):
            for a0,a1,eq,ops in scan1(f,r[3] if r[0]=='dz' else -1): o.append((t,a0,a1,eq,[(x,y,f[u:v].tobytes(),c[u:v].tobytes()) for x,y,u,v in ops if v-u<=12 and y-x<=12]+[(x,y,None,None) for x,y,u,v in ops if v-u>12 or y-x>12]))
        if ri in BW and r[0]!='ws1':
            cv=collections.Counter()
            for z in o: cv[bisect.bisect_right(OFF,z[1])-1]+=z[3]
            q=hashes(f);q=np.unique(q[q%MOD==0])
            for j in BW[ri]:
                if cv[j]>=.6*len(f) or len(q)<20: continue      # 普通篇段已覆盖
                h_=TH(j);k=np.searchsorted(h_,q);k[k==len(h_)]=0
                if (h_[k]==q).mean()<.25: continue
                nb[0]+=1
                for a0,a1,eq,ops in bw(j,f): o.append((t,a0,a1,eq,[(x,y,f[u:v].tobytes(),c[u:v].tobytes()) for x,y,u,v in ops]))
        if o: pickle.dump(o,open(f'{SD}{ri}.pkl','wb'),4)
        return ri,len(o),sum(z[2]-z[1] for z in o)
    except Exception as e: return ri,-1,repr(e)
if __name__=='__main__' and sys.argv[1]=='find':
    t=time.time();build();RF=refs();BW=bwpairs();print('注本候选',sum(map(len,BW.values())),'目标',len(TI),'字',len(FA),'锚点',len(H),'参考',len(RF),round(time.time()-t),flush=True)
    os.system(f'rm -rf {SD}*.pkl')
    I=list(range(len(RF)));sz=lambda i:-(KR[RF[i][3]]['chars'] if RF[i][0]=='kr' else D[RF[i][3]]['chars'] if RF[i][0]=='dz' else 1e8 if RF[i][0] in('gj','yl') else os.path.getsize(RF[i][3] if RF[i][0]!='ws1' else S+'/wit/ws1/'+RF[i][3])/3);I.sort(key=sz)
    if len(sys.argv)>2: I=I[3::int(sys.argv[2])]
    n=c=0;E=[]
    with Pool(4) as p:
        for k,(ri,a,b) in enumerate(p.imap_unordered(work,I,chunksize=2)):
            if a<0: E.append((RF[ri][2],b));continue
            n+=a;c+=b
            if k%1500==0 or k in(50,150,400,800): print(k,n,c,round(time.time()-t),flush=True)
    pickle.dump((TI,OFF,[r[:3] for r in RF]),open(S+'/work/segidx.pkl','wb'));print('段',n,'字次',c,'错',len(E),E[:3],round(time.time()-t))

# ---------- 汇总计票 ----------
import bisect
from match import rel as _rel
from tiers import E as VE
from decide import NO as VN,OKE
VN=VN|{'馀余','余馀','她他','它他','他它','与欤','欤与','壹一','一壹','贰二','叁三','着著','著着','仿彷','彷仿','愣楞','楞愣','座坐','坐座','哪那','那哪','扎札','札扎','驮佗','丘邱','邱丘','唯惟','惟唯','瓷磁','磁瓷','唉欸','邪耶','耶邪'}
triv=lambda a,b:len(a)==len(b)==1 and a+b not in OKE and (b in VE[a] or a+b in VN)
def cx_(ks):
    x=[k[1] for k in ks if k[0]!='dz'];d=[k[1] for k in ks if k[0]=='dz'];return nw(x)+(1 if any(not any(a in b or b in a for b in x) for a in d) else 0)
def nw(ks):
    '独立作品数: 题名互含者并为一种'
    o=[]
    for k in sorted(ks,key=len):
        if not any(k in q or q in k for q in o): o.append(k)
    return len(o)
GD=S+'/work/segt/'
def group():
    '按书分桶落盘, 返回 {目标: 异文量}; 各进程只读自己那部书'
    global TI,OFF,RK
    TI,OFF,RK=pickle.load(open(S+'/work/segidx.pkl','rb'));fs=os.listdir(SD);sig=(len(fs),sum(os.path.getsize(SD+f) for f in fs),os.path.getmtime(S+'/work/segidx.pkl'))
    if os.path.exists(GD+'ok'):
        q=pickle.load(open(GD+'ok','rb'))
        if q[0]==sig: return q[1]
    os.system(f'rm -rf {GD}');os.makedirs(GD);N=collections.Counter();Z=collections.defaultdict(list);n=0
    def fl():
        for j,v in Z.items():
            with open(f'{GD}{j}','ab') as f: pickle.dump(v,f,4)
        Z.clear()
    for f in fs:
        ri=int(f[:-4])
        for t,a0,a1,eq,ops in pickle.load(open(SD+f,'rb')):
            j=bisect.bisect_right(OFF,a0)-1;Z[j].append((ri,t,a0-int(OFF[j]),a1-int(OFF[j]),eq,ops,int(OFF[j])));N[j]+=len(ops)+1;n+=len(ops)+1
        if n>2500000: fl();n=0
    fl();pickle.dump((sig,dict(N)),open(GD+'ok','wb'));return dict(N)
def segsof(j):
    o=[]
    with open(f'{GD}{j}','rb') as f:
        while 1:
            try: o+=pickle.load(f)
            except EOFError: return o
def one(j):
    i=TI[j];x=D[i];V=segsof(j);hs,bs=loadD(x);t=''.join(bs);arr0=np.frombuffer(t.encode('utf-32-le'),np.uint32).copy();fa=F[arr0];pos=np.nonzero(fa)[0];ca=arr0[pos].copy();fa=fa[pos]
    # 参考书归并与同源判定
    G=collections.defaultdict(lambda:[0,0,0,0])
    def key(ri,t):
        k,q,_=RK[ri];return (k if k in('dz','sx') else 'x',nt(t) or t if k=='ws1' else q)
    segs=[]
    for ri,ti,a0,a1,eq,ops,off in V:
        K=key(ri,ti);P=[(p0-off,p1-off,r,c) for p0,p1,r,c in ops];n=0
        for p0,p1,r,c in P:
            o=fa[p0:p1]
            if r is None or (o==FANG).any() or (o==0x3013).any() or '\u3013' in r.decode('utf-32-le'): continue
            n+=1
        g=G[K];g[0]+=eq;g[1]+=n;g[2]+=1;g[3]=max(g[3],eq);segs.append((a0,a1,K,ti,P,[p[0] for p in P]))
    same={K for K,g in G.items() if K[0]=='sx' or (g[0]>=2000 and 1000*g[1]/g[0]<.5) or (K[0]=='dz' and g[0]>=300 and 1000*g[1]/g[0]<1)}
    unk={K for K,g in G.items() if K[0]=='dz' and g[0]<300}
    segs.sort(key=lambda z:z[0])
    cov=np.zeros(len(fa)+1,np.int32)
    for z in segs:
        if z[2] not in same: cov[z[0]]+=1;cov[z[1]]-=1
    cv=float((np.cumsum(cov)[:-1]>0).mean()) if len(fa) else 0
    if not segs: return None
    pk_=sorted({(p[0],p[1]) for z in segs for p in z[4] if p[2] is not None})
    sA={p[0] for p in pk_};sE={p[1] for p in pk_};act=[];si=0;c=collections.Counter();out=[];CD=[];HOT=[];INA=[];ins=[];SQ=[];fix=0;TT={}
    H=heads(t,pos);hi=0;last=None;H4_=hashes(fa,4).tolist() if CT else None;EX=CT.excl(i) if CT else None
    for z in segs: TT.setdefault(z[2],z[3])
    for a0,a1 in pk_:
        while si<len(segs) and segs[si][0]<=a0: act.append(segs[si]);si+=1
        if len(act)>8 and si%8==0 or len(act)>200: act=[z for z in act if z[1]>=a0]
        while hi<len(H) and H[hi][0]<=a0: last=H[hi][1];hi+=1
        rd=collections.defaultdict(dict);sup=set();rw=collections.defaultdict(collections.Counter)
        sr=collections.defaultdict(dict)   # 同源本读法
        for z in act:
            if z[0]>a0-3 or z[1]<a1+3: continue
            P=z[4];q=bisect.bisect_left(z[5],a0);hit=None;tch=False
            for p in P[max(0,q-2):q+3]:
                if p[0]==a0 and p[1]==a1: hit=p
                elif (p[0]<a1 and p[1]>a0) or (p[0]==p[1] and a0<=p[0]<=a1) or (a0==a1 and p[0]<=a0<=p[1]): tch=True
            if tch or hit and hit[2] is None: continue
            if hit:
                if 0x3013 in np.frombuffer(hit[2],np.uint32): continue
                (sr if z[2] in same else rd)[hit[2]][z[2]]=z[3];rw[hit[2]][hit[3].decode('utf-32-le')]+=1
            elif z[2] not in same: sup.add(z[2])
        if not rd and sr:
            o1=fa[a0:a1];top=max(sr,key=lambda r:(len(sr[r]),sum(rw[r].values()),r));tv=np.frombuffer(top,np.uint32)
            if len(sr)>1 or sup or not len(tv) or (tv==0x25a1).any(): continue
            raw=rw[top].most_common(1)[0][0];k=''
            if a1-a0==1==len(tv) and o1[0]==FANG and int(tv[0]) in AX and int(tv[0]) not in NOF: k='乱码'
            elif a1-a0==1==len(tv) and ispu(ca[a0]) and a0 not in sE and a1 not in sA: k='代码字'
            elif a0==a1 and len(raw)==1 and ord(raw)>0xffff: k='已补'
            elif 1<=a1-a0==len(tv)<=3 and (o1==0x25a1).all(): k='同源补□'
            if not k or SITES: continue
            c[k]+=1;q0='、'.join(f'《{y}》' for y in list(sr[top].values())[:3])
            if k in('乱码','代码字'): fix=1;arr0[pos[a0]]=ord(wr(raw)) if len(raw)==1 else tv[0]
            elif k=='已补': ins.append((ipos(pos,fa,a0,tv[0]),wr(raw)));INA.append(a0)
            else: CD.append(('同源补',last or '',sh(ca[max(0,a0-6):a0]),sh(ca[a0:a1]),sh(tv),sh(ca[a1:a1+6]),0,0,0,'',a0,a1,o1.tobytes(),top,fa[max(0,a0-2):a0].tobytes(),fa[a1:a1+2].tobytes(),raw if len(raw)==len(tv) else ''))
            out.append((last,f'- {k} {sh(ca[max(0,a0-6):a0]) if a0 else ""}〔{sh(ca[a0:a1])}〕{sh(ca[a1:a1+6]) if a1<len(ca) else ""} ｜同源本{q0}＝{raw}'));continue
        if not rd: continue
        cnt=cx_
        o1=fa[a0:a1];bx=(o1==0x25a1).any()
        top=max(rd,key=lambda r:(cnt(rd[r]),sum(rw[r].values()),r));tv=np.frombuffer(top,np.uint32);nx_=[k for k in rd[top] if k[0]!='dz'];n2=cnt(rd[top])
        s1=cx_([k for k in sup if k not in unk])
        if not nx_ and not bx: c['仅库内异']+=1;continue
        raw=rw[top].most_common(1)[0][0]
        if len(tv)==1==a1-a0 and triv(chr(o1[0]),chr(tv[0])): c['异体']+=1;continue
        if a1-a0==1 and len(tv)==1 and o1[0]==FANG and int(tv[0]) in AX and int(tv[0]) not in NOF and not sup and len(rd)==1:
            k='乱码'
            if SITES: continue
            fix=1;arr0[pos[a0]]=ord(wr(raw)) if len(raw)==1 else tv[0]
        elif a1>a0 and all(map(ispu,ca[a0:a1])):
            if all(not v for v in rd): continue
            k='殆阙字'
            if a1-a0==1 and len(tv)==1 and len(rd)==1 and not sup and tv[0] not in(0x3013,0x25a1,0x3007,0x4e28) and a0 not in sE and a1 not in sA:
                k='代码字'
                if SITES: continue
                fix=1;arr0[pos[a0]]=ord(wr(raw)) if len(raw)==1 else tv[0]
        elif a0==a1 and len(tv)==1 and len(rd)==1 and not sup and ord(raw[0])>0xffff:
            k='已补'
            if SITES: continue
            ins.append((ipos(pos,fa,a0,tv[0]),wr(raw[0])));INA.append(a0)
        else: k='篇段多证' if n2>=2 and not s1 else '篇段两存' if s1 else '篇段单证'
        cs='';n1=s1;m2=n2;n1w=0;bk=[TT[q] for q in rd[top]]
        if k[:2]=='篇段' and a1-a0<=3 and len(tv)<=3 and not (o1==0x3013).any():
            if SITES: SQ.append((a0,a1-a0,len(tv)));continue
            if CT and a0>=4 and a1+4<=len(fa):
                u1a,u2=[CT.get(cite.mix1(H4_[a0-4],H4_[a1],len(v_)),EX).get(cite.pk(v_),{}) for v_ in (o1,tv)];u1={k_:v_ for k_,v_ in u1a.items() if not k_.startswith('\t')};n1w=len(u1a)-len(u1);u2={k_.strip('\t'):v_ for k_,v_ in u2.items()}
                if u1: n1=max(n1,nw(list(u1)+[q[1] for q in sup if q[0]!='dz']))
                if u2: m2=max(m2,nw(list(u2)+[q[1] for q in nx_]));bk+=[z for z in u2.values() if z not in bk]
                if u1 or u2: cs=f'｜他书：殆 {n1}、异 {m2}'
            if m2>=3 and not n1: HOT.append((k,last or '',sh(ca[max(0,a0-6):a0]),sh(ca[a0:a1]),sh(tv),sh(ca[a1:a1+6]),n2,m2,'、'.join(bk[:4])));c['他书证异']+=1
            elif n1>=2 and m2<2: c['他书证殆']+=1
            if (m2>=2 or bx or len(ca[a0:a1])==1 and not(0x4e00<=int(ca[a0])<0xa000)) and not n1:
                CD.append(('篇段异',last or '',sh(ca[max(0,a0-6):a0]),sh(ca[a0:a1]),sh(tv),sh(ca[a1:a1+6]),n2,n1,m2,'、'.join(bk[:4]),a0,a1,o1.tobytes(),tv.tobytes(),fa[max(0,a0-2):a0].tobytes(),fa[a1:a1+2].tobytes(),raw if len(raw)==len(tv) else '',n1w))
        if SITES: continue
        c[k]+=1
        if k=='篇段单证' and m2<2 and (max(a1-a0,len(tv))>3) or k=='篇段两存' and not(n2>=2 and n2>s1 and not n1>m2): continue
        rs='；'.join('、'.join(f'《{TT[q]}》'+('（库内）' if q[0]=='dz' else '') for q in list(rd[r])[:4])+(f'等{len(rd[r])}种' if len(rd[r])>4 else '')+'＝'+(rw[r].most_common(1)[0][0] or '∅') for r in sorted(rd,key=lambda r:-len(rd[r]))[:3])
        if sup: rs+='；'+'、'.join(f'《{TT[q]}》' for q in list(sup)[:3])+(f'等{len(sup)}种' if len(sup)>3 else '')+'＝同本'
        out.append((last,f'- {k} {sh(ca[max(0,a0-6):a0]) if a0 else ""}〔{sh(ca[a0:a1])}〕{sh(ca[a1:a1+6]) if a1<len(ca) else ""} ｜{rs}'+cs))
    if SITES:
        z=np.array(SQ)
        if len(z):
            z=z[(z[:,0]>=4)&(z[:,0]+z[:,1]+4<=len(fa))]
            if len(z):
                H4=hashes(fa,4);a_=H4[z[:,0]-4];b_=H4[z[:,0]+z[:,1]];o_=[np.zeros(len(z),np.uint64) for _ in(1,2)]
                for g_ in range(4):
                    for cc_ in(1,2):
                        m_=z[:,cc_]==g_
                        if m_.any(): o_[cc_-1][m_]=cite.mix(a_[m_],b_[m_],g_,0)
                np.savez(f'{S}/work/sites/s{i}.npz',h1=o_[0],h2=o_[1])
        return i,cv,len(z)
    if TEST: return dict(i=i,title=x['title'],n=len(fa),cv=cv,c=dict(c),out=out,CD=CD,same=[(K,G[K]) for K in same],top=sorted(((g[0],round(1000*g[1]/max(1,g[0]),1),g[2],K) for K,g in G.items()),reverse=True)[:12])
    if fix or ins: save(x,hs,bs,arr0,ins,c['乱码'],c['代码字'])
    B_=sorted(((g[0],K) for K,g in G.items() if K not in same),reverse=True);nk=nw([K[1] for _,K in B_ if K[0]!='dz'][:400])
    ws=[dict(code='篇',name=f'篇段互校（{len(B_)} 种书：'+'、'.join('《'+TT[K]+'》' for _,K in B_[:4] if K in TT)+('等' if len(B_)>4 else '')+'）',group='逐段引据',cov=round(cv,4),rate=0,kind='seg',src='',date='',q=None)]
    st=dict(b='D',i=i,title=x['title'],base=x['path'],n=len(fa),c=dict(c),w=ws,path='',hot=HOT,seg=1)
    if CD: pickle.dump((i,x['path'],x['title'],CD,INA),open(f'{S}/work/cand/s{i}.pkl','wb'),4)
    if out:
        rel_='对照/第三方校勘/'+x['path'][len('殆知阁/'):].replace('/README.md','').removesuffix('.md')
        meta=dict(title=x['title']+' 篇段互校',base=x['path'],method='无整部证本，逐篇段与他书相同文字对勘',counts='；'.join(f'{a} {b}' for a,b in c.items() if b))
        bl=[(0,'| 参考书 | 相同文字（字） | 段数 | 每千字异文 | 判定 |\n|---|---|---|---|---|\n'+'\n'.join(f"| {esc(TT.get(K) or K[1])}{'（殆知阁库内）' if K[0]=='dz' else ''} | {G[K][0]} | {G[K][2]} | {1000*G[K][1]/max(1,G[K][0]):.1f} | {'同源，不计票' if K in same else '计票'} |" for _,K in (B_[:40]+sorted(((G[K][0],K) for K in same),reverse=True)[:5])))]
        cur=object();buf=[]
        def fl():
            nonlocal buf
            for q in range(0,len(buf),400): bl.append((0,'\n'.join(buf[q:q+400])))
            buf=[]
        for h,l in out:
            if h!=cur: fl();cur=h;h and bl.append((3,'### '+h))
            buf.append(l)
        fl();fs=write(rel_,x['title']+' 篇段互校',meta,bl);st['path']=fs[0] if len(fs)==1 else rel_+'/README.md'
    return st
if __name__=='__main__' and sys.argv[1] in('sites','sum'):
    t=time.time();TEST=len(sys.argv)>2;SITES=sys.argv[1]=='sites';CT=None
    if not SITES: _c=np.load(S+'/work/cite.npz');CT=cite.Tab(_c['H'],_c['M'],_c['W'])
    SG=group();_q=set(json.load(open(S+'/work/drycov.json')));SG={j_:n_ for j_,n_ in SG.items() if TI[j_] not in _q};print('目标',len(SG),round(time.time()-t),flush=True)
    J=sorted(SG,key=lambda j:-SG[j]);J=[x for k in range(12) for x in J[k:96:12]]+J[96:]   # 最大的几部错开, 免得同时占内存
    if len(sys.argv)>2: J=J[int(sys.argv[2])::int(sys.argv[3])]
    with Pool(4,maxtasksperchild=12) as p: Q=[z for z in p.imap_unordered(one,J,chunksize=1) if z]
    if SITES: print('部',len(Q),'位',sum(q[2] for q in Q),'覆盖字',round(sum(q[1]*D[q[0]]['chars'] for q in Q)/1e6,1),'百万',round(time.time()-t))
    elif len(sys.argv)>2: print(len(Q),round(time.time()-t));pickle.dump(Q,open(S+'/work/segtest.pkl','wb'))
    else:
        M=[q for q in json.load(open(S+'/work/multi.json')) if not q.get('seg')];h={q['i'] for q in M if q['b']=='D'};assert not h&{q['i'] for q in Q}
        json.dump(M+Q,open(S+'/work/multi.json','w'),ensure_ascii=False);c=collections.Counter()
        for q in Q: c.update(q['c'])
        print('篇段互校',len(Q),'部',dict(c),round(time.time()-t))
