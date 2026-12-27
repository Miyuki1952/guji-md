import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import coll
from coll import *
from multiprocessing import Pool
P=re.compile('[\ue000-\uf8ff]')
B=json.load(open(S+'/work/best.json'));KC={b['i']:b['k'] for b in B}
def cnt(i): return i,collections.Counter(P.findall(body(D[i])))
def raw(i):
    # 未经补字的源文
    t=open(f"{S}/dzg/r/{D[i]['id']}",'rb').read()
    for e in('utf-8-sig','gb18030'):
        try: return t.decode(e)
        except UnicodeDecodeError: pass
    return t.decode('utf8','replace')
def learnp(i):
    t=raw(i);a=np.frombuffer(t.encode('utf-32-le'),np.uint32);pu=(a>=0xe000)&(a<=0xf8ff);f=F[a].copy();f[pu]=a[pu]
    keep=f>0;fa=f[keep];cb,fb=cps(body(KR[KC[i]]));R,eq=diff(fa,fb);C=collections.Counter()
    for a0,a1,b0,b1 in R or []:
        if a1-a0==b1-b0<=3:
            for x,y,z in zip(fa[a0:a1].tolist(),fb[b0:b1].tolist(),sh(cb[b0:b1])):
                if 0xe000<=x<=0xf8ff: C[chr(x),z]+=1
        elif b0==b1:
            for x in fa[a0:a1].tolist():
                if 0xe000<=x<=0xf8ff: C[chr(x),'∅']+=1
    return i,C,eq
if __name__=='__main__':
    with Pool(4) as p:
        N={i:c for i,c in p.imap_unordered(cnt,range(len(D)),chunksize=32) if c}
        T=collections.Counter();[T.update(c) for c in N.values()]
        print('含私用区的书',len(N),'处数',sum(T.values()),'代码种',len(T));print([(D[i]['title'],D[i]['cat'],sum(c.values())) for i,c in sorted(N.items(),key=lambda z:-sum(z[1].values()))[:15]])
        L=p.map(learnp,[i for i in N if i in KC],chunksize=4)
    G=collections.defaultdict(collections.Counter);BK=collections.defaultdict(lambda:collections.defaultdict(collections.Counter))
    for i,C,e in L:
        for (x,z),n in C.items(): G[x][z]+=n;BK[x][i][z]+=n
    json.dump({x:dict(c) for x,c in G.items()},open(S+'/work/pua_raw.json','w'),ensure_ascii=False)
    print('学到',len(G))
    for x,n in T.most_common(60): print(f'{ord(x):x} {n}',G[x].most_common(4),end=' ; ')
