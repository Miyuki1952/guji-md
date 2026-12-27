import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from common import *
import subprocess,collections,pickle,glob
from multiprocessing import Pool
from lxml import etree
W=S+'/wit'
T='{http://www.tei-c.org/ns/1.0}';C='{http://www.cbeta.org/ns/1.0}';XI='{http://www.w3.org/XML/1998/namespace}id'
def cb1(f):
    try: r=etree.parse(f,etree.XMLParser(huge_tree=True,resolve_entities=False)).getroot()
    except Exception as e: return os.path.basename(f),None,str(e)[:80]
    ch={}
    for c in r.iter(T+'char'):
        m={x.get('type'):x.text for x in c.iter(T+'mapping')}
        u=m.get('unicode') or m.get('normal_unicode'); n=[p.findtext(T+'value') for p in c.iter(T+'charProp') if p.findtext(T+'localName')=='normalized form']
        ch['#'+c.get(XI)]=chr(int(u[2:],16)) if u and re.match(r'^U\+[0-9A-F]+$',u) else n[0] if n and n[0] else '〓'
    wit={'#'+w.get(XI):(w.text or '').strip('【】') for w in r.iter(T+'witness')}
    out=[];n=0;anc={};SK={C+'mulu',C+'docNumber',T+'rdg',T+'teiHeader',T+'figDesc'}
    def add(s):
        nonlocal n
        if s: s=s.replace('\n','');out.append(s);n+=len(s)
    def plain(e):
        o=[e.text or '']
        for c in e:
            if isinstance(c.tag,str):
                if c.tag==T+'g': o.append(ch.get(c.get('ref'),'〓'))
                elif c.tag!=T+'note': o.append(plain(c))
            o.append(c.tail or '')
        return ''.join(o).replace('\n','')
    apps=[]
    def walk(e):
        nonlocal n
        t=e.tag
        if not isinstance(t,str): return
        if t==T+'anchor': anc['#'+(e.get(XI) or '')]=n
        elif t==T+'g': add(ch.get(e.get('ref'),'〓'));return
        elif t==T+'note' and e.get('place') not in('inline','interlinear'): return
        elif t in SK: return
        elif t==C+'t' and not (e.get('{http://www.w3.org/XML/1998/namespace}lang') or 'zh').startswith('zh'): return
        elif t==T+'app':
            a=n
            for c in e:
                if c.tag==T+'lem': walk(c)
            for c in e.iter(T+'rdg'): apps.append((a,n,plain(c),''.join(wit.get(w,'') for w in (c.get('wit') or '').split())))
            return
        if t in(T+'p',T+'head',T+'l',T+'lg',C+'juan',T+'byline',C+'div',T+'item'): add('\u2029')
        add(e.text)
        for c in e: walk(c); add(c.tail)
    b=r.find(f'.//{T}body')
    if b is None: return os.path.basename(f),None,'nobody'
    walk(b)
    for a in r.iter(T+'app'):
        if a.get('from'):
            p,q=anc.get(a.get('from')),anc.get(a.get('to'))
            if p is None or q is None: continue
            for c in a.iter(T+'rdg'):
                apps.append((p,q,plain(c),'/'.join(x for x in(wit.get(w,'') for w in (c.get('wit') or '').split()) if x)))
    ti=r.xpath('//t:titleStmt/t:title[@level="m"]',namespaces={'t':T[1:-1]})
    d=r.xpath('string(//t:publicationStmt/t:date)',namespaces={'t':T[1:-1]})
    return os.path.basename(f)[:-4],''.join(out),dict(title=(''.join(ti[-1].itertext()) if ti else ''),apps=sorted(set(apps)),date=d[:10])
def save(items,kind):
    M=[]
    for id,title,chunks,ap,extra in items:
        fn=f'{W}/{kind}/{len(M):05d}.pkl'; pickle.dump((chunks,ap),open(fn,'wb'),4); M.append(dict(kind=kind,id=id,title=title,f=fn,n=sum(map(len,chunks)),apps=len(ap),**extra))
    json.dump(M,open(f'{W}/{kind}.json','w'),ensure_ascii=False); print(kind,len(M),'字',sum(m['n'] for m in M),'异读',sum(m['apps'] for m in M))
