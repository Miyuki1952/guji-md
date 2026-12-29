# 维基文库转储: 按 wskeep.pkl 选页, 边下边提取, 不落盘
import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import pickle,subprocess,os,bz2,re,html,collections,bisect,time
from multiprocessing import Pool
from wsext import clean,nx
S='/tmp/claude-0/s/904275036739/scratchpad/';O=S+'wit/wsr/';os.makedirs(O,exist_ok=True)
U='https://dumps.wikimedia.org/zhwikisource/20261201/zhwikisource-20261201-pages-articles-multistream.xml.bz2'
K=pickle.load(open(S+'work/wskeep.pkl','rb'));WT={t for _,t in K};B=sorted({o for o,_ in K});B=[b for b in B if b in nx]
G=[]
for b in B:
    e=nx[b]
    if G and b-G[-1][1]<200000 and e-G[-1][0]<40e6: G[-1][1]=e;G[-1][2].append(b)
    else: G.append([b,e,[b]])
def g(r):
    a,e,bs=r;f=f'{O}{a}.pkl'
    if os.path.exists(f): return 0
    for k in range(6):
        d=subprocess.run(['curl','-sf','-m','400','-r',f'{a}-{e-1}',U],capture_output=True).stdout
        if len(d)==e-a: break
        time.sleep(5*(k+1))
    else: return -1
    o=[]
    for b in bs:
        x=bz2.decompress(d[b-a:nx[b]-a]).decode()
        for m in re.finditer(r'<title>(.*?)</title>.*?<revision>.*?<timestamp>(.*?)</timestamp>.*?<text[^>]*?(?:/>|>(.*?)</text>)',x,re.S):
            n=html.unescape(m[1])
            if n in WT and m[3] and not re.match(r'\s*#(redirect|重定向)',m[3],re.I):
                t,q=clean(m[3])
                if len(t)>30: o.append((n,t,q,m[2][:10]))
    pickle.dump(o,open(f+'.t','wb'),4);os.rename(f+'.t',f);return len(o)
if __name__=='__main__':
    print('区间',len(G),'MB',sum(e-a for a,e,_ in G)/1e6,flush=True);t=time.time();n=0
    with Pool(4) as p:
        for i,r in enumerate(p.imap_unordered(g,G)):
            n+=max(r,0)
            if i%10==0 or r<0: print(i,n,r,round(time.time()-t),flush=True)
    print('END',n)
