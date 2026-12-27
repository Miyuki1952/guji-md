import bz2,re,collections,subprocess,pickle,os
from concurrent.futures import ThreadPoolExecutor as T
W='/tmp/claude-0/s/904275036739/scratchpad/src/pg2/';U='https://dumps.wikimedia.org/zhwikisource/20261201/zhwikisource-20261201-pages-articles-multistream.xml.bz2'
B=set();offs=set()
for l in bz2.open(W+'../ws/idx.bz2','rt',encoding='utf8'):
    o,i,t=l.rstrip('\n').split(':',2);o=int(o);offs.add(o)
    if t.startswith('Page:') and not t.startswith(('Page:Sibu','Page:Gujin','Page:永樂','Page:文淵閣四庫全書 ')): B.add(o)
offs=sorted(offs);nx=dict(zip(offs,offs[1:]));G=[]
for o in sorted(B):
    if G and o-G[-1][1]<200000 and nx[o]-G[-1][0]<12e6: G[-1][1]=nx[o]
    else: G.append([o,nx[o]])
pickle.dump((sorted(B),nx,G),open(W+'plan.pkl','wb'));print(len(B),len(G),sum(b-a for a,b in G)/1e6)
def g(r):
    a,b=r;f=f'{W}{a}'
    for k in range(5):
        if os.path.exists(f) and os.path.getsize(f)==b-a: return 1
        subprocess.run(['curl','-sf','-m','300','--retry','3','--retry-delay','8','-r',f'{a}-{b-1}','-o',f,U])
    return 0
with T(2) as p: print('done',sum(p.map(g,G)),len(G))
