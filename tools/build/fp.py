import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from common import *
import numpy as np,time
from multiprocessing import Pool
F=np.load(S+'/work/fold.npy')
CM=re.compile(r'<!--.*?-->')
def body(x):
    p=OUT+'/'+x['path']; d=os.path.dirname(p)
    fs=[p] if x['files']==1 else [d+'/'+f for f in sorted(os.listdir(d)) if f!='README.md']
    o=[]
    for f in fs:
        s=open(f,encoding='utf8',newline='').read().split('\n---\n\n',1)[1]; o.append(s.split('\n\n',1)[1] if '\n\n' in s else '')
    return CM.sub('','\n'.join(o))
def cps(t):
    a=np.frombuffer(t.encode('utf-32-le'),np.uint32); f=F[a]; m=f>0
    return a[m],f[m]
P=np.uint64(0x9E3779B97F4A7C15)
def hashes(f,k=8):
    if len(f)<k: return np.zeros(0,np.uint64)
    h=np.zeros(len(f)-k+1,np.uint64); f=f.astype(np.uint64)
    with np.errstate(over='ignore'):
        for i in range(k): h=h*P+f[i:len(f)-k+1+i]+np.uint64(1)
        h^=h>>np.uint64(29); h*=np.uint64(0xBF58476D1CE4E5B9); h^=h>>np.uint64(32)
    return h
def w(x):
    h=hashes(cps(body(x))[1]); return np.unique(h[h%np.uint64(32)==0])
if __name__=='__main__':
    t=time.time(); D=json.load(open(S+'/work/dzg.json')); K=[x for x in json.load(open(S+'/work/kr.json')) if x['chars']]
    with Pool(4) as p: H=p.map(w,D+K,chunksize=16)
    print('hash',time.time()-t); nd=len(D)
    n=np.array([len(h) for h in H]); hk=np.concatenate(H[nd:]); ik=np.repeat(np.arange(len(K)),n[nd:]); o=np.argsort(hk,kind='stable'); hk=hk[o];ik=ik[o].astype(np.int64)
    print(len(hk),n[:nd].sum(),time.time()-t)
    cnt={}; res=[]
    for i in range(nd):
        h=H[i]
        if not len(h): continue
        a=np.searchsorted(hk,h,'left');b=np.searchsorted(hk,h,'right');c=b-a; m=(c>0)&(c<=60); a=a[m];c=c[m]
        if not len(a): continue
        idx=np.repeat(a-np.concatenate([[0],np.cumsum(c)[:-1]]),c)+np.arange(c.sum())
        q=np.bincount(ik[idx],minlength=0); nz=np.nonzero(q)[0]
        for k in nz:
            s=int(q[k]);
            if s>=2 and (s/len(h)>=.05 or s/n[nd+k]>=.05): res.append((i,int(k),s,round(s/len(h),4),round(s/int(n[nd+k]),4)))
    json.dump(dict(pairs=res,n=n.tolist(),K=[x['id'] for x in K]),open(S+'/work/pairs.json','w')); print('pairs',len(res),time.time()-t)
