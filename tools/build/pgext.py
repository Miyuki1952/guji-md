import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import wsext as X
from common import *
import pickle,bz2,html,collections,bisect
from multiprocessing import Pool
W=S+'/src/pg/';B,nx,G=pickle.load(open(W+'plan.pkl','rb'))
def sx(m):
    p=m[1].split('|')
    return ''.join(p[1:]) if p[0].strip()=='雙行註文' else m[0]
def cl(t):
    t=re.sub(r'<noinclude>.*?</noinclude>','',html.unescape(t),flags=re.S)
    for _ in range(4):
        t=re.sub(r'\{\{((?:雙行註文)[^{}]*)\}\}',sx,t)
        n=X.IN.sub(lambda m:m[0] if m[1].strip().startswith('雙行註文') else X.tpl(m),t)
        if n==t: break
        t=n
    return re.sub(r'[︹︺]','',X.clean(html.escape(t,quote=False))[0])
def seg(r):
    a,_=r;d=open(f'{W}{a}','rb').read();o=[]
    for b in B[bisect.bisect_left(B,a):]:
        if b>=a+len(d): break
        x=bz2.decompress(d[b-a:nx[b]-a]).decode()
        for m in re.finditer(r'<title>(Page:(?:Sibu|Gujin|永樂).*?)</title>.*?<timestamp>(.*?)</timestamp>.*?<text[^>]*>(.*?)</text>',x,re.S):
            q=re.search(r'quality level=(?:&quot;|")(\d)',m[3]);t=cl(m[3]).strip()
            if len(t)>5: o.append((html.unescape(m[1])[5:],t,int(q[1]) if q else -1,m[2][:10]))
    return o
if __name__=='__main__':
    with Pool(4) as p: P=[z for o in p.imap_unordered(seg,G) for z in o]
    H=collections.defaultdict(list);Q=collections.Counter();bad=0
    for t,x,q,dt in P:
        b,_,n=t.rpartition('/');n=int(n) if n.isdigit() else 0;Q[b[:5],q]+=1
        if b.startswith('Sibu'):
            m=re.match(r'Sibu Congkan( Xubian| Sanbian)? ?(\d+)-(.*?)-(.*)-(\d+)-(\d+)\.',b)
            if not m: bad+=1;continue
            H['sbp',m[4],m[3]].append((int(m[2]),n,x,dt))
        elif b.startswith('Gujin'): H['gj','','' ].append((int(re.search(r'Volume (\d+)',b)[1]),n,x,dt))
        else: H['yl','','' ].append((int(re.sub(r'\D','',b.split('.')[0]) or 0),n,x,dt))
    M=[];os.makedirs(S+'/wit/sbp',exist_ok=True)
    for (k,ti,au),v in sorted(H.items()):
        v.sort()
        if k!='sbp': pickle.dump(v,open(f'{S}/wit/{k}.pkl','wb'),4);print(k,len(v),'页',sum(len(z[2]) for z in v),'字');continue
        g=collections.OrderedDict()
        for a,n,x,dt in v: g.setdefault(a,[]).append(x)
        f=f'{S}/wit/sbp/{len(M):05d}.pkl';ch=['\n'.join(z) for z in g.values()];pickle.dump((ch,[]),open(f,'wb'),4)
        M.append(dict(kind='sbp',id=f'{ti}-{au}',title=ti+' (四部叢刊本)',f=f,n=sum(map(len,ch)),apps=0,src=f'Sibu Congkan {ti}（{au}）',date=max(z[3] for z in v)))
    json.dump(M,open(S+'/wit/sbp.json','w'),ensure_ascii=False);print('sbp',len(M),sum(m['n'] for m in M),'bad',bad,Q);print([(m['title'],m['n']) for m in M[::25]])
    c=pickle.load(open(M[50]['f'],'rb'))[0][0];print(M[50]['title'],c[1500:1900])
