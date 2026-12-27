# 他校引擎: 以 (左文,右文,间隔) 哈希检索全库, 返回中间文字按书统计
import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import coll
from coll import *
from match import nt
import pickle
from multiprocessing import Pool
C1=np.uint64(0xC2B2AE3D27D4EB4F);C2=np.uint64(0x165667B19E3779F9)
def roll(f,k): return hashes(f,k)
def mix(hl,hr,g,cfg):
    with np.errstate(over='ignore'):
        h=(hl*C1)^((hr+np.uint64(cfg*16+g+1))*C2);h^=h>>np.uint64(29);h*=C1;return h^(h>>np.uint64(32))
CFG={0:(4,4),1:(6,2),2:(2,6)}
_M=(1<<64)-1;_c1=int(C1);_c2=int(C2)
def mix1(hl,hr,g,cfg=0):
    '标量版 mix'
    h=((hl*_c1)&_M)^(((hr+cfg*16+g+1)*_c2)&_M);h^=h>>29;h=(h*_c1)&_M;return h^(h>>32)
def ctx(f,p,g,cfg):
    "f 中位置数组 p(中间起点), 间隔 g -> 哈希; 越界为 0"
    l,r=CFG[cfg];ok=(p>=l)&(p+g+r<=len(f));o=np.zeros(len(p),np.uint64)
    if len(f)<l+r: return o
    HL=roll(f,l);HR=roll(f,r);q=p[ok];o[ok]=mix(HL[q-l],HR[q+g],g,cfg);return o
def packs(f,p,g):
    o=np.zeros(len(p),np.uint64)
    for i in range(g): o=o*np.uint64(1<<21)+f[p+i].astype(np.uint64)+np.uint64(0)
    return o
def pk(b):
    o=0
    for c in b: o=o*(1<<21)+int(c)
    return o
def unpk(v,g): return ''.join(chr((int(v)>>(21*(g-1-i)))&0x1fffff) for i in range(g))
WORKS=None
def works():
    W=[(x['id'],nt(x['title']),x['title'],('kr',x['id'])) for x in KR.values() if x.get('chars')]
    for k,n in(('gj','古今圖書集成'),('yl','永樂大典')): W.append((k,nt(n),n,('wit',k)))
    return W
def text(w):
    if w[3][0]=='kr': return [cps(re.sub(r'&KR\d+;','〓',body(KR[w[3][1]])))[1]]
    V=pickle.load(open(f'{S}/wit/{w[3][1]}.pkl','rb'));V.sort(key=lambda z:(z[0],z[1]));o=[];b=[];n=0
    for z in V:
        b.append(z[2]);n+=len(z[2])
        if n>8e6: o.append(cps(re.sub(r'\d{3,}','〓','\n'.join(b)))[1]);b=[];n=0
    if b: o.append(cps(re.sub(r'\d{3,}','〓','\n'.join(b)))[1])
    return o
def scan(wi):
    R=[]
    for f in text(WORKS[wi]):
        n=len(f)
        if n<10: continue
        ck={k:roll(f,k) for k in {x for c,_ in PS for x in CFG[c]}}
        for cfg,g in PS:
            l,r=CFG[cfg];m=n-l-g-r+1
            if m<=0: continue
            for s in range(0,m,4000000):
                e=min(m,s+4000000);h=mix(ck[l][s:e],ck[r][s+l+g:e+l+g],g,cfg)
                j=(h>>np.uint64(35)).astype(np.int64);c=np.nonzero((BM[j>>3]>>(j&7).astype(np.uint8))&1)[0]
                if not len(c): continue
                hc=h[c];i=np.searchsorted(QH,hc);i[i==len(QH)]=0;ok=QH[i]==hc;c=c[ok]
                if not len(c): continue
                mid=packs(f,(c+s+l),g);a=np.unique(np.stack([hc[ok],mid],1),axis=0);R.append(a)
    if not R: return wi,None
    return wi,np.unique(np.concatenate(R),axis=0)
def run(Q,ps):
    "Q: 哈希数组; 返回 (h,mid,work) 三列, 按 h 排序"
    global QH,BM,WORKS,PS
    QH=np.unique(Q);QH=QH[QH>0];PS=ps;BM=np.zeros(1<<26,np.uint8);j=(QH>>np.uint64(35)).astype(np.int64);np.bitwise_or.at(BM,j>>3,(1<<(j&7)).astype(np.uint8));WORKS=works()
    o=sorted(range(len(WORKS)),key=lambda i:-(KR[WORKS[i][0]]['chars'] if WORKS[i][3][0]=='kr' else 1e9));H=[];M=[];W=[]
    with Pool(4) as p:
        for wi,a in p.imap_unordered(scan,o,chunksize=2):
            if a is not None: H.append(a[:,0]);M.append(a[:,1]);W.append(np.full(len(a),wi,np.int32))
    H=np.concatenate(H);M=np.concatenate(M);W=np.concatenate(W);s=np.argsort(H,kind='stable');return H[s],M[s],W[s]
REL=collections.defaultdict(set)
for r in json.load(open(S+'/work/rel.json')): REL[r['i']].add(r['k'])
class Tab:
    def __init__(s,H,M,W): s.H,s.M,s.W=H,M,W;s.w=works()
    def excl(s,i):
        t=nt(D[i]['title']);c=D[i]['cat']
        return {j for j,w in enumerate(s.w) if w[0] in REL[i] or w[1]==t or (len(t)>=2 and (t in w[1] or (len(w[1])>=2 and w[1] in t))) or (w[0]=='gj' and '图书集成' in c) or (w[0]=='yl' and '永乐大典' in D[i]['title'])}
    def get(s,h,ex):
        "-> {mid: {题名键: 书名}}"
        o=collections.defaultdict(dict)
        if not h: return o
        h=np.uint64(h);a=int(s.H.searchsorted(h,'left'))
        if a>=len(s.H) or s.H[a]!=h: return o
        b=int(s.H.searchsorted(h,'right'))
        for m,w in zip(s.M[a:b].tolist(),s.W[a:b].tolist()):
            if w not in ex: o[m].setdefault(s.w[w][1],s.w[w][2])
        return o
if __name__=='__main__':
    t=time.time();fs=sorted(os.listdir(S+'/work/sites'));Z=[np.load(S+'/work/sites/'+f) for f in fs];Q=np.concatenate([z for x in Z for z in(x['h1'],x['h2'])]);print('查询',len(Q),'部',len(fs))
    H,M,W=run(Q,[(0,g) for g in range(4)]);np.savez(S+'/work/cite.npz',H=H,M=M,W=W);print('命中',len(H),'涉及上下文',len(np.unique(H)),'/',len(np.unique(Q)),round(time.time()-t),'秒')
