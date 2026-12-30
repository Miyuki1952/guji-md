import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
import pickle,bisect,cite
DRY='dry' in sys.argv;CT=None
if not DRY and __name__=='__main__' and os.path.exists(S+'/work/cite.npz'): _c=np.load(S+'/work/cite.npz');CT=cite.Tab(_c['H'],_c['M'],_c['W'])
J=json.load(open(S+'/work/wit.json'));KC={q['i']:q['k'] for q in json.load(open(S+'/work/coll.json'))}
BY=collections.defaultdict(list)
for r in J['R']: BY[r[0]].append(r)
ORIG=set('大 卍續 嘉興 卍正 【CB】 CB'.split())|{'志叢', '金藏', '佛拓', '選集', '嘉興', '佛教', '北藏', '志彙', '呂澂', '中華', '藏外', '卍續', '房山', '正史', '洪武', '卍正', '印順', '宋遺', '大', '太虛', '龍', '演培', '麗', '國圖', '南傳', '補編'}
NM={'cbeta':'CBETA','wiki':'维基文库','tcm':'中医700','poem':'诗库','ws':'维基文库新版','br':'京大别本','sbp':'维基文库逐页本','ls':'维基文库逐页本','pg2':'维基文库底本录文'}
KED={'T':'麗','HFL':'正統','WYG':'WYG','SBCK':'SBCK'}
def arr(t): return cps(re.sub(r'&KR\d+;','〓',t))
def order(ch,fa):
    ua,ia=uniq(hashes(fa)); hh=[hashes(cps(c)[1]) for c in ch]; id=np.repeat(np.arange(len(ch)),[len(h) for h in hh]); h=np.concatenate(hh)
    u,i,c=np.unique(h,return_index=True,return_counts=True);u=u[c==1];i=i[c==1]
    _,x,y=np.intersect1d(ua,u,assume_unique=True,return_indices=True); j=id[i[y]];p=ia[x]
    if not len(j): return ch
    o=np.lexsort((p,j));j=j[o];p=p[o];st=np.concatenate([[0],np.nonzero(np.diff(j))[0]+1]);n=np.diff(np.concatenate([st,[len(j)]]))
    med=p[st+n//2]; return [ch[k] for k in j[st][np.argsort(med)]]
class Wt:
    def __init__(s,name,cb,fb,fa,apps=None):
        s.name=name;s.cb=cb;s.fb=fb;s.apps=apps;R,s.eq=diff(fa,fb);s.R=R or [];s.d={}
        s.small=0
        for a0,a1,b0,b1 in s.R:
            s.d[a0,a1]=(b0,b1); s.small+=max(a1-a0,b1-b0)<=8
        s.ks=sorted(s.d);s.st=[k[0] for k in s.ks];s.rate=1000*s.small/max(1,s.eq)
    def at(s,a0,a1):
        k=s.d.get((a0,a1))
        if k:
            if k[1]-k[0]>60: return 'x'
            r=s.fb[k[0]:k[1]].tobytes(); return 'x' if (s.fb[k[0]:k[1]]==0x3013).any() else r
        i=bisect.bisect_right(s.st,a1)-1; n=0
        while i>=0 and n<3:
            x0,x1=s.ks[i]
            if (x0<a1 and x1>a0) or (a0==a1 and x0<=a0<=x1) or (x0==x1 and a0<=x0<=a1): return 'x'
            i-=1;n+=1
        return '='
def hist(w,a,k):
    """殆知阁读法是否见于 CBETA 校勘记所录历代藏本"""
    b0,b1=k;P,Q,A=w.apps; i=bisect.bisect_right(P,b0)-1;n=0
    while i>=0 and n<8:
        p,q,rd,wt=A[i]
        if p<=b0 and q>=b1 and w.fb[p:b0].tobytes()+a+w.fb[b1:q].tobytes()==rd and wt: return wt
        i-=1;n+=1
def work(bi):
    b=J['B'][bi]; isD=b['b']=='D'; x=D[b['i']] if isD else KR[b['i']]
    hs,bs=loadD(x);t=''.join(bs)
    if isD:
        arr0=np.frombuffer(t.encode('utf-32-le'),np.uint32).copy();fa=F[arr0];pos=np.nonzero(fa)[0];ca=arr0[pos].copy();fa=fa[pos]
    else: t=body(x); ca,fa=arr(t); 
    W=[]
    if isD and b['i'] in KC: W.append(Wt('京',*arr(body(KR[KC[b['i']]])),fa)); W[0].id=KC[b['i']]
    for r in BY[bi]:
        m=J['M'][r[1]];ch,ap=pickle.load(open(m['f'],'rb'))
        if m['kind'] in('wiki','poem','ws','ls') and len(ch)>1: ch=order(ch,fa)
        s=''.join(ch) if m['kind']=='cbeta' else '\n'.join(ch); cb,fb=arr(s);A=None
        if m['kind']=='cbeta':
            o=np.frombuffer(s.encode('utf-32-le'),np.uint32);cum=np.concatenate([[0],np.cumsum(F[o]>0)])
            L=sorted(((int(cum[p]),int(cum[q]),cps(rd)[1].tobytes(),wt) for p,q,rd,wt in ap if wt and p<=q),key=lambda z:z[0]);A=([l[0] for l in L],None,L)
        w=Wt(NM[m['kind']]+(f'·{m["src"]}' if m['kind'] in('cbeta','poem') else f'·{m["title"]}' if m['kind'] in('wiki','ws','br','sbp','ls','pg2') else ''),cb,fb,fa,A);w.kind=m['kind'];w.m=m
        if w.eq>=100 and w.eq>=.4*len(fa): W.append(w)
    T=[w for w in W if w.name!='京']
    if not T: return None
    # 谱系归组: g=0 与殆知阁同源; 与京本同读>=95% 者并入京组
    kr=W[0] if W[0].name=='京' else None; g=0;LOST=None
    for w in W:
        g+=1;w.g=g
        if w is kr: 
            w.g=1;continue
        if kr and w.kind=='cbeta' and kr.id[2]=='6': w.g=1;continue
        if w.kind=='tcm' or w.m.get('simp'): w.g=0;continue
        if w.kind=='tcm' and isD and w.rate<8 or (w.rate<.5 and w.eq>3000 and isD and w.kind not in('br','sbp','pg2')): w.g=0;continue
        nm=w.m['title'];ed='WYG' if re.search('四庫|四库',nm) else 'SBCK' if re.search('四部[叢丛]刊',nm) else None; ed=w.m.get('ed') or ed; w.ed=ed
        if kr and w.kind=='br':
            R_,e_=diff(kr.fb,w.fb);n_=sum(max(q[1]-q[0],q[3]-q[2])<=8 and not (w.fb[q[2]:q[3]]==0x3013).any() and not (kr.fb[q[0]:q[1]]==0x3013).any() for q in R_ or [])
            if e_ and 1000*n_/e_<.5: w.g=1;continue
        if kr and w.kind in('ws','wiki','sbp','pg2','poem') and isD:
            # 同缺检验: 殆知阁因编码整字丢失之处, 此本也同样缺字 -> 同一份电子本, 不能互证
            if LOST is None: LOST=[k for k,(b0,b1) in kr.d.items() if k[0]==k[1] and b1-b0==1 and int(kr.fb[b0]) not in(0x3013,0x25a1) and chr(int(kr.fb[b0])).encode('gb2312','ignore')==b'']
            y=[w.at(*k) for k in LOST];y=[isinstance(z,str) for z in y if not(isinstance(z,str) and z=='x')]
            if len(y)>=5 and sum(y)>=.4*len(y): w.g=0;w.same=(sum(y),len(y));continue
        if ed:
            tw=kr if kr and KED.get(KR[kr.id]['base'])==ed else next((v for v in W[:W.index(w)] if v is not kr and getattr(v,'ed',None)==ed and v.g),None)
            if tw is not None: w.g=tw.g;continue
        for v in W[:W.index(w)]:
            if v.g==0: continue
            ks_=[k for k in v.d if k[1]-k[0]<=8 and v.d[k][1]-v.d[k][0]<=8]
            if len(ks_)>=5:
                y=[w.at(*k) for k in ks_[:4000]]; y=[(v.at(*k),z) for k,z in zip(ks_,y) if not(isinstance(z,str) and z=='x')]
                if len(y)>=5 and sum(p==q for p,q in y)>=.9*len(y): w.g=v.g;break
    if isD and not kr and all(w.g==0 for w in W): return None   # 只有同源本: 归篇段互校处理
    SAMEW=[w_ for w_ in W if getattr(w_,'same',None)]
    code={};cc=iter('甲乙丙丁戊己庚辛壬癸子丑寅卯辰')
    for w in W: code[w.name]='京' if w is kr else code.get(w.name) or next(cc)
    keys=sorted({k for w in T for k in w.d if k[1]-k[0]<=60 and w.d[k][1]-w.d[k][0]<=60})
    H=heads(t,pos if isD else np.nonzero(F[np.frombuffer(t.encode('utf-32-le'),np.uint32)])[0]);hi=0;last=None;out=[];ins=[];c=collections.Counter();fix=0;SQ=[];EX=CT.excl(b['i']) if CT and isD else None;HOT=[];CD=[];INA=[];H4_=hashes(fa,4).tolist() if CT and isD else None
    sA={k[0] for k in keys};sE={k[1] for k in keys}
    for a0,a1 in keys:
        while hi<len(H) and H[hi][0]<=a0: last=H[hi][1];hi+=1
        rd=collections.defaultdict(set);sup=set();hw=set();show={};n=0
        for w in W:
            v=w.at(a0,a1)
            if isinstance(v,str):
                if v=='=': n+=1; sup.add(w.g);show.setdefault('=',[]).append(w.name)
                continue
            n+=1;rd[v].add(w.g);q=w.d[a0,a1];show.setdefault(sh(w.cb[q[0]:q[1]]),[]).append(w.name)
            if w.apps:
                z=hist(w,fa[a0:a1].tobytes(),q)
                if z: hw.update(z.split('/'))
        if not rd: continue
        top=max(rd,key=lambda k:len(rd[k]-{0}));ind=len(rd[top]-{0});so=len(sup-{0})
        o1=fa[a0:a1]; tv=np.frombuffer(top,np.uint32)
        rw1=lambda:wr(max([(len(z_),y_) for y_,z_ in show.items() if len(y_)==1 and y_ not in '=∅' and F[ord(y_)]==tv[0]],default=(0,chr(tv[0])))[1])   # 写入用证本原字
        sm=ind>=1 and any(not isinstance(z_:=w_.at(a0,a1),str) and z_==top for w_ in SAMEW)   # 同缺之同源本与独立证本同读 -> 殆知阁这份新添的错
        if isD and a1-a0==1 and len(tv)==1 and o1[0]==FANG and (int(tv[0]) in AX or any(ord(z) in XT for z in show)) and int(tv[0]) not in NOF and not so:
            k='乱码';fix=1;arr0[pos[a0]]=ord(rw1())
        elif isD and a1>a0 and all(map(ispu,ca[a0:a1])):
            if all(not v for v in rd): continue
            k='殆阙字'
            if a1-a0==1 and len(tv)==1 and len(rd)==1 and ind and not sup and tv[0] not in(0x3013,0x25a1,0x3007,0x4e28) and a0 not in sE and a1 not in sA: k='代码字';fix=1;arr0[pos[a0]]=ord(rw1())
        elif isD and a0==a1 and len(tv)==1 and not sup and len(rd)==1 and any(len(z)==1 and ord(z)>0xffff for z in show): k='已补';ins.append((ipos(pos,fa,a0,tv[0]),rw1()));INA.append(a0)
        elif hw-ORIG: hw-=ORIG;k='有古本'
        elif hw: hw=set();k='CBETA已订'
        elif ind>=2 and not so: k='多证异'
        elif kr and 1 in sup and so==1 and len(W)>1 and ind==1: k='第三方独异'
        elif kr and ind==1 and rd[top]-{0}=={1} and len(rd)==1 and kr.at(a0,a1)=='=': k='别本独异'
        elif so and any(1 in v for v in rd.values()) and kr: k='京本独异' if len(rd)==1 and ind==1 else '分歧'
        elif ind==1 and not so and kr and rd[top]=={1} and any('京' in z and any(('维基' in q) for q in z) for z in show.values()): k='同版互证'
        elif ind==1 and not so: k='单证异'
        elif ind==0:
            k='同源异';c[k]+=1
            if not DRY and isD and 1<=a1-a0==len(tv)<=3 and (o1==0x25a1).all() and not (tv==0x3013).any() and not (tv==0x25a1).any() and len(rd)==1:
                rw_=max([(len(z_),y_) for y_,z_ in show.items() if y_ not in('=','∅') and cps(y_)[1].tobytes()==top and len(y_)==len(tv)],default=(0,''))[1]
                CD.append(('同源补',last or '',sh(ca[max(0,a0-6):a0]),sh(ca[a0:a1]),sh(tv),sh(ca[a1:a1+6]),0,0,0,'',a0,a1,o1.tobytes(),tv.tobytes(),fa[max(0,a0-2):a0].tobytes(),fa[a1:a1+2].tobytes(),rw_))
            continue
        else: k='分歧'
        if isD and k in('京本独异','分歧') and kr and kr.at(a0,a1)!='=' and any(getattr(v,'ed',None)=='麗' and v.at(a0,a1)=='=' for v in W): hw={'高麗藏影印本'};k='有古本'
        c[k]+=1
        if k=='单证异' and kr and rd[top]=={1}: k='同组异'; c['单证异']-=1;c[k]+=1; continue
        if k in('第三方独异','别本独异'): continue
        cs=''
        if isD and k in('多证异','同版互证','单证异','分歧','京本独异','有古本') and a1-a0<=3 and len(tv)<=3 and not (o1==0x3013).any() and not (tv==0x3013).any():
            if DRY: SQ.append((a0,a1-a0,len(tv)))
            elif CT and a0>=4 and a1+4<=len(fa):
                n1=n2=n1w=0;u2={}
                u1a,u2=[CT.get(cite.mix1(H4_[a0-4],H4_[a1],len(v_)),EX).get(cite.pk(v_),{}) for v_ in (o1,tv)];u1={k_:v_ for k_,v_ in u1a.items() if not k_.startswith('\t')};n1w=len(u1a)-len(u1);u2={k_.strip('\t'):v_ for k_,v_ in u2.items()}
                if u1 or u2:
                    n1,n2=len(u1),len(u2);cs=f'｜他书：殆 {n1}、异 {n2}（'+('异：'+'、'.join(list(u2.values())[:3]) if u2 else '殆：'+'、'.join(list(u1.values())[:3]))+'）'
                    c['他书证异' if n2>=2 and not n1 else '他书证殆' if n1>=2 and not n2 else '他书两存' if n1 and n2 else '他书孤证']+=1
                    if n2>=2 and not n1 and k in('多证异','同版互证','单证异'): HOT.append((k,last or '',sh(ca[max(0,a0-6):a0]),sh(ca[a0:a1]),sh(tv),sh(ca[a1:a1+6]),ind,n2,'、'.join(list(u2.values())[:4])))
                if k=='多证异' or sm and k in('同版互证','单证异') or (n2>=2 and not n1 and k in('同版互证','单证异')) or (k in('同版互证','单证异') and a1-a0==1 and o1[0]==0x25a1):
                    CD.append((k,last or '',sh(ca[max(0,a0-6):a0]),sh(ca[a0:a1]),sh(tv),sh(ca[a1:a1+6]),ind,n1,n2,'、'.join(list(u2.values())[:4]),a0,a1,o1.tobytes(),tv.tobytes(),fa[a0-2:a0].tobytes(),fa[a1:a1+2].tobytes(),max([(len(z_),y_) for y_,z_ in show.items() if y_ not in('=','∅') and cps(y_)[1].tobytes()==top and len(y_)==len(tv)],default=(0,''))[1],n1w,sm))
        rs='；'.join(f'{"/".join(dict.fromkeys(code[u] for u in z))}＝{"同本" if y=="=" else y}' for y,z in show.items())
        out.append((last,f'- {k} {sh(ca[max(0,a0-6):a0]) if a0 else ""}〔{sh(ca[a0:a1])}〕{sh(ca[a1:a1+6]) if a1<len(ca) else ""} ｜{rs}'+(f'｜古本同此：{"/".join(sorted("大正校本"+z if z in "甲乙丙丁戊己庚辛" else z for z in hw))}' if hw else '')+cs))
    if DRY:
        if SQ:
            z=np.array(SQ);z=z[(z[:,0]>=4)&(z[:,0]+z[:,1]+4<=len(fa))]
            if len(z):
                H4=hashes(fa,4);a_=H4[z[:,0]-4];b_=H4[z[:,0]+z[:,1]];o_=[np.zeros(len(z),np.uint64) for _ in(1,2)]
                for g_ in range(4):
                    for cc_ in(1,2):
                        m_=z[:,cc_]==g_
                        if m_.any(): o_[cc_-1][m_]=cite.mix(a_[m_],b_[m_],g_,0)
                np.savez(f'{S}/work/sites/{bi}.npz',h1=o_[0],h2=o_[1])
        return b['b'],b['i']
    if fix or ins: save(x,hs,bs,arr0,ins,c['乱码'],c['代码字'])
    lab=lambda w:('来源未注明，仅列参考' if w.g==0 and (w.kind=='tcm' or w.m.get('simp')) else '与殆知阁同源，不计票' if w.g==0 else ('与京本同系或同版，合计一票' if kr and w.g==1 and w is not kr else '独立证本'))
    ws=[dict(code=code[w.name],name=w.name+(f'·{w.id}' if w is kr else ''),group=lab(w),cov=round(w.eq/max(1,len(fa)),4),rate=round(w.rate,2),kind=getattr(w,'kind','kr'),src=w.m['src'] if hasattr(w,'m') else KC.get(b['i']),date=w.m.get('date','') if hasattr(w,'m') else '',q=w.m.get('q') if hasattr(w,'m') else None,same=getattr(w,'same',None)) for w in W]
    st=dict(b=b['b'],i=b['i'],title=b['title'],base=b['path'],n=len(fa),c=dict(c),w=ws,path='',hot=HOT)
    if CD: pickle.dump((b['i'],x['path'],b['title'],CD,INA),open(f'{S}/work/cand/{bi}.pkl','wb'),4)
    if out:
        rel='对照/第三方校勘/'+(b['path'] if not isD else b['path'][len('殆知阁/'):]).replace('/README.md','').removesuffix('.md')
        meta=dict(title=b['title']+' 第三方校勘',base=b['path'],**{'witnesses':'；'.join(w['name'] for w in ws)},counts='；'.join(f'{k} {v}' for k,v in c.items() if v and k in('乱码','代码字','殆阙字','CBETA已订','有古本','多证异','同版互证','京本独异','第三方独异','分歧','单证异','他书证异','他书证殆')))
        bl=[(0,'| 代号 | 证本 | 谱系判定 | 覆盖率 | 每千字异文 |\n|---|---|---|---|---|\n'+'\n'.join(f"| {w['code']} | {esc(w['name'])} {w['date'] or (w['src'] if w['kind']=='br' else '')}{'（校对等级 %d%%）'%w['q'] if w['q'] is not None else ''} | {w['group']} | {w['cov']:.1%} | {w['rate']} |" for w in ws))]
        cur=object();buf=[]
        def fl():
            nonlocal buf
            for i in range(0,len(buf),400): bl.append((0,'\n'.join(buf[i:i+400])))
            buf=[]
        for h,l in out:
            if h!=cur: fl();cur=h;h and bl.append((3,'### '+h))
            buf.append(l)
        fl();fs=write(rel,b['title']+' 第三方校勘',meta,bl);st['path']=fs[0] if len(fs)==1 else rel+'/README.md'
    return st
if __name__=='__main__':
    ids=sorted(BY,key=lambda i:-(D[J['B'][i]['i']] if J['B'][i]['b']=='D' else KR[J['B'][i]['i']])['chars']);t=time.time()
    if DRY:
        with Pool(4) as p: Z_=[z for z in p.imap_unordered(work,ids,chunksize=1) if z]
        json.dump([z[1] for z in Z_ if z[0]=='D'],open(S+'/work/drycov.json','w'));print('dry',len(Z_),round(time.time()-t));sys.exit()
    if len(sys.argv)>1: ids=ids[5::int(sys.argv[1])]
    with Pool(4) as p: Q=[z for z in p.imap_unordered(work,ids,chunksize=1) if z]
    json.dump(Q,open(S+'/work/multi.json','w'),ensure_ascii=False);c=collections.Counter()
    for q in Q: c.update(q['c'])
    print(len(Q),dict(c),round(time.time()-t));print(collections.Counter((w['kind'],w['group']) for q in Q for w in q['w'] if w['kind']!='kr'))
