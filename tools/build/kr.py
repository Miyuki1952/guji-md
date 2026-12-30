import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from common import *
import numpy as np,glob,collections,unicodedata
from multiprocessing import Pool
F=np.load(S+'/work/fold.npy')
_z=np.load(S+'/work/bg.npz'); BK,BV=_z['k'],_z['v']
G={};GV={}
for l in open(S+'/KR-Gaiji/r/charlist.org.txt',encoding='utf8'):
    p=l.rstrip('\n').split('\t')
    if len(p)>=4 and p[0].startswith('KR'):
        a,b=p[2].strip(),p[3].strip()
        if a: G[p[0]]=a
        elif b: G[p[0]]=b;GV[p[0]]=1
if os.path.exists(S+'/work/kr_gaiji_extra.json'):
    for _k,_v in json.load(open(S+'/work/kr_gaiji_extra.json',encoding='utf8')).items():
        G.setdefault(_k,_v)
CLS={};DBG=os.environ.get('DBG')
import re
cat={}   # id -> title,dyn,author,extent
for f in sorted(glob.glob(S+'/krcat/r/KR/KR??.txt')):
    cur=None
    for l in open(f,encoding='utf8'):
        m=re.match(r'\*\* (KR\d[a-z]) (?:ZB\w+ )?(.*)',l)
        if m: CLS[m[1]]=m[2].strip()
        m=re.match(r'\*\*\* (KR\d[a-z]\d{4}[a-z]?) (.*)',l)
        if m:
            cur=m[1]; p=m[2].strip().rsplit('-',2)
            cat[cur]=dict(title=p[0].strip(),dyn=p[1] if len(p)>1 else '',author=p[2] if len(p)>2 else '',ext='')
        elif cur and l.startswith(':EXTENT:'): cat[cur]['ext']=l[8:].strip()
TOP={'1':'經部','2':'史部','3':'子部','4':'集部','5':'道部','6':'佛部'}
NOTE=re.compile(r'\(([^()/]*)/([^()/]*)\)')
def bg(x,y):
    a,b=int(F[ord(x)]),int(F[ord(y)])
    if not(0x3400<a<0x9fff and 0x3400<b<0x9fff): return 0.
    k=np.uint32((a&0x7fff)*32768+(b&0x7fff)); i=np.searchsorted(BK,k)
    return float(BV[i]) if i<len(BK) and BK[i]==k else 0.
def order(raw):
    """双行夹注: 判断 (a/b) 应读 ab 还是 ba (靠接缝处二字组频率)"""
    s=n=0
    for m in NOTE.finditer(raw):
        a,b=m[1],m[2]
        if len(a)>1 and len(b)>1: s+=bg(a[-1],b[0])-bg(b[-1],a[0]);n+=1
        if n>=1500: break
    return ('ba' if n>=3 and s/n<-0.3 else 'ab'),n,(s/n if n else 0)
PUN=set('　。，、；：？！「」『』《》〈〉．·（）()/“”‘’')
def vlen(l):
    l=NOTE.sub(lambda m:'x'*max(len(m[1]),len(m[2])),l)
    ind=len(l)-len(l.lstrip('　'))
    return ind+sum(1 for c in l[ind:] if c=='　' or c not in PUN)