def cbeta():
    fs=sorted(glob.glob(S+'/src/cbeta/r/*/*/*.xml'));G=collections.OrderedDict();bad=[]
    with Pool(3) as p:
        for id,t,m in p.imap(cb1,fs,chunksize=16):
            if t is None: bad.append((id,m));continue
            k=re.match(r'^([A-Z]+)\d+n(.+)$',id); g=k[1]+re.sub(r'(?<=\d{4})[a-z]$','',k[2]); G.setdefault(g,[]).append((id,t,m))
    print('bad',bad[:5],len(bad))
    def it():
        for g,v in G.items():
            ap=[];o=0
            for id,t,m in v: ap+=[(a+o,b+o,r,w) for a,b,r,w in m['apps']];o+=len(t)
            yield g,re.sub(r'\(第?.*?卷.*?\)','',v[0][2]['title']),[t for _,t,_ in v],ap,dict(src=v[0][0],date=v[0][2]['date'])
    save(it(),'cbeta')
def wiki():
    r=S+'/src/wikis/r'; L=subprocess.run(['git','-C',r,'ls-tree','-rz','HEAD'],capture_output=True,check=True).stdout.split(b'\0')
    ent=[(l.split(b'\t')[0].split()[2],l.split(b'\t',1)[1].decode()) for l in L if l]; ent=[e for e in ent if e[1].endswith('.txt')]
    p=subprocess.run(['git','-C',r,'cat-file','--batch'],input=b'\n'.join(e[0] for e in ent)+b'\n',capture_output=True,check=True).stdout
    G=collections.defaultdict(list);o=0
    for h,n in ent:
        e=p.index(b'\n',o); sz=int(p[o:e].split()[2]); t=p[e+1:e+1+sz].decode('utf8','replace'); o=e+2+sz; G[n.split('/')[0]].append((n,t))
    save(((g,g.replace('_',''),[t for _,t in sorted(v)],[],dict(src=g)) for g,v in G.items()),'wiki')
def misc():
    r=S+'/src/tcm/r'; I=[]
    for f in sorted(glob.glob(r+'/*.txt')):
        t=open(f,'rb').read().decode('gb18030','replace'); t=re.sub(r'<目录>|<篇名>|^(属性|内容|书名|作者|朝代|年份)：.*$' if 0 else r'<目录>|<篇名>|属性：|内容：|书名：|作者：|朝代：|年份：','',t)
        b=os.path.basename(f)[:-4]; I.append((b,b.split('-',1)[-1],[t],[],dict(src=b)))
    save(I,'tcm')
    ch=[]
    for f in sorted(glob.glob(S+'/src/poetry/r/御定全唐詩/json/*.json')):
        for q in json.load(open(f,encoding='utf8')): ch.append(q.get('title','')+'\n'+q.get('author','')+'\n'+'\n'.join(q.get('paragraphs',[])))
    ci=[q.get('rhythmic','')+'\n'+q.get('author','')+'\n'+'\n'.join(q['paragraphs']) for f in sorted(glob.glob(S+'/src/poetry/r/宋词/ci.song.*.json')) for q in json.load(open(f,encoding='utf8'))]
    R=S+'/src/rime/r/'; J=[('yuding','御定全唐诗',ch,[],dict(src='chinese-poetry/御定全唐詩')),('songci','全宋词',ci,[],dict(src='chinese-poetry/宋词'))]
    J.append(('rime-qts','全唐诗',[open(f,encoding='utf8',errors='replace').read() for f in sorted(glob.glob(R+'全唐詩/*.txt'))],[],dict(src='langkong/corpus 全唐詩')))
    for n in('全宋詞_全唐五代詞','樂府詩集','楚辭','花間集','詩經'): J.append(('rime-'+n,n,[open(R+n+'.txt',encoding='utf8',errors='replace').read()],[],dict(src='langkong/corpus '+n)))
    save(J,'poem')
if __name__=='__main__':
    os.makedirs(f'{W}/{sys.argv[1] if sys.argv[1]!="misc" else "tcm"}',exist_ok=True); os.makedirs(W+'/poem',exist_ok=True); globals()[sys.argv[1]]()
