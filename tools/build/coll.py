import sys,time,collections,bisect
sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from fp import *
from rapidfuzz.distance import Levenshtein as Lv
from wrt import wr
D=json.load(open(S+'/work/dzg.json'));KR={x['id']:x for x in json.load(open(S+'/work/kr.json'))}
def uniq(h):
    u,i,c=np.unique(h,return_index=True,return_counts=True); m=c==1; return u[m],i[m]
def align(fa,fb,k=8):
    """返回 [(a0,b0,len)] 单调精确匹配段"""
    ua,ia=uniq(hashes(fa,k)); ub,ib=uniq(hashes(fb,k))
    _,x,y=np.intersect1d(ua,ub,assume_unique=True,return_indices=True)
    if not len(x): return []
    a=ia[x];b=ib[y];o=np.argsort(a);a=a[o].astype(np.int64);b=b[o].astype(np.int64)
    br=np.nonzero((np.diff(a-b)!=0)|(np.diff(a)>k))[0]+1
    st=np.concatenate([[0],br]);en=np.concatenate([br,[len(a)]])-1
    A=a[st].tolist();B=b[st].tolist();L=(a[en]-a[st]+k).tolist()
    # 带权最长递增链 (Fenwick)
    n=len(A); rk=np.argsort(np.argsort(B)).tolist(); T=[0]*(n+1);TI=[-1]*(n+1);W=[0]*n;PV=[-1]*n
    for i in range(n):
        r=rk[i];bw=0;bi=-1;j=r
        while j>0:
            if T[j]>bw: bw=T[j];bi=TI[j]
            j&=j-1
        W[i]=bw+L[i];PV[i]=bi;j=r+1
        while j<=n:
            if W[i]>T[j]: T[j]=W[i];TI[j]=i
            j+=j&-j
    i=max(range(n),key=W.__getitem__);ch=[]
    while i>=0: ch.append(i);i=PV[i]
    out=[];ea=eb=0
    for i in reversed(ch):
        a0,b0,l=A[i],B[i],L[i]; d=max(ea-a0,eb-b0,0)
        if d>=l: continue
        a0+=d;b0+=d;l-=d; out.append((a0,b0,l));ea=a0+l;eb=b0+l
    return out
def s_(x): return x.tobytes().decode('utf-32-le')
def diff(fa,fb,BIG=1500):
    """[(a0,a1,b0,b1)] 差异块; 首尾未对齐部分标 big"""
    M=align(fa,fb); R=[]
    if not M: return None,0
    eq=sum(m[2] for m in M); pa=pb=0
    for a0,b0,l in M+[(len(fa),len(fb),0)]:
        x,y=a0-pa,b0-pb
        if x or y:
            if x and y and max(x,y)<=BIG:
                for op in Lv.opcodes(s_(fa[pa:a0]),s_(fb[pb:b0])):
                    if op.tag=='equal': eq+=op.src_end-op.src_start
                    else: R.append((pa+op.src_start,pa+op.src_end,pb+op.dest_start,pb+op.dest_end))
            else: R.append((pa,a0,pb,b0))
        pa,pb=a0+l,b0+l
    return R,eq
def learn(r):
    ca,fa=cps(body(D[r['i']]));cb,fb=cps(body(KR[r['k']])); R,eq=diff(fa,fb)
    if not R: return None
    C=collections.Counter()
    for a0,a1,b0,b1 in R:
        if a1-a0==b1-b0<=2:
            for x,y in zip(fa[a0:a1].tolist(),fb[b0:b1].tolist()): C[x,y]+=1
    return C,np.unique(fa,return_counts=True),len(R),eq,len(fa),len(fb)

F[0x3013]=0x3013;F[0xe000:0xf900]=0x3013;F[0x25a1]=0x25a1
FANG=ord('防')
AX=set(F[0x3400:0x4dc0].tolist())|set(F[0x20000:0x323b0].tolist())
XT=set(map(ord,'綵憍'))
NOF=set(map(ord,'坊妨房访放方防备堤'))
def filesof(x):
    p=OUT+'/'+x['path']; d=os.path.dirname(p)
    return [p] if x['files']==1 else [d+'/'+f for f in sorted(os.listdir(d)) if f!='README.md']