TAG=re.compile(r'<(pb|md):([^>]*)>')
def one(id):
    D=f'{S}/kr/{id}'; fs=sorted(f for f in glob.glob(f'{D}/{id}*.txt') if re.search(r'_\d+[a-z]?\.txt$',f)) 
    other=[os.path.basename(f) for f in glob.glob(f'{D}/*.txt') if f not in fs and not f.endswith('_ext.txt')]
    raws=[]; 
    for f in fs: raws.append(open(f,encoding='utf-8-sig',errors='replace').read().replace('\r',''))
    alltxt='\n'.join(raws); od,on,osc=order(alltxt)
    od='ba' if on>=15 and osc<-0.6 and 'BASEEDITION WYG' not in re.sub(' +',' ',alltxt[:3000]) else 'ab'
    sha=open(D+'/.sha').read().strip(); c=cat.get(id,{}); prop={}
    blocks=[];un=collections.Counter();var=0;chars=0;srcn=0
    for fi,raw in enumerate(raws):
        L=raw.split('\n'); body=[]
        for l in L:
            m=re.match(r'^#\+(\w+):\s*(.*)',l)
            if m:
                k,v=m[1],m[2].strip()
                if k=='PROPERTY' and ' ' in v:
                    a,b=v.split(None,1)
                    if a!='LASTPB': prop.setdefault(a,b.strip())
                elif k=='TITLE': prop.setdefault('TITLE',v)
                continue
            if re.match(r'^#(?!\+(BEGIN|END))',l) or re.match(r'^\s*:[A-Za-z_-]+:',l): continue
            body.append(l)
        t='\n'.join(body); base=prop.get('BASEEDITION','')
        def gj(m):
            nonlocal var
            k=m[1]
            if k in G: 
                var+=k in GV
                return G[k]
            un[k]+=1; return m[0]
        t=re.sub(r'&(KR\d+);',gj,t); t=re.sub(r'(?<!¶)\n@fw','¶\n',t).replace('@fw','').replace('\t','　')
        punct='CBETA_ID' in prop or base in('tls','CHANT','T','X','J')
        # 先处理无 ¶ 的人工换行: 与下一行直接相接
        toks=[];buf='';page=None;verse=False
        lines=[] # (text, kind) kind: 'l' 版面行尾, 's' 软换行, 'b' 空行, 'h' 标题, 'p' 页码
        def push(x,k): lines.append((x,k))
        for l in t.split('\n'):
            if l.startswith('#+BEGIN'): push('','b');push('','vs');continue
            if l.startswith('#+END'): push('','ve');push('','b');continue
            if not l.strip(): push('','b');continue
            m=re.match(r'^(\*+) +(.*)',l)
            if m: 
                tx=TAG.sub('',m[2]).replace('¶','').strip()
                for x in TAG.finditer(l):
                    if x[1]=='pb': push(x[2],'p')
                if tx: push((len(m[1]),tx),'h')
                continue
            pos=0
            segs=re.split(r'(<(?:pb|md):[^>]*>|¶)',l)
            for sg in segs:
                if not sg: continue
                if sg=='¶': push('','l')
                elif sg.startswith('<pb:'): push(sg[4:-1],'p')
                elif sg.startswith('<md:'): pass
                else: push(sg,'t')
            push('','s')
        # 组装为 (版面行文本, 起始页, 结束类型)
        rows=[];cur='';pg=page;st=None;inv=False;blankpb=False;prev=None
        def flush(k):
            nonlocal cur,st
            rows.append((cur,st,k,inv)); cur='';st=None
        for x,k in lines:
            if k=='t':
                if st is None: st=pg
                cur+=x
            elif k=='p': pg=x
            elif k=='l':
                if prev in('p','l','s','b',None) and not cur: 
                    if prev!='p': rows.append(('',None,'l',inv))
                else: flush('l')
            elif k=='s':
                pass
            elif k=='b':
                if cur: flush('b')
                else: rows.append(('',None,'b',inv))
            elif k=='h':
                if cur: flush('b')
                rows.append((x,pg,'h',inv))
            elif k=='vs': inv=True
            elif k=='ve':
                if cur: flush('b')
                inv=False
            prev=k
        if cur: flush('b')
        W=collections.Counter(vlen(r[0]) for r in rows if r[2]=='l' and r[0] and not r[3])
        full=0
        if W:
            tot=sum(W.values()); acc=0
            for w in sorted(W,reverse=True):       # 行满字数: 取占比>=8%的最大行长
                if W[w]>=tot*.08: full=w;break
                full=full or max(W)
            mo=W.most_common(1)[0][0]
            if id[2]=='5' and mo>=15: full=mo
        if DBG: print(id,fi,full,W.most_common(6))
        CJ=lambda q:sum('\u3400'<=c<='\u9fff' or c>='\U00020000' or '\uf900'<=c<='\ufaff' for c in q)
        srcn+=CJ(TAG.sub('',re.sub(r'^#\+(?:BEGIN|END).*$','',t,flags=re.M)))
        paras=[];p='';ps=None;pv=False;seen=False;cb=base not in('tls','CHANT')
        def endp():
            nonlocal p,ps
            if p.strip('　 '): paras.append((0,p,ps,pv))
            p='';ps=None
        for i,(x,sp,k,v) in enumerate(rows):
            if k=='h': endp();pv=False;seen=True;paras.append((min(x[0]+1,6),x[1],sp,False));continue
            if not x:
                if k=='b' or v or not punct: 
                    endp()
                continue
            if p and v!=pv: endp()
            pv=v
            if ps is None: ps=sp
            if v:
                p+=x; 
                endp() if k in 'lb' else None
                continue
            lead=x[:1]=='　'
            if punct:
                if p and lead: endp();ps=sp
                p+=x
                if not seen and cb and k=='l':
                    if vlen(x)>=full-1: seen=True
                    else: endp()
                if k=='b': endp()
                elif lead and vlen(x)<full-1: endp()
            else:
                p+=x if not p else x.lstrip('　')
                if k=='b' or vlen(x)<full-1: endp()
        endp()
        last=None
        jl=os.path.basename(fs[fi])[len(id)+1:-4]
        out=[];jt=prop.get('_','')
        mm=re.search(r'^#\+PROPERTY:\s+JUAN\s+(.*)$',raw,re.M); jn=(mm[1].strip() if mm else jl)
        jn='' if jn.isdigit() else jn
        if paras: out.append((2,f'## 【{jl}】{esc(jn)}'))
        for lv,x,sp,v in paras:
            if sp and sp!=last:
                s2=re.sub(rf'^{id}_','',sp); out.append((0,f'<!-- p.{s2} -->')); last=sp
            if NOTE.search(x): x=NOTE.sub(lambda m:'('+(m[1]+m[2] if od=='ab' else m[2]+m[1])+')',x)
            x=x.replace(')(','').replace('(','（').replace(')','）').strip('　 ')
            if not x: continue
            chars+=sum('\u3400'<=c<='\u9fff' or c>='\U00020000' or '\uf900'<=c<='\ufaff' for c in x)
            x=esc(x)
            if lv: out.append((max(3,min(lv+1,6)),'#'*max(3,min(lv+1,6))+' '+x))
            elif v and out and out[-1][0]==-1: out[-1]=(-1,out[-1][1]+'  \n'+x)
            else: out.append((-1 if v else 0,x))
        # 合并页码注释到段落, 避免被拆开
        o2=[];h=''
        for lv,x in out:
            if x.startswith('<!-- p.'): h=x+'\n\n';continue
            o2.append((max(lv,0) if not h or lv<=0 else 0 if False else lv,h+x));h=''
        blocks+=o2
    title=(c.get('title') or prop.get('TITLE') or id).strip()
    if not blocks: return dict(id=id,title=title,chars=0,files=0,path='',sha=sha,other=other,un=0,var=0)
    k4=id[:4]; cn=f'KR{id[2]} {TOP[id[2]]}/{k4} {CLS.get(k4,"")}'
    meta=dict(title=title,id=id,dynasty=c.get('dyn',''),author=c.get('author',''),extent=c.get('ext',''),source='京都大学 Kanseki Repository (Kanripo)',category=cn,script='繁體',base_edition=prop.get('BASEEDITION',''),source_ref=prop.get('CBETA_ID') or prop.get('DZID') or '',source_url=f'https://github.com/kanripo/{id}',commit=sha,chars=chars,license='CC BY-SA 4.0')
    b=f'Kanripo/{safe(cn.split("/")[0])}/{safe(cn.split("/")[1])}/{id} {safe(title)[:50]}'
    out=write(b,title,meta,blocks)
    return dict(id=id,title=title,dyn=meta['dynasty'],author=meta['author'],cat=cn,base=meta['base_edition'],chars=chars,files=len(out),path=out[0] if len(out)==1 else b+'/README.md',sha=sha,un=sum(un.values()),var=var,ord=od,srcn=srcn,on=on,osc=round(osc,2),other=other)
