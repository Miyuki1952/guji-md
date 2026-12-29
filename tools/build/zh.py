# 注号整理: 点校本注号 〔一〕【三二】[四]\<五> 等 -> [1] 式阿拉伯数字, 钩子与注文成对处理。须在 dzg.py 之后、coll.py 之前运行
from coll import *
from z3 import NC,ST,val
import pickle,sys
T={'史记集解三家注索隐正义':'〔〕','续资治通鉴长编':'【】','东观汉记':'〔〕','后汉纪':'〔〕','风俗通义校注':'〔〕','晏子春秋集释':'〔〕','后汉书八家辑注':'〔〕','水经注疏':'[]','洛阳名园记':'〔〕','汉官六种':'〔〕','辽史':'<>','契丹国志':'[]','北齐书':'[]','名公书判清明集':'〔〕','秘书监志':'[]','庙学典礼':'[]','隋唐嘉话':'[]','今言':'[]','晋江县志道光本':'〔〕','归田录':'〔〕','通制条格':'[]','元统元年进士录':'[]','元婚礼贡举考':'[]','养吉斋丛录':'[]','救命书':'〔〕','清史稿':'[]','吏学指南':'[]','南平县志':'()','元典章刑部':'()'}
T2={'世说新语笺疏':'〔〕','青箱杂记':'[]','兵垒':'〔〕[]','公孙龙子注':'（）','八阵合变图说':'〔〕','铁围山丛谈':'[]','玉堂丛语':'［］'} # 子藏
T3={'孝经纪事':'（）','四书章句集注':'〔〕','潜夫论笺校正':'〔〕','颜氏家训集解':'〔〕','新语校注':'〔〕','法言义疏':'()','河南程氏遗书':'〔〕'} # 儒藏中的子部书
T5={'楚辞集注辩证后语':'【】〔〕'} # 诗藏
T4={'庄子集释':'【】（）','庄子注':'【】（）','庄子集解':'〔〕','老子注':'（）'}  # 道藏中的子部书
TP={'史藏':T,'子藏':T2,'儒藏':T3,'道藏':T4,'诗藏':T5};T={**T,**T2,**T3,**T4,**T5}
ALL={'四书章句集注':'〔','法言义疏':'(','河南程氏遗书':'〔','庄子注':'【（','庄子集释':'（'} # 注文就地连排在段中或源文件缺注文, 不分两头; 已逐书核过连号
KEEP={'庄子集释','庄子注'}  # 一书两套号: 注疏 【一】->[1], 校记 （一）->（1）
ok_=lambda x:x['title'] in TP.get(x['path'].split('/')[1],())
INL={'秘书监志','庙学典礼','通制条格','元统元年进士录','元婚礼贡举考'} # 注文就地写在注号后, 无另一头
QT=set('年月日人里百十千万石丈尺寸斗升匹户口卷篇事条州县郡国岁世等曰者子江文圭')
H='〇○零一二三四五六七八九十百'
XX=[]
def lcs(a,b):
    'a,b 数列 -> 配对下标(靠后优先)'
    n,m=len(a),len(b);L=[[0]*(m+1) for _ in range(n+1)]
    for i in range(n-1,-1,-1):
        for j in range(m-1,-1,-1): L[i][j]=L[i+1][j+1]+1 if a[i]==b[j] else max(L[i+1][j],L[i][j+1])
    i=j=0;o=[]
    while i<n and j<m:
        if a[i]==b[j] and L[i][j]==L[i+1][j+1]+1 and L[i+1][j]<L[i][j]: o.append((i,j));i+=1;j+=1
        elif L[i+1][j]>=L[i][j+1]: i+=1
        else: j+=1
    return o
