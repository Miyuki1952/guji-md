import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
import glob,random
from multiprocessing import Pool
def txt(d):
    o=[]
    for f in sorted(glob.glob(d+'/*_*.txt')):
        if f.endswith('_ext.txt'):continue
        o.append('\n'.join(l for l in open(f,encoding='utf8',errors='replace').read().split('\n') if not re.match(r'^(#|\s*:[A-Z])',l)))
    return re.sub(r'&KR\d+;','〓',re.sub(r'<[^>]*>','','\n'.join(o)))
def one(d):
    n=os.path.basename(d);id,b=n.split('~')[0].split('@')
    a=cps(txt(f'{S}/kr/{id}'));z=cps(txt(d))
    if len(z[1])<50: return b,'空',None
    R,eq=diff(a[1],z[1])
    if not R: return b,'同' if eq else '不对',(0,eq)
    return b,'有',(sum(max(r[1]-r[0],r[3]-r[2])<=4 for r in R),eq,sum(1 for r in R if max(r[1]-r[0],r[3]-r[2])<=4 and not (z[1][r[2]:r[3]]==0x3013).any() and not (a[1][r[0]:r[1]]==0x3013).any()))
if __name__=='__main__':
    L=[d for d in glob.glob(S+'/src/br2/*') if KR.get(os.path.basename(d).split('@')[0],{}).get('chars',0)<200000];random.seed(1)
    g=collections.defaultdict(list)
    for d in L: g[d.split('@')[1].split('~')[0]].append(d)
    P=[d for v in g.values() for d in random.sample(v,min(25,len(v)))]
    r=collections.defaultdict(list)
    with Pool(3) as p:
        for b,k,s in p.imap_unordered(one,P): r[b].append((k,s))
    for b,v in r.items(): print(b,collections.Counter(k for k,_ in v),[(s[0],s[2],s[1],) for k,s in v if k=='有'][:9])