if __name__=='__main__':
    ids=sorted(d for d in os.listdir(S+'/kr') if os.path.exists(f'{S}/kr/{d}/.sha'))
    if len(sys.argv)>1: ids=sys.argv[1].split(',') if 'KR' in sys.argv[1] else ids[::int(sys.argv[1])]
    with Pool(4) as p: r=list(p.imap_unordered(one,ids,chunksize=4))
    r.sort(key=lambda x:x['id']); json.dump(r,open(S+'/work/kr.json','w'),ensure_ascii=False)
    print(len(r),'chars',sum(x['chars'] for x in r),'files',sum(x['files'] for x in r),'empty',[x['id'] for x in r if not x['chars']][:20],'ungaiji',sum(x['un'] for x in r),'var',sum(x['var'] for x in r))
    bad=[(x['id'],x['srcn'],x['chars']) for x in r if x.get('srcn',x['chars'])!=x['chars']];print('LOSS',len(bad),bad[:15])
    q=collections.defaultdict(list)
    for x in r:
        if x.get('on',0)>=3:q[x['base'],x['ord']].append((x['id'],x['on'],x['osc']))
    for k,v in q.items(): print(k,len(v),v[:6])
    print('other',sum(bool(x['other']) for x in r),[ (x['id'],x['other'][:3]) for x in r if x['other']][:8])
