from pua import *
import pickle,random
fo=lambda z:z if z=='∅' or not F[ord(z)] else chr(F[ord(z)])
def build(L,mn=4,sh_=.9):
    G=collections.defaultdict(collections.Counter);bk=collections.defaultdict(list)
    for i,C,_ in L:
        t=collections.defaultdict(collections.Counter)
        for (x,z),n in C.items():
            if z!='〓': t[x][fo(z)]+=n
        for x,c in t.items(): G[x].update(c);bk[x].append(max(c,key=c.get))
    M={}
    for x,c in G.items():
        e=c.pop('∅',0);n=sum(c.values())
        if not n: continue
        z,k=c.most_common(1)[0];M[x]=(z,k,n,e,sum(b==z for b in bk[x] if b!='∅')/max(1,sum(b!='∅' for b in bk[x])),len(bk[x]))
    return M
ok=lambda m,mn=4,s=.9:m[1]>=mn and m[1]/m[2]>=s and m[3]<=.35*(m[2]+m[3]) and m[4]>=.8
if __name__=='__main__':
    with Pool(4) as p:
        N={i:c for i,c in p.imap_unordered(cnt,range(len(D)),chunksize=32) if c};L=p.map(learnp,[i for i in N if i in KC],chunksize=4)
    pickle.dump((N,L),open(S+'/work/pua.pkl','wb'));T=collections.Counter();[T.update(c) for c in N.values()];random.seed(7);random.shuffle(L);h=len(L)//2
    A=build(L[:h])
    for mn,s in((2,.8),(4,.8),(4,.9),(8,.9),(8,.95)):
        r=w=0;W=collections.Counter()
        for i,C,_ in L[h:]:
            for (x,z),n in C.items():
                if x in A and ok(A[x],mn,s) and z not in'∅〓':
                    if fo(z)==A[x][0]: r+=n
                    else: w+=n;W[A[x][0]+fo(z)]+=n
        print(mn,s,'准确',round(r/(r+w),5),r,w,W.most_common(25))
    M=build(L);K={x:m for x,m in M.items() if ok(m)};print('可解码',len(K),'种',sum(T[x] for x in K),'处 /',sum(T.values()))
    print('未收大户:')
    for x,n in [(x,n) for x,n in T.most_common() if x not in K][:24]:
        ex=[]
        for i in random.sample([i for i in N if x in N[i]],min(3,sum(x in c for c in N.values()))):
            t=raw(i);j=t.find(x);ex.append(t[max(0,j-7):j+8].replace('\n','|').replace(x,'◆'))
        print(f'{ord(x):x}',n,M.get(x),ex)