def loadD(x):
    hs=[];bs=[]
    for f in filesof(x):
        s=open(f,encoding='utf8',newline='').read(); i=s.index('\n---\n\n')+6; j=s.find('\n\n',i); j=len(s) if j<0 else j+2
        hs.append(s[:j]);bs.append(s[j:])
    return hs,bs
_z=np.load(S+'/work/bg.npz'); BK,BV=_z['k'],_z['v']
def bgf(a,b):
    a,b=int(a),int(b)
    if not(0x3400<a<0x9fff and 0x3400<b<0x9fff): return 0.
    k=np.uint32((a&0x7fff)*32768+(b&0x7fff));i=np.searchsorted(BK,k); return float(BV[i]) if i<len(BK) and BK[i]==k else 0.
def ipos(pos,fa,a0,c):
    '补字落点: 前后字之间若隔标点/换行, 用二字组频率判断归前还是归后'
    if a0==0: return int(pos[0])
    if a0>=len(pos): return int(pos[-1])+1
    if pos[a0]-pos[a0-1]>1 and bgf(c,fa[a0])>=bgf(fa[a0-1],c): return int(pos[a0])
    return int(pos[a0-1])+1
def addm(h,k,n):
    if not n: return h
    m=re.search(rf'\n{k}: (\d+)\n',h); return h.replace(m[0],f'\n{k}: {int(m[1])+n}\n') if m else h.replace('\n---\n',f'\n{k}: {n}\n---\n',1)
PU=re.compile('[\ue000-\uf8ff]')
def ispu(c): return 0xe000<=int(c)<0xf900
def save(x,hs,bs,a,ins,nf,nd=0):
    t=a.tobytes().decode('utf-32-le');ins.sort(key=lambda z:z[0]);q=0;j=0
    for f,h,b in zip(filesof(x),hs,bs):
        e=q+len(b);o=[];c=q
        while j<len(ins) and (ins[j][0]<e or f==filesof(x)[-1]): p,z=ins[j];p=max(p,c);o.append(t[c:p]);o.append(z);c=p;j+=1
        o.append(t[c:e]); open(f,'w',encoding='utf8',newline='').write(addm(addm(addm(h,'repaired',nf),'restored',len(ins)),'decoded',nd)+''.join(o)); q=e
def heads(t,pos):
    r=[(m.start(),m[1]) for m in re.finditer(r'^#{2,6} (.*)$',t,re.M)]
    return [(int(np.searchsorted(pos,a)),b) for a,b in r]
def sh(a,lim=60):
    s=PU.sub('〓',a.tobytes().decode('utf-32-le'))
    return '∅' if not s else s if len(s)<=lim else f'{s[:12]}……{s[-12:]}（{len(s)}字）'