def find(title,t):
    R=[];Q='|'.join(rf'{ST[k][0]}\s*[{NC}](?:\s*[{NC}]){{0,4}}\s*{ST[k][1]}' for k in re.findall('..',T[title]))
    for m in re.finditer(rf'()(?:{Q})',t):
        m=re.compile(rf'[^{NC}]*([{NC}](?:\s*[{NC}])*)[^{NC}]*').fullmatch(t,m.start(),m.end())
        if not any(c in H for c in m[1]): continue
        try: v=val(m[1])
        except Exception: continue
        if not v: continue
        hd=t[max(0,m.start()-9):m.start()].rstrip(' \u3000>-*')[-1:] in('\n','')
        pc=t[max(0,m.start()-1):m.start()]
        if pc and pc in '）)' and title in KEEP and m[0][0]=='【': pc='x'
        if pc and pc in '）)' and title!='元典章刑部':
            z=re.sub(r'\s','',t[max(t.rfind('（',0,m.start()),t.rfind('(',0,m.start()))+1:m.start()-1])
            if not any(c in H for c in z): pc='x'   # 前括号内非数字, 不是数字校改
        R.append([m.start(),m.end(),v,hd,0,pc,m[0].lstrip('\\')[0]])
    if title=='辽史':
        # 注文在「※校勘记」之后, 行首作 "一一："; 正文里另有写坏成 "」一一：" 的注号
        sec=[(m.end(),(re.compile(r'\n#|\n※|\Z').search(t,m.end())).start()) for m in re.finditer(r'※校勘记>?',t)]
        for s,e in sec:
            for m in re.finditer(rf'(?<=\n)([{H}]{{1,4}})：',t[s:e]): R.append([s+m.start(),s+m.end(),val(m[1]),True,0,'\n','<'])
        for m in re.finditer(rf'」(?:\n\n)?([{H}]{{1,3}})：(?=\S|\n)',t):
            p=t.rfind('\n\n',0,m.start())+2;q=t[p:m.start()];s=m.start()+(q.count('「')>q.count('」'))
            if any(x<=m.start()<y for x,y in sec) or t[m.start()+1]=='\n': continue
            R.append([s,m.end(),val(m[1]),False,0,'','<'])
        R=[r for r in sorted(R)];R=[r for k,r in enumerate(R) if not k or r[0]>=R[k-1][1]]
    return R
