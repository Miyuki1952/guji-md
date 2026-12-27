import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import bz2,re,collections,json,pickle
from match import nt
S='/tmp/claude-0/s/904275036739/scratchpad/'
NS=collections.Counter();P=[];off=[];last=None
D=json.load(open(S+'work/dzg.json'));K=json.load(open(S+'work/kr.json'))
want={nt(x['title']) for x in D}|{nt(x['title']) for x in K if x['chars']};want={w for w in want if len(w)>=2}
cache={}
for l in bz2.open(S+'src/ws/idx.bz2','rt',encoding='utf8'):
    o,i,t=l.rstrip('\n').split(':',2);o=int(o)
    if o!=last: off.append(o);last=o
    p=t.split(':',1)[0] if ':' in t else ''
    NS[p if p in('Page','Index','Author','Template','Category','Wikisource','MediaWiki','Portal','Module','Translation','Help','File') else 'main']+=1
    if ':' in t and p in('Page','Index','Author','Template','Category','Wikisource','MediaWiki','Portal','Module','Translation','Help','File'): continue
    r=re.sub(r'[ _]?\(.*?\)','',t.split('/')[0])
    if r not in cache: cache[r]=nt(r) in want
    if cache[r]: P.append((o,t))
off.sort();nx=dict(zip(off,off[1:]));B=sorted({o for o,_ in P});sz=sum(nx.get(o,o)-o for o in B)
G=[]
for o in B:
    e=nx.get(o)
    if e is None: continue
    if G and o-G[-1][1]<300000: G[-1][1]=e
    else: G.append([o,e])
print(NS.most_common(),'\n匹配页',len(P),'书',len({t.split('/')[0] for _,t in P}),'块',len(B),'MB',sz/1e6,'合并区间',len(G),sum(b-a for a,b in G)/1e6)
pickle.dump((P,B,nx,G),open(S+'src/ws/plan.pkl','wb'))
