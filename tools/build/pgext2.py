import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from pgext import *
W2=S+'/src/pg2/'
def seg2(r):
    a,_=r;d=open(f'{W2}{a}','rb').read();o=[]
    for b in B2[bisect.bisect_left(B2,a):]:
        if b>=a+len(d): break
        x=bz2.decompress(d[b-a:nx2[b]-a]).decode()
        for m in re.finditer(r'<title>(Page:.*?)</title>.*?<timestamp>(.*?)</timestamp>.*?<text[^>]*>(.*?)</text>',x,re.S):
            n=html.unescape(m[1])[5:]
            if n.startswith(('Sibu','Gujin','永樂','文淵閣四庫全書 ')): continue
            q=re.search(r'quality level=(?:&quot;|")(\d)',m[3]);t=cl(m[3]).strip()
            if len(t)>5: o.append((n,t,int(q[1]) if q else -1,m[2][:10]))
    return o
B2,nx2,G2=pickle.load(open(W2+'plan.pkl','rb'))
CN='一二三四五六七八九十百○〇零上中下首末元亨利貞之'
def ttl(b):
    b=re.sub(r'\.(pdf|djvu|jpg|jpeg|png|tif|tiff)$','',b,flags=re.I).replace('_',' ')
    b=re.sub(r'^(SSID-\d+|NLC\S*?-\S+|CADAL\d+|KEIO-\S+|ZJLib-\S+|ZHSY\d+|NCPSSD-\S+|WZLib-\S+|KYTU-\S+|NTUL-\S+|CUHK\S*|NCL\S*-\S+|[A-Z]{2,}[\w-]*\d+)\s*','',b)
    s=b
    b=re.sub(rf'\s*(?:第?\s*[{CN}\d]+\s*[冊册]|[（(][{CN}\d~～\-]+[）)]|[·・]?卷[{CN}\d]+.*|\d+[-－]\d+|\s\d+(?:[-－]\d+)?(?=\s|$)|\s?\d+$)(補全)?','',b)
    return re.sub(r'\s+',' ',b).strip(' .-') or s
if __name__=='__main__':
    with Pool(3) as p: P=[z for o in p.imap_unordered(seg2,G2) for z in o]
    H=collections.defaultdict(list);Q=collections.Counter()
    for n,t,q,dt in P:
        b,_,k=n.rpartition('/')
        if not k.isdigit(): b=n;k=0
        H[ttl(b)].append((b,int(k),t,dt,q));Q[q]+=1
    os.makedirs(S+'/wit/pg2',exist_ok=True);M=[]
    nk=lambda s:[int(x) if x.isdigit() else x for x in re.split(r'(\d+)',s)]
    for t,v in H.items():
        v.sort(key=lambda z:(nk(z[0]) if 0 else [str(y).zfill(9) if isinstance(y,int) else y for y in nk(z[0])],z[1]))
        g=collections.OrderedDict()
        for b,k,x,dt,q in v: g.setdefault(b,[]).append(re.sub(r'\d{4}(?!\d)','〓',x) if 0 else x)
        n=sum(len(z[2]) for z in v)
        if n<250: continue
        f=f'{S}/wit/pg2/{len(M):05d}.pkl';pickle.dump((['\n'.join(z) for z in g.values()],[]),open(f,'wb'),4)
        c=collections.Counter(z[4] for z in v);M.append(dict(kind='pg2',id=t,title=t,f=f,n=n,apps=0,src='維基文庫 Page 頁 '+next(iter(g))+(f' 等 {len(g)} 冊' if len(g)>1 else ''),date=max(z[3] for z in v),q=round(100*sum(c[i] for i in(3,4))/len(v))))
    json.dump(M,open(S+'/wit/pg2.json','w'),ensure_ascii=False);print(len(P),'页',len(M),'种',sum(m['n'] for m in M),'字',Q);M.sort(key=lambda m:-m['n']);print([(m['title'][:34],m['n'],m['q']) for m in M[:130]])