def one(i):
    x=D[i];ti=x['title']
    if not ok_(x): return None
    hs,bs=loadD(x);t=''.join(bs);R=find(ti,t)
    R0=R
    for r in R0:   # 就地连排者全认; 但 （五）〔六〕 一类数字校改除外
        if r[6] in ALL.get(ti,''):
            z=re.match(rf'\s*〔\s*([{H}\s]+)〕',t[r[1]:r[1]+12]);r[4]=0 if z else 1
    R=[r for r in R0 if r[6] not in ALL.get(ti,'')]
    if ti in INL:
        pv=0
        for r in R: r[4]=1
    else:
        g=[];k=0;prev=None
        while k<len(R):       # 一组正文钩子 + 紧接的一组注文
            A=[]
            while k<len(R) and not R[k][3]: A.append(k);k+=1
            B=[]
            while k<len(R) and R[k][3]: B.append(k);k+=1
            u=[q for q in A if not(R[q][5] in '）)' and R[q][5])] or A
            if len(u)*len(B)<4e6:
                for p,q in lcs([R[z][2] for z in u],[R[z][2] for z in B]): R[u[p]][4]=R[B[q]][4]=1
        # 未配对者: 须与前后已认定的注号连号
        for hd in(False,True):
            z=[r for r in R if r[3]==hd]
            for _ in(1,2):
                for a,r in enumerate(z):
                    if r[4]: continue
                    l=z[a-1] if a else None;n=z[a+1] if a+1<len(z) else None
                    if r[5] and r[5] in '）)〗': continue
                    if (l and l[4] and l[2]+1==r[2]) or (n and n[4] and n[2]==r[2]+1): r[4]=2
            # 体例无歧义者, 或前非校改括号、后非量词者, 亦认作注号
            for r in z:
                if r[4]: continue
                w=re.sub(r'\s','',t[r[0]:r[1]]);nx=t[r[1]:r[1]+1]
                if ti in('辽史','元典章刑部'): r[4]=3
                elif not(r[5] and r[5] in '）)〕]') and not('十' in w or '百' in w) and (r[3] or nx not in QT):
                    if r[5]=='x' and not r[3]: XX.append((ti,t[max(0,r[0]-14):r[1]+8].replace('\n','⏎')));continue  # （误）〔四〕 是校改
                    r[4]=3
    R=R0
    ends=np.cumsum([len(b) for b in bs]);out=[];dele=[];rows=[];skip=[];q=0;cnt=collections.Counter()
    isH=lambda c:'\u3400'<=c<='\u9fff' or c>='\U00020000' or '\ue000'<=c<'\uf900'
    for s,e,v,hd,ok,_,sy in R:
        fs=int(np.searchsorted(ends,s,'right'));cross=fs!=int(np.searchsorted(ends,e-1,'right'))
        if not ok or cross: skip.append((t[max(0,s-12):e+10].replace('\n','⏎'),ok,cross));continue
        w=f'（{v}）' if ti in KEEP and sy=='（' else f'[{v}]'
        out.append((s,e,w+' '*(w[0]=='[' and t[e:e+1]=='(')));cnt[fs]+=1
        rows.append([x['path'],ti,'未分' if sy in ALL.get(ti,'') else '注文' if hd else '正文',''.join(c for c in t[max(0,s-12):s] if isH(c))[-6:],re.sub(r'\s','',t[s:e]),w,''.join(c for c in t[e:e+12] if isH(c))[:6]])
        dele.append((s,''.join(c for c in t[s:e] if isH(c))))
    L=[];q=0
    s0=0
    for j,(fn,h,b) in enumerate(zip(filesof(x),hs,bs)):
        e0=s0+len(b);o=[];c=s0
        for s,e,w in out:
            if s0<=s<e0: o.append(t[c:s]);o.append(w);c=e
        o.append(t[c:e0]);s0=e0
        if not DRY: open(fn,'w',encoding='utf8',newline='').write(addm(h,'notes',cnt[j])+''.join(o))
    # 供核对: 被换掉的汉字在原文汉字序列中的位置
    P=[];hi=0;c=0
    for s,z in dele:
        hi+=sum(map(isH,t[c:s]));c=s;P.append((hi,z))
    st=collections.Counter(('注文' if r[3] else '正文')+('配' if r[4]==1 else '连号' if r[4]==2 else '体例' if r[4] else '留') for r in R)
    return i,P,rows,skip,st,[t[max(0,r[0]-9):r[1]+7].replace('\n','⏎') for r in R if r[4]==3 and not r[3]]
DRY='dry' in sys.argv
if __name__=='__main__':
    I=[i for i,x in enumerate(D) if ok_(x)]
    with Pool(4) as p: Z=[z for z in p.map(one,I,chunksize=1) if z]
    for i,P,rows,skip,st,z3s in Z: print(D[i]['title'],D[i]['path'].split('/')[2],len(rows),dict(st),'留:',[s[0] for s in skip[:14]],'体例:',[t3 for t3 in z3s[:60]])
    print('合计',sum(len(z[2]) for z in Z),'汉字',sum(len(q[1]) for z in Z for q in z[1]),'未动',sum(len(z[3]) for z in Z))
    if not DRY:
        pickle.dump({z[0]:z[1] for z in Z},open(S+'/work/zh.pkl','wb'));pickle.dump([r for z in Z for r in z[2]],open(S+'/work/zhrows.pkl','wb'))
        import json as J
        for z in Z:
            if 'notes' in D[z[0]]: raise SystemExit('须先重跑 dzg.py')
            D[z[0]]['chars']-=sum(len(q[1]) for q in z[1]);D[z[0]]['notes']=len(z[2])
        J.dump(D,open(S+'/work/dzg.json','w'),ensure_ascii=False)
