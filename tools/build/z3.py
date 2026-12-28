from coll import *
import pickle
NC='〇○０零ＯO0一二三四五六七八九十百1-9１-９'
ST={'〔〕':('〔','〕'),'[]':(r'\\?\[',r'\\?\]'),'［］':('［','］'),'（）':('（','）'),'()':(r'\(',r'\)'),'<>':(r'\\?[<＜〈]',r'\\?[>＞〉]'),'【】':('【','】')}
RX={k:re.compile(rf'{a}\s*(?:[注校]\s*)?([{NC}](?:\s*[{NC}]){{0,4}})\s*{b}') for k,(a,b) in ST.items()}
RX['圈']=re.compile('([①-⑳㈠-㈩⑴-⒇❶-❿])')
import unicodedata
DV={c:i for i,c in enumerate('零一二三四五六七八九')};DV.update({'〇':0,'○':0,'０':0,'Ｏ':0,'O':0})
def val(s):
    s=re.sub(r'\s','',s)
    if len(s)==1 and s not in DV and s not in '十百': return int(unicodedata.numeric(s))
    s=''.join(str(unicodedata.digit(c)) if c not in DV and c not in '十百' else c for c in s)
    if '十' not in s and '百' not in s: return int(''.join(str(DV[c]) if c in DV else c for c in s))
    g=lambda c:DV[c] if c in DV else int(c)
    n=0
    if '百' in s: a,s=s.split('百',1);n=100*(g(a[-1]) if a else 1)
    if '十' in s: a,s=s.split('十',1);a=a.lstrip('〇零○');n+=10*(g(a[-1]) if a else 1)
    s=s.lstrip('〇零○');return n+(g(s[-1]) if s else 0)
def toks(t,k):
    r=[]
    for m in RX[k].finditer(t):
        try: v=val(m[1])
        except Exception: continue
        r.append((m.start(),m.end(),v,t[max(0,m.start()-9):m.start()].rstrip(' \u3000>-*#')[-1:] in('\n','')))
    return r
def pair(r):
    '每组注文(行首)与其前正文钩子配对'
    ok=no=0;pend=collections.Counter();used=0
    for s,e,v,h in r:
        if not h: pend[v]+=1
        elif pend[v]: pend[v]-=1;ok+=1
        else: no+=1
    return ok,no,sum(pend.values())
def seq(r):
    x=[v for *_,v,h in r if not h];return sum(b==a+1 or b==1 for a,b in zip(x,x[1:]))/max(1,len(x)-1)
def f(i):
    t=''.join(loadD(D[i])[1]);o=[]
    for k in RX:
        r=toks(t,k)
        if len(r)>=6:
            h=sum(z[3] for z in r);rs=r[len(r)//2:len(r)//2+40]
            inl=[z for z in r if not z[3]];hd=[z for z in r if z[3]]
            smp=[t[max(0,z[0]-10):z[1]+8].replace('\n','⏎') for z in inl[len(inl)//2:len(inl)//2+3]]+['‖']+[t[z[0]:z[1]+12].replace('\n','⏎') for z in hd[len(hd)//2:len(hd)//2+2]]
            o.append((i,k,len(r),h,*pair(r),round(seq(r),2),smp))
    return o
if __name__=='__main__':
    I=[i for i,x in enumerate(D) if x['path'].startswith('殆知阁/史藏')]
    with Pool(4) as p: R=[z for o in p.map(f,I,chunksize=8) for z in o]
    R.sort(key=lambda z:-z[2]);pickle.dump(R,open(S+'/work/z3.pkl','wb'))
    for z in R:
        i,k,n,h,ok,no,un,sq,s=z
        if (h>=3 and ok>=.5*h) or (sq>=.55 and n-h>=6): print(i,D[i]['title'][:10],k,n,'注文',h,'配',ok,'无钩',no,'无注',un,'连',sq,' ; '.join(s))
