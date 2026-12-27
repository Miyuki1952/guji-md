import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from common import *
import bz2,pickle,html,collections
from multiprocessing import Pool
W=S+'/src/ws/'
DROP={'novel','header','header2','footer','novel-f','album-f','album novel-f','collection header','collection footer','textquality','sub title','批','参见','seealso','subpagename','檢索','检索','color','pd-old','pd','smallrefs','reflist','wikipedia','robot made','gap','另見','註','notetag','ref','efn','署名','translation header','disambig','versions','commentary','多名作者','四庫全書','album','proofreader','process header','正體','文言','toc','nop','rh'}
SEC={'color':1,'red':0,'align':1}
IN=re.compile(r'\{\{([^{}]*)\}\}')
def tpl(m):
    a=m[1]; p=[];d=0;cur=''
    for q in re.split(r'(\[\[|\]\]|\|)',a):
        if q=='[[':d+=1
        elif q==']]':d-=1
        if q=='|' and d<=0: p.append(cur);cur=''
        else: cur+=q
    p.append(cur);n=p[0].strip().lower()
    if n.startswith((':','/','pd','#')) or n.endswith(('作品','header','footer','詩','小說')) and len(p)<3: return ''
    if n in SEC: return p[-1] if len(p)>1 else ''
    if n in DROP: return ''
    v=[x for x in p[1:] if not re.match(r'^\s*[A-Za-z_]+\s*=',x)]
    v=v or [x.split('=',1)[1] for x in p[1:] if re.match(r'^\s*1\s*=',x)]
    if not v and any(re.match(r'^\s*[A-Za-z]+\s*=',x) for x in p[1:]): return ''
    return v[0] if v else ''
def lv(m):
    a=m[1]
    if ':' in a[:9]: return re.split(r';',a.split(':',1)[1])[0]
    return a
def clean(t):
    t=html.unescape(t);q=re.search(r'\{\{\s*textquality\s*\|\s*(\d+)',t,re.I);q=int(q[1]) if q else None
    t=re.sub(r'<!--.*?-->','',t,flags=re.S);t=re.sub(r'<ref[^>/]*/>|<ref.*?</ref>|<(math|gallery|noinclude)[^>]*>.*?</\1>','',t,flags=re.S|re.I)
    t=re.sub(r'-\{(.*?)\}-',lv,t)
    for _ in range(9):
        t,n=IN.subn(tpl,t)
        if not n: break
    t=re.sub(r'\[\[(?:Category|分類|分类|File|Image|文件|檔案|[a-z-]{2,12}):[^\]]*\]\]','',t,flags=re.I)
    t=re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]',r'\1',t);t=re.sub(r'\[https?://\S+ ?([^\]]*)\]',r'\1',t)
    t=re.sub(r'<[^>]+>','',t);t=re.sub(r"'{2,}|^[=:*#;]+|=+\s*$|__\w+__",'',t,flags=re.M);t=re.sub(r'^(\{\||\|\}|\|-|!).*$','',t,flags=re.M)
    return t,q
P,B,nx,G=pickle.load(open(W+'plan.pkl','rb'));WT={t for _,t in P}
import bisect
def seg(r):
    a,_=r;d=open(f'{W}b/{a}','rb').read();o=[]
    for b in B[bisect.bisect_left(B,a):]:
        if b>=a+len(d): break
        x=bz2.decompress(d[b-a:nx[b]-a]).decode()
        for m in re.finditer(r'<title>(.*?)</title>.*?<revision>.*?<timestamp>(.*?)</timestamp>.*?<text[^>]*?(?:/>|>(.*?)</text>)',x,re.S):
            n=html.unescape(m[1])
            if n in WT and m[3]:
                if re.match(r'\s*#(redirect|重定向)',m[3],re.I): continue
                pg='&lt;pages' in m[3];t,q=clean(m[3])
                if len(t)>30: o.append((n,t,q,pg,m[2][:10]))
    return o
if __name__=='__main__':
    H=collections.defaultdict(list)
    with Pool(4) as p:
        for o in p.imap_unordered(seg,[g for g in sorted(G,key=lambda g:g[0]-g[1]) if os.path.exists(f'{W}b/{g[0]}')],chunksize=1):
            for n,*z in o: H[n.split('/')[0]].append((n,*z))
    os.makedirs(S+'/wit/ws',exist_ok=True);M=[];Z=0;Q=collections.Counter();pgs=0;left=collections.Counter()
    for r,v in sorted(H.items()):
        v.sort();n=sum(len(x[1]) for x in v)
        for x in v:
            pgs+=x[3]
            for z in re.findall(r'\{\{[^|{}]{1,12}|\}\}|-\{|\[\[',x[1])[:3]: left[z]+=1
        if n<250: continue
        q=sorted(x[2] for x in v if x[2] is not None);qm=q[len(q)//2] if q else None;Q[qm]+=1
        f=f'{S}/wit/ws/{len(M):05d}.pkl';pickle.dump(([x[1] for x in v],[]),open(f,'wb'),4)
        al=''.join(x[1] for x in v)[:200000];sc=sum(map(al.count,'国说为这时来对学书会'));tc=sum(map(al.count,'國說説為爲這時來對學書會'));Z+=sc>tc
        M.append(dict(kind='ws',simp=bool(sc>tc),id=r,title=r,f=f,n=n,apps=0,src=r,date=max(x[4] for x in v),q=qm))
    json.dump(M,open(S+'/wit/ws.json','w'),ensure_ascii=False)
    print('简体录入',Z,'书',len(M),'字',sum(m['n'] for m in M),'等级',Q.most_common(),'依赖扫描页',pgs,'残留标记',left.most_common(12))
