import pickle,subprocess,os,sys
from concurrent.futures import ThreadPoolExecutor as T
W='/tmp/claude-0/s/904275036739/scratchpad/src/ws/';U='https://dumps.wikimedia.org/zhwikisource/20261201/zhwikisource-20261201-pages-articles-multistream.xml.bz2'
os.makedirs(W+'b',exist_ok=True);G=pickle.load(open(W+'plan.pkl','rb'))[3]
def g(r):
    a,b=r;f=f'{W}b/{a}';n=b-a
    for k in range(5):
        if os.path.exists(f) and os.path.getsize(f)==n: return 1
        subprocess.run(['curl','-sf','-m','600','--retry','3','--retry-delay','10','-r',f'{a}-{b-1}','-o',f+'.t',U])
        if os.path.exists(f+'.t') and os.path.getsize(f+'.t')==n: os.rename(f+'.t',f)
    return os.path.exists(f)
with T(2) as p: r=list(p.map(g,G))
print('done',sum(map(bool,r)),'/',len(G))
