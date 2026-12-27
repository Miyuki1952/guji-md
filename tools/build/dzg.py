import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from common import *
from multiprocessing import Pool
import html
R=S+'/dzg/r'
N=r'一二三四五六七八九十百千〇零廿卅\d'
J=re.compile(rf'^(?:\S{{0,20}}[\s　]*)?卷(?:之|第)?(?:[{N}]+|[上中下首末终])(?:[\s　·．之].{{0,40}}|[上中下])?$')
H=re.compile(rf'^第[{N}]+[回章篇节卷则出折集部编]')
P=re.compile(rf'^\S{{1,14}}第[{N}]+$')
END='。！？；，、：”」』,;'
def level(s):
    if len(s)>45 or s[-1] in END or '。' in s: return 0
    t=s.lstrip('●◎○◆■□·　 ')
    if J.match(t) and len(t)<=36: return 2
    if H.match(t): return 3 if t[1:].lstrip('一二三四五六七八九十百千〇零')[:1]!='卷' else 2
    if s[0] in '●◎○◆■' and len(t)<=30 and t: return 3
    if P.match(t): return 3
    if re.match(r'^【[^】]{1,20}】$',s): return 4
    return 0
def dec(b):
    if b[:2] in(b'\xff\xfe',b'\xfe\xff'): return b.decode('utf16','replace')
    try: return b.decode('utf-8-sig')
    except UnicodeDecodeError:
        u=b.decode('utf-8-sig','replace')
        try: g=b.decode('gb18030')
        except UnicodeDecodeError: return u
        return g if u.count('\ufffd')>len(u)*.02 else u
_j=json.load(open(S+'/work/pua_tab.json'));PB=_j['books'];PM={ord(k):v[0] for k,v in _j['map'].items()};PR=re.compile('['+''.join(map(chr,PM))+']')
def undo(rel,t):
    '主编码表私用区代码 -> 通行字'
    return (t.translate(PM),len(PR.findall(t))) if rel in PB else (t,0)
def one(rel):
    b=open(f'{R}/{rel}','rb').read(); t=dec(b)
    if '&' in t: t=html.unescape(t)
    t,nd=undo(rel,t)
    t=t.replace('\r\n','\n').replace('\r','\n').replace('\x00','')
    L=[l.strip(' \t　\ufeff\xa0') for l in t.split('\n')]; L=[l for l in L if l]
    lv=[level(l) for l in L]
    # 连续>=3行标题且其间无正文 => 目录, 改为列表
    toc=[False]*len(L); i=0
    while i<len(L):
        if lv[i]:
            j=i
            while j<len(L) and lv[j]: j+=1
            if j-i>=4:
                for k in range(i,j-1 if j<len(L) else j): toc[k]=True
            i=j
        else: i+=1
    title=os.path.basename(rel)[:-4]; bl=[]
    for l,v,c in zip(L,lv,toc):
        if c:
            if bl and bl[-1][1].startswith('- ') and nb(bl[-1][1])<60000: bl[-1]=(0,bl[-1][1]+'\n- '+esc(l))
            else: bl.append((0,'- '+esc(l)))
        elif v: bl.append((v,'#'*v+' '+esc(l)))
        else: bl.append((0,esc(l)))
    parts=rel[:-4].split('/')
    cjk=sum('\u3400'<=c<='\u9fff' or c>='\U00020000' for c in t)
    meta=dict(title=title,source='殆知阁古代文献 (garychowcmu/daizhigev20)',category='/'.join(parts[:-1]),script='简体',chars=cjk,source_path=rel,decoded=nd or '')
    base='殆知阁/'+'/'.join(safe(p) for p in parts)
    fs=write(base,title,meta,bl)
    return dict(id=rel,title=title,cat='/'.join(parts[:-1]),chars=cjk,dec=nd,bad=t.count('\ufffd'),files=len(fs),path=fs[0] if len(fs)==1 else base+'/README.md',heads=sum(1 for v,c in zip(lv,toc) if v and not c))
if __name__=='__main__':
    fs=sorted(os.path.relpath(os.path.join(a,f),R) for a,_,x in os.walk(R) if '/.git' not in a for f in x if f.endswith('.txt'))
    if len(sys.argv)>1: fs=fs[::int(sys.argv[1])]
    fs.sort(key=lambda f:-os.path.getsize(f'{R}/{f}'))
    with Pool(4) as p: r=list(p.imap_unordered(one,fs,chunksize=4))
    r.sort(key=lambda x:x['id']); json.dump(r,open(S+'/work/dzg.json','w'),ensure_ascii=False)
    print(len(r),'chars',sum(x['chars'] for x in r),'files',sum(x['files'] for x in r),'bad',[(x['id'],x['bad']) for x in r if x['bad']>50][:10],sum(x['bad']>0 for x in r),'empty',sum(x['chars']==0 for x in r))
