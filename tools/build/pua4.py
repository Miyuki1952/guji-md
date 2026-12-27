from pua3 import *
import math
M0=Ms[0]
def ag(i): r,t=score(i,M0);return (r/t if t else 0),t
A=[i for i in C1 if ag(i)[1]>=5 and ag(i)[0]>=.9];X=[i for i in C1 if ag(i)[1]>=5 and ag(i)[0]<.6];mid=[i for i in C1 if i not in set(A)|set(X)]
print('甲表',len(A),'非甲',len(X),'其余',len(mid))
def nb(P,Q):
    p=collections.Counter();q=collections.Counter()
    for i in P: p.update(set(N[i]))
    for i in Q: q.update(set(N[i]))
    a,b=len(P),len(Q);return lambda i:sum(max(-3,min(3,math.log((p[x]+.3)/(a+1))-math.log((q[x]+.3)/(b+1)))) for x in N[i])
random.seed(1);random.shuffle(A);random.shuffle(X);f=nb(A[::2],X[::2])
for th in(0,2,4,6): print('分类阈',th,'甲召回',round(np.mean([f(i)>th for i in A[1::2]]),3),'误收非甲',round(np.mean([f(i)>th for i in X[1::2]]),3),len(X[1::2]))
def mp(I,mn=3,s=.9):
    G=collections.defaultdict(collections.Counter);E=collections.Counter();B=collections.defaultdict(set)
    for i,C,_ in L:
        if i in I:
            for (x,z),n in C.items():
                if z=='∅': E[x]+=n
                elif z not in '〓□丨': G[x][fo(z)]+=n;B[x].add(i)
    R={}
    for x,c in G.items():
        n=sum(c.values());z,k=c.most_common(1)[0]
        if n>=mn and k/n>=s and E[x]<=.35*(n+E[x]): R[x]=(z,k,n,len(B[x]))
    return R
if __name__=='__main__':
    T1=mp(set(A[::2]));te=set(A[1::2])
    for mn,s in((3,.9),(5,.9),(10,.9),(3,.97)):
        r=w=0;W=collections.Counter();bc=collections.defaultdict(lambda:[0,0])
        for i,C,_ in L:
            if i in te:
                for (x,z),n in C.items():
                    if x in T1 and T1[x][2]>=mn and T1[x][1]/T1[x][2]>=s and z not in'∅〓□丨':
                        g=fo(z)==T1[x][0];r+=n*g;w+=n*(not g);bc[x][0]+=n*g;bc[x][1]+=n*(not g)
                        if not g: W[T1[x][0]+fo(z)]+=n
        bad=[x for x,(a,b) in bc.items() if b>a];print(mn,s,'码',len(T1),'逐处一致',round(r/(r+w),4),r,w,'| 整码学错',len(bad),'/',len(bc),[(T1[x][0],bc[x]) for x in bad][:12]);print('  不一致:',W.most_common(24))
    f=nb(A,X);TB=mp(set(A));U=[i for i in N if i not in set(A)|set(X)];S2=[i for i in U if f(i)>4 and not(i in C1 and ag(i)[1]>=3 and ag(i)[0]<.6)]
    use=A+S2;print('采用书',len(A),'+分类',len(S2),'码表',len(TB),'可解',sum(n for i in use for x,n in N[i].items() if x in TB),'/',sum(sum(c.values()) for c in N.values()))
    print(collections.Counter(D[i]['cat'] for i in S2).most_common(8))
    pickle.dump((set(use),TB,set(A)),open(S+'/work/pua_tab.pkl','wb'));random.seed(9)
    for i in random.sample([i for i in S2 if i not in C1],12):
        t=raw(i);xs=[m.start() for m in P.finditer(t) if m[0] in TB][:200]
        if xs: j=random.choice(xs);print(D[i]['title'],t[max(0,j-9):j].replace('\n','|')+'〔'+TB[t[j]][0]+'〕'+t[j+1:j+9].replace('\n','|'))
