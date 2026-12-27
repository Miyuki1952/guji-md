from pua2 import *
N,L=pickle.load(open(S+'/work/pua.pkl','rb'))
C1={}
for i,C,_ in L:
    d=collections.defaultdict(collections.Counter)
    for (x,z),n in C.items():
        if z not in '∅〓': d[x][fo(z)]+=n
    if d: C1[i]=d
def mk(I):
    G=collections.defaultdict(collections.Counter)
    for i in I:
        for x,c in C1[i].items(): 
            for z,n in c.items(): G[x][z]+=min(n,20)
    return {x:(c.most_common(1)[0][0],c.most_common(1)[0][1]/sum(c.values()),sum(c.values())) for x,c in G.items()}
def score(i,M):
    r=t=0
    for x,c in C1[i].items():
        if x in M and M[x][2]>=3:
            n=min(sum(c.values()),20);t+=n;r+=n*c[M[x][0]]/sum(c.values())
    return r,t
# EM 聚类
K=int(sys.argv[1]) if len(sys.argv)>1 else 4
grp={i:0 for i in C1};Ms=[mk(C1)]
for k in range(1,K):
    # 以最不合群的书起新类
    bad=[i for i in C1 if (lambda q:q[1]>=15 and q[0]/q[1]<.5)(max((score(i,M) for M in Ms),key=lambda q:q[0]/max(q[1],1)))]
    if len(bad)<5: break
    s=max(bad,key=lambda i:len(C1[i]));Ms.append(mk([s]))
    for it in range(8):
        new={i:max(range(len(Ms)),key=lambda g:(score(i,Ms[g])[0])) for i in C1}
        if new==grp: break
        grp=new;Ms=[mk([i for i in C1 if grp[i]==g]) for g in range(len(Ms))]
for g,M in enumerate(Ms):
    I=[i for i in C1 if grp[i]==g];q=[score(i,M) for i in I];print('组',g,'书',len(I),'一致率',round(sum(a for a,_ in q)/max(1,sum(b for _,b in q)),4),'处数',sum(sum(N[i].values()) for i in I),collections.Counter(D[i]['cat'] for i in I).most_common(6),[(f'{ord(x):x}',m[0]) for x,m in sorted(M.items(),key=lambda z:-z[1][2])[:14]])
    v=np.array([a/b for a,b in q if b>=5]);print('   各书一致率分布',np.histogram(v,[0,.3,.5,.7,.8,.9,.95,1.01])[0])
pickle.dump((grp,Ms),open(S+'/work/pua_g.pkl','wb'))
u=[i for i in N if i not in C1];print('无对齐的书',len(u),sum(sum(N[i].values()) for i in u),collections.Counter(D[i]['cat'] for i in u).most_common(8))