def work(r):
    x=D[r['i']];y=KR[r['k']]
    hs,bs=loadD(x); t=''.join(bs); a=np.frombuffer(t.encode('utf-32-le'),np.uint32).copy(); fa=F[a]; pos=np.nonzero(fa)[0]; ca=a[pos].copy();fa=fa[pos]
    tb=re.sub(r'&KR\d+;','〓',body(y)); cb,fb=cps(tb)
    R,eq=diff(fa,fb)
    if R is None: return None
    st=dict(eq=eq,la=len(fa),lb=len(fb),sub=0,dz_miss=0,kr_miss=0,big=0,fang=0,fill=0,ins=0,pua=0);ins=[]
    H=heads(t,pos); hi=0; out=[]; last=None; fix=0
    sA={r_[0] for r_ in R};sE={r_[1] for r_ in R}
    for a0,a1,b0,b1 in R:
        n,m=a1-a0,b1-b0
        ap=n and all(map(ispu,ca[a0:a1]))
        if ap and m==0: continue
        if m and all(c==0x3013 for c in fb[b0:b1].tolist()) and n<=m+1: continue
        while hi<len(H) and H[hi][0]<=a0: last=H[hi][1]; out.append((0,'')) if 0 else None; hi+=1
        if n==1 and m==1 and fa[a0]==FANG and (int(fb[b0]) in AX or int(cb[b0]) in XT) and int(fb[b0]) not in NOF:
            k='乱码';st['fang']+=1;fix=1; a[pos[a0]]=ord(wr(chr(cb[b0])))
        elif ap and n==1 and m==1 and a0 not in sE and a1 not in sA and fb[b0] not in(0x3013,0x25a1,0x3007,0x4e28): k='代码字';st['pua']+=1;fix=1;a[pos[a0]]=ord(wr(chr(cb[b0])))
        elif n==0 and m==1 and cb[b0]>0xffff: k='已补';st['ins']+=1;ins.append((ipos(pos,fa,a0,fb[b0]),wr(chr(cb[b0]))))
        elif max(n,m)>60: k='大段';st['big']+=1
        elif n==0: k='殆缺';st['dz_miss']+=1
        elif m==0: k='京缺';st['kr_miss']+=1
        elif ap or all(c==0x25a1 for c in fa[a0:a1].tolist()): k='殆阙字';st['fill']+=1
        else: k='异文';st['sub']+=1
        out.append((last,k,f'{sh(ca[max(0,a0-6):a0])if a0 else ""}〔{sh(ca[a0:a1])}｜{sh(cb[b0:b1])}〕{sh(ca[a1:a1+6]) if a1<len(ca) else ""}'))
    if fix or ins: save(x,hs,bs,a,ins,st['fang'],st['pua'])
    st['cov_dz']=round(eq/max(1,len(fa)),4);st['cov_kr']=round(eq/max(1,len(fb)),4)
    rel='对照/校勘记/'+x['path'][len('殆知阁/'):].replace('/README.md','.md')
    meta=dict(title=x['title']+' 校勘记',relation=r['rel'],daizhige=x['path'],kanripo=y['path'],kanripo_id=y['id'],kanripo_title=y['title'],base_edition=y['base'],coverage_daizhige=st['cov_dz'],coverage_kanripo=st['cov_kr'],variants=st['sub'],missing_in_daizhige=st['dz_miss'],missing_in_kanripo=st['kr_miss'],long_blocks=st['big'],repaired=st['fang'],restored=st['ins'])
    bl=[(0,f'殆知阁《{esc(x["title"])}》 ⇄ Kanripo {y["id"]}《{esc(y["title"])}》（底本 {y["base"] or "未注"}）')]
    cur=object();buf=[]
    def fl():
        nonlocal buf
        for i in range(0,len(buf),400): bl.append((0,'\n'.join(buf[i:i+400])))
        buf=[]
    for h,k,l in out:
        if h!=cur:
            fl();cur=h
            if h: bl.append((3,'### '+h))
        buf.append(f'- {k} {l}')
    fl()
    fs=write(rel[:-3],x['title']+' 校勘记',meta,bl)
    st.update(i=r['i'],k=r['k'],rel=r['rel'],path=fs[0] if len(fs)==1 else rel[:-3]+'/README.md'); return st
if __name__=='__main__':
    B=json.load(open(S+'/work/best.json')); 
    if len(sys.argv)>1: B=B[::int(sys.argv[1])]
    B.sort(key=lambda b:-D[b['i']]['chars']); t=time.time(); Q=[]
    with Pool(4) as p:
        for z in p.imap_unordered(work,B,chunksize=1):
            if z: Q.append(z)
    json.dump(Q,open(S+'/work/coll.json','w'))
    print(len(Q),{k:sum(q[k] for q in Q) for k in('eq','la','lb','sub','dz_miss','kr_miss','big','fang','ins','fill','pua')},round(time.time()-t))
