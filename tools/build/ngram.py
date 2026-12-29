# 5 字左右短语在全库出现的书数: 判断读法是否成文
from cite import *
import cite,glob
def sc(wi):
    R=[]
    for _r,f in text(cite.WORKS[wi]):
        for L in LS:
            if len(f)<L: continue
            for s in range(0,len(f)-L+1,4000000):
                h=hashes(f[s:s+4000000+L-1],L)
                with np.errstate(over='ignore'): h=(h^np.uint64(L))*C1;h^=h>>np.uint64(31)
                j=(h>>np.uint64(35)).astype(np.int64);c=(BM_[j>>3]>>(j&7).astype(np.uint8))&1;h=h[c==1]
                if len(h): i=np.searchsorted(QH_,h);i[i==len(QH_)]=0;R.append(np.unique(i[QH_[i]==h]))
    return np.unique(np.concatenate(R)) if R else None
def key(b):
    f=np.frombuffer(b,np.uint32);h=hashes(f,len(f))
    with np.errstate(over='ignore'): h=(h^np.uint64(len(f)))*C1;h^=h>>np.uint64(31)
    return int(h[0])
def count(P):
    "短语(bytes utf-32 折叠) 列表 -> 书数"
    global QH_,BM_,LS
    U=list(set(P));K=np.array([key(b) for b in U],np.uint64);QH_=np.unique(K);LS=sorted({len(b)//4 for b in U});BM_=np.zeros(1<<26,np.uint8);j=(QH_>>np.uint64(35)).astype(np.int64);np.bitwise_or.at(BM_,j>>3,(1<<(j&7)).astype(np.uint8));cite.WORKS=works(False);n=np.zeros(len(QH_),np.int32)
    o=sorted(range(len(cite.WORKS)),key=lambda i:-(KR[cite.WORKS[i][0]]['chars'] if cite.WORKS[i][3][0]=='kr' else 1e9))
    with Pool(4) as p:
        for a in p.imap_unordered(sc,o,chunksize=2):
            if a is not None: n[a]+=1
    return dict(zip(U,n[np.searchsorted(QH_,K)].tolist()))
if __name__=='__main__':
    C=[(i,p,t,c) for f in glob.glob(S+'/work/cand/*.pkl') for i,p,t,cs,_ in [pickle.load(open(f,'rb'))] for c in cs];print('候选',len(C))
    P=[c[14]+v+c[15] for *_,c in C for v in(c[12],c[13])];t=time.time();N=count(P);pickle.dump([(i,p,ti,c,N[c[14]+c[12]+c[15]],N[c[14]+c[13]+c[15]]) for i,p,ti,c in C],open(S+'/work/cand.pkl','wb'),4);print(round(time.time()-t),'秒')
