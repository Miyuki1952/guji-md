import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from common import *
import pickle,csv,collections,urllib.parse as U,shutil,kr as KM
for r_,_,f_ in os.walk(OUT+'/对照'):   # 清掉早于本次流程的旧分卷
    for x_ in f_:
        if x_.endswith('.md') and os.path.getmtime(f'{r_}/{x_}')<os.path.getmtime(S+'/work/zh.pkl'): os.remove(f'{r_}/{x_}')
D=json.load(open(S+'/work/dzg.json'));K=json.load(open(S+'/work/kr.json'));KD={x['id']:x for x in K}
C={q['i']:q for q in json.load(open(S+'/work/coll.json'))};R=json.load(open(S+'/work/rel.json'));MU=json.load(open(S+'/work/multi.json'));MD={m['i']:m for m in MU if m['b']=='D'}
WL={int(k):v for k,v in json.load(open(S+'/work/wild.json')).items()}
fx=lambda i:WL.get(i,(0,0))[0]+(C[i]['fang'] if i in C else 0)+(MD[i]['c'].get('乱码',0) if i in MD else 0)
in_=lambda i:(C[i]['ins'] if i in C else 0)+(MD[i]['c'].get('已补',0) if i in MD else 0)
dc=lambda i:WL.get(i,(0,0))[1]+D[i].get('dec',0)+(C[i]['pua'] if i in C else 0)+(MD[i]['c'].get('代码字',0) if i in MD else 0)
PT=json.load(open(S+'/work/pua_tab.json'));VF=json.load(open(S+'/work/vf.json'))
os.makedirs(OUT+'/目录',exist_ok=True)
# 修复后重建分卷目录
for i,x in enumerate(D):
    if (fx(i) or in_(i) or dc(i)) and x['files']>1:
        p=OUT+'/'+x['path'];d=os.path.dirname(p);s=open(p,encoding='utf8').read();toc=[]
        for f in sorted(os.listdir(d)):
            if f=='README.md': continue
            b=open(d+'/'+f,encoding='utf8').read().split('\n---\n\n',1)[1].split('\n\n')[1:]
            hs=[y.lstrip('# ').strip() for y in b if y.startswith('#')]
            lab=(hs[0] if len(hs)==1 else f'{hs[0]} … {hs[-1]}') if hs else b[0][:24].split('\n')[0]
            toc.append(f'- [{f[:-3]}]({f}) {lab}')
        i0=s.index('\n---\n\n')+6; open(p,'w',encoding='utf8').write(s[:i0]+f"# {x['title']}\n\n"+'\n'.join(toc)+'\n')
byi=collections.defaultdict(list);byk=collections.defaultdict(list)
order={'同书':0,'文同题异':1,'同题异本':2,'大段互见':3,'殆知阁本为部分':4,'Kanripo本为部分':5}
for r in R: byi[r['i']].append(r);byk[r['k']].append(r)
st=lambda v:min((r['rel'] for r in v),key=order.get) if v else '仅此库'
def W(n,h,rows):
    with open(f'{OUT}/目录/{n}','w',encoding='utf-8-sig',newline='') as f: w=csv.writer(f);w.writerow(h);w.writerows(rows)
key=lambda r:(order[r['rel']],-min(r['ca'],r['cb']))
sd=collections.Counter();sk=collections.Counter();rows=[]
for i,x in enumerate(D):
    s=st(byi[i]);sd[s]+=1;x['st']=s;q=C.get(i)
    rows.append([x['title'],x['cat'],x['chars'],x['files'],s,q['k'] if q else '',fx(i),in_(i),dc(i),x['path']])
W('殆知阁.csv',['书名','分类','字数','文件数','对照状态','Kanripo主对应','修复防字数','补回丢字数','解码代码字数','路径'],rows);rows=[]
for x in K:
    if not x['chars']: continue
    s=st(byk[x['id']]);sk[s]+=1;x['st']=s
    b=sorted(byk[x['id']],key=key)[:1]
    rows.append([x['id'],x['title'],x['dyn'],x['author'],x['cat'],x['base'],x['chars'],x['files'],s,D[b[0]['i']]['path'] if b and order[b[0]['rel']]<2 else '',x['un'],x['path'],x['sha']])
W('Kanripo.csv',['编号','书名','朝代','作者','分类','底本','字数','文件数','对照状态','殆知阁主对应','未还原外字数','路径','源commit'],rows)
W('对勘总表.csv',['殆知阁书名','Kanripo编号','Kanripo书名','关系','覆盖率_殆知阁','覆盖率_Kanripo','异文','殆缺','京缺','大段差异','殆阙字可补','修复防字','殆知阁路径','Kanripo路径','校勘记'],
 [[D[i]['title'],q['k'],KD[q['k']]['title'],q['rel'],q['cov_dz'],q['cov_kr'],q['sub'],q['dz_miss'],q['kr_miss'],q['big'],q['fill'],q['fang'],D[i]['path'],KD[q['k']]['path'],q['path']] for i,q in sorted(C.items())])
W('全部关系.csv',['殆知阁书名','Kanripo编号','Kanripo书名','关系','指纹重合_占殆知阁','指纹重合_占Kanripo','题名相似','殆知阁路径','Kanripo路径'],
 [[D[r['i']]['title'],r['k'],KD[r['k']]['title'],r['rel'],r['ca'],r['cb'],r['ts'],D[r['i']]['path'],KD[r['k']]['path']] for r in sorted(R,key=lambda r:(r['i'],key(r)))])
ORTH=set('馀余 迳径 锺钟 谘咨 借藉 钜巨 韂卫 仇雠 它他 阁合 迭叠 闲间 销消 链炼 燕宴 复覆 浓厚 瞠嗔 沪沪 他它 于於 辩辨 辨辩 耶邪 邪耶 坐座 座坐 才材 材才 已以 以已 涂途 途涂 奈柰 群羣 鉴监 向嚮 弦絃 弦弦 余馀 径迳 傍旁 旁傍 弟第 第弟 太大 大太 唯惟 惟唯 维惟 惟维 却卻 著着 着著 藉借 间闲 磐盘 盘磐 寮僚 沉沈 沈沉'.split())
import glob as _g
SR=os.path.join(OUT,'目录','疑误清单');os.makedirs(SR,exist_ok=True);HT=collections.defaultdict(list);HN=collections.Counter()
ZR=pickle.load(open(S+'/work/zhrows.pkl','rb'));ZD=os.path.join(OUT,'目录','注号整理');os.makedirs(ZD,exist_ok=True);ZB=collections.defaultdict(list)
for r in ZR: ZB[r[1]].append(r)
ZL=int(__import__('re').search(r'未动 (\d+)',open(S+'/work/chain.log').read())[1]);ZN=collections.Counter(v[0][0].split('/')[1] for v in ZB.values())
for z,v in ZB.items():
    with open(f'{ZD}/{z}.csv','w',encoding='utf-8-sig',newline='') as f: w=csv.writer(f);w.writerow(['路径','书名','位置','前文','原注号','改为','后文']);w.writerows(v)
DR=pickle.load(open(S+'/work/ding.pkl','rb'));DK=set();DC=collections.defaultdict(collections.Counter)
_MP={m['i']:m['path'] for m in MU if m['b']=='D'};DZ=os.path.join(OUT,'目录','订正记录');os.makedirs(DZ,exist_ok=True);DB=collections.defaultdict(list)
for r in DR: DK.add((r[12],*r[13]))
for r in DR: DB[r[0].split('/')[1]].append(r[:12]+[_MP.get(r[12],'')]);DC[r[7]][r[0].split('/')[1]]+=1
for z,v in DB.items():
    with open(f'{DZ}/{z}.csv','w',encoding='utf-8-sig',newline='') as f: w=csv.writer(f);w.writerow(['路径','书名','篇章','前文','原作','订正为','后文','类别','对勘结论','独立证本数','他书数','他书(节)','校勘文件']);w.writerows(v)
for m in MU:
    if m['b']!='D': continue
    for k,h,a,x,y,b,ind,n,bk in m.get('hot',[]):
        if (m['i'],h,a,x,y,b) in DK: continue
        t='用字' if x+y in ORTH else '异文';HN[k,t]+=1;HT[m['base'].split('/')[1]].append([m['title'],h,a,x,y,b,t,k,ind,n,bk,m['path']])
for z,v in HT.items():
    v.sort(key=lambda r:(r[6]!='异文',-(r[8]*3+min(r[9],9))))
    with open(f'{SR}/{z}.csv','w',encoding='utf-8-sig',newline='') as f: w=csv.writer(f);w.writerow(['书名','篇章','前文','殆知阁','证本','后文','类型','对勘结论','独立证本数','他书数','他书(节)','校勘文件']);w.writerows(v)
shutil.copy(S+'/work/wild.csv',OUT+'/目录/他书补字.csv')
KS=['多证异','同版互证','有古本','CBETA已订','京本独异','第三方独异','别本独异','分歧','单证异','乱码','已补','他书证异','他书证殆','篇段多证','篇段两存','篇段单证','同源补□']
SG_=[m for m in MU if m.get('seg')];WM_=json.load(open(S+'/wit/ws2.json'));W1_=sum(len(pickle.load(open(f,'rb'))) for f in _g.glob(S+'/wit/ws1/*.pkl'))
W('第三方校勘总表.csv',['库','书名','证本','多证异每万字']+KS+['正文路径','校勘路径'],[['殆知阁' if m['b']=='D' else 'Kanripo',m['title'],'；'.join(f"{w['name']}（{w['group']}，覆盖{w['cov']:.0%}）" for w in m['w']),round(1e4*m['c'].get('多证异',0)/max(1,m['n']),1)]+[m['c'].get(k,0) for k in KS]+[m['base'],m['path']] for m in sorted(MU,key=lambda m:-m['c'].get('多证异',0))])
mis=sorted(l.split()[1] for l in open(S+'/work/get.log') if l.startswith('MISSING'))
W('Kanripo_未取得.csv',['编号','书名','原因'],[[m,KM.cat.get(m,{}).get('title',''),'目录有著录，GitHub 无公开仓库'] for m in mis]+[[x['id'],x['title'],'仓库存在但无正文文本'] for x in K if not x['chars']])
W('私用区字表.csv',['代码','解码为','支持处数','对勘总处数','见于书数'],[[f'U+{ord(k):04X}',*v] for k,v in PT['map'].items()])
W('私用区_适用书目.csv',['源文件','判定依据'],sorted(PT['books'].items()))
W('异体归一表.csv',['字','归一为'],sorted(json.load(open(S+'/work/extra.json')).items()))
lk=lambda p:U.quote('../'+p,safe='/')
g=collections.defaultdict(lambda:collections.defaultdict(list))
for i,x in enumerate(D):
    a,_,b=x['cat'].partition('/'); q=C.get(i)
    g['殆知阁_'+a][b or '（未分类）'].append(f"- [{esc(x['title'])}]({lk(x['path'])})"+(f" ⇄ [{q['k']}]({lk(KD[q['k']]['path'])}) · [校勘记]({lk(q['path'])})" if q else '')+(f" · [第三方]({lk(MD[i]['path'])})" if i in MD and MD[i]['path'] else ''))
for x in K:
    if x['chars']: a,b=x['cat'].split('/',1); g['Kanripo_'+a.replace(' ','_')][b].append(f"- [{x['id']} {esc(x['title'])}]({lk(x['path'])}) {x['dyn']} {x['author']}".rstrip())
nav=[]
for n in g:
    c=sum(map(len,g[n].values())); nav.append(f'- [{n}](目录/{U.quote(n)}.md) — {c} 部')
    open(f'{OUT}/目录/{n}.md','w',encoding='utf8').write(f'# {n}（{c} 部）\n\n'+'\n\n'.join(f'## {b}（{len(v)}）\n\n'+'\n'.join(v) for b,v in g[n].items())+'\n')
os.makedirs(OUT+'/tools',exist_ok=True)
open(OUT+'/tools/guji.py','w').write('''#!/usr/bin/env python3
"""古籍库检索（仅标准库）。
  guji.py find 论语            按书名/作者/编号查书（简繁均可尝试），列出路径与对应本
  guji.py grep 学而时习之 [-p 殆知阁/儒藏] [-n 20]   全文检索
  guji.py show <路径>          打印一部书全文（自动拼接分卷）
"""
import argparse,csv,pathlib,subprocess,sys
R=pathlib.Path(__file__).resolve().parent.parent
def rows(n): return csv.DictReader(open(R/'目录'/n,encoding='utf-8-sig',newline=''))
def find(a):
    fold={r['字']:r['归一为'] for r in rows('异体归一表.csv')}
    z=lambda s:''.join(fold.get(c,c) for c in s)
    q=z(a.q);ids=set()
    for r in rows('殆知阁.csv'):
        if q in z(r['书名']): ids.add(r['Kanripo主对应']);print('殆知阁',r['书名'],r['字数']+'字',r['对照状态'],r['Kanripo主对应'],r['路径'],sep='\\t')
    for r in rows('Kanripo.csv'):
        if r['编号'] in ids or any(q in z(r[k]) for k in('书名','作者','编号')): print('Kanripo',r['编号'],r['书名'],r['朝代'],r['作者'],r['底本'],r['字数']+'字',r['路径'],sep='\\t')
def grep(a):
    # 字间可夹注号 [n]; 先由 grep 定位整行, 再截取前后文
    import re
    c=r'(?:\\[\\d{1,3}\\]|（\\d{1,3}）)?'.join(map(re.escape,a.q));rx=re.compile('.{0,30}'+c+'.{0,40}');k=0
    p=subprocess.Popen(['grep','-rnP','--include=*.md',c,a.p],cwd=R,stdout=subprocess.PIPE,text=True,encoding='utf8')
    for l in p.stdout:
        f,n,t=l.rstrip('\\n').split(':',2)
        for m in rx.finditer(t):
            if k>=a.n: p.kill();print(f'…只显示前 {a.n} 条（-n 调整）');return
            k+=1;print(f'{f}:{n}:{m[0]}')
def show(a):
    p=R/a.path
    for f in (sorted(x for x in p.parent.iterdir() if x.name!='README.md') if p.name=='README.md' else [p]): print(f.read_text(encoding='utf8').split('\\n---\\n',1)[-1])
P=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);s=P.add_subparsers(required=True)
x=s.add_parser('find');x.add_argument('q');x.set_defaults(f=find)
x=s.add_parser('grep');x.add_argument('q');x.add_argument('-p',default='殆知阁');x.add_argument('-n',type=int,default=30);x.set_defaults(f=grep)
x=s.add_parser('show');x.add_argument('path');x.set_defaults(f=show)
a=P.parse_args()
try: a.f(a)
except BrokenPipeError: sys.stderr.close()
''')
T=lambda k:sum(q[k] for q in C.values())
MT=lambda k:sum(m['c'].get(k,0) for m in MU)
tb=lambda c:'；'.join(f'{k} {v}' for k,v in c.most_common())
kn=sum(1 for x in K if x['chars'])
EN=collections.Counter(w['name'].split('·')[1] for m in MU for w in m['w'] if w['kind']=='br');KD_=collections.Counter(w['kind'] for m in MU for w in m['w'])
DE=[('形近讹','「金刚七曰」→「七日」，以及人入、遣遗、剌刺、戌戍等'),('补□','后汉书「□中尚方」→「敕中尚方」'),('编码丢字','毛诗「骙∅」→「骙骙」；录入时整字丢失'),('繁简转换','「九州岛」→「九州」，「百链」→「百炼」，「依例程」→「依常式」'),('乱码字','后汉书「韂羽」→「卫羽」；一书之中成批错成同一个怪字'),('「防」乱码','「杳杳防防」→「杳杳冥冥」'),('拆字复原','「守亻卒」→「守倅」，「战忄栗」→「战栗」'),('讹字','晋书「大昆」→「大祲」；字形不近，证据要求更高'),('脱字','庄子「夫昭昭生于冥」→「生于冥冥」'),('衍重','资治通鉴注「浙西观察察使」→「观察使」')]
ACC=json.load(open(S+'/work/acc.json'))['t']
open(OUT+'/README.md','w',encoding='utf8').write(f'''# 古籍全文 Markdown 库：殆知阁 × 京大 Kanripo

| 库 | 部数 | 汉字数 | 文字 | 来源 |
|---|---|---|---|---|
| [殆知阁](殆知阁) | {len(D):,} | {sum(x['chars'] for x in D):,} | 简体 | `garychowcmu/daizhigev20` @ `4a6d6f2` |
| [Kanripo](Kanripo) | {kn:,} | {sum(x['chars'] for x in K):,} | 繁體 | 京都大学 Kanseki Repository，`github.com/kanripo/<编号>`，各书 commit 见目录 |
| [对照/校勘记](对照/校勘记) | {len(C):,} 对 | | | 本库逐字对勘生成 |

## 怎么用

- 查书：`python3 tools/guji.py find 论语`；全文检索：`python3 tools/guji.py grep 学而时习之 -p 殆知阁/儒藏`；读整部：`python3 tools/guji.py show <路径>`
- 机器索引（CSV，UTF-8 BOM）：`目录/殆知阁.csv`、`目录/Kanripo.csv`、`目录/对勘总表.csv`、`目录/全部关系.csv`
- 只取部分内容，不必整库下载：`git clone --depth 1 --filter=blob:none --sparse <仓库地址>`，再 `git sparse-checkout set 目录 tools 殆知阁/儒藏`
- 约 380 KB 以下的书是单个 `.md`；更大的书是一个文件夹，`README.md` 为分卷目录，正文为 `001.md`、`002.md`……

## 分类目录

{chr(10).join(nav)}

## 两库对照结果

- 殆知阁：{tb(sd)}
- Kanripo：{tb(sk)}
- 对勘 {len(C):,} 对：异文 {T('sub'):,} 处，殆知阁缺 {T('dz_miss'):,} 处，Kanripo 缺 {T('kr_miss'):,} 处，大段差异 {T('big'):,} 处

配对靠正文指纹（八字组抽样）加书名相似度自动判定，未经人工逐部审核。「仅此库」只表示没有达到匹配阈值。同一书的不同版本、注本可能被判为「同书」，覆盖率低的条目请自行核对。
校勘记格式：`前文〔殆知阁｜Kanripo〕后文`，∅ 表示没有。简繁、常见异体、己已巳已归一，不列为异文。异文不等于讹误，未判断孰是。

## 第三方校勘

另取独立来源再校一遍：有整部证本的 {len(MU)-len(SG_):,} 部（其中 {sum(1 for m in MU if m['b']=='D' and m['i'] not in C and not m.get('seg')):,} 部是没有 Kanripo 对应本的殆知阁书），没有整部证本、改用篇段互校的 {len(SG_):,} 部（见下文）。结果在 `对照/第三方校勘/`，汇总在 `目录/第三方校勘总表.csv`。

| 证本 | 版本 | 说明 |
|---|---|---|
| CBETA 官方 XML | `cbeta-org/xml-p5` @ `7a838f6`（2026-12-02） | 含宋、元、明、宫等历代藏经异读 |
| 维基文库新版 | 官方转储 `zhwikisource-20261201`（CC BY-SA 4.0，见维基文库条款） | 按书名取 10,073 部；另把书名对不上的其余条目也全部取来，按正文指纹配对，又得 {len(WM_):,} 部（清、明实录，四库与四部丛刊别本等）和单篇诗文 {W1_:,} 篇。校勘文件列出条目日期和站内「校对等级」（多数条目未评级） |
| 维基文库旧抓取 | `michiboo/Classical_Chinese_Wikisource` @ `5acdca0`（2019-04） | 仅在新版没有匹配时使用 |
| 京大 Kanripo 其他版本 | `github.com/kanripo/<编号>` 的非主分支，commit 见各校勘文件 | 高麗藏影印本 {EN['高麗藏影印本']:,} 部次、文淵閣四庫本 {EN['文淵閣四庫全書本']:,} 部次、正統道藏三家本 {EN['正統道藏三家本']:,} 部次、道藏輯要各本 {EN['原版道藏輯要']+EN['重刊道藏輯要']+EN['重刊道藏輯要(jye)']:,} 部次、四部叢刊本 {EN['四部叢刊本']:,} 部次；与主本全同的分支不列 |
| 四部叢刊逐页本 | 维基文库 `Page:` 名字空间，同上转储 | 初编、续编、三编共 454 种，用上 {KD_['sbp']:,} 部次。同京大四部丛刊本基本是同一份录入（只差阙字占位），同书只算一票；价值在京大未收的书 |
| 《古今圖書集成》《永樂大典》逐页本 | 同上 | 只用来校殆知阁所收的同名录文，{KD_['ls']:,} 部；没有拿它们的引文去校其他书 |
| 有扫描底本的录文 | 维基文库 `Page:` 名字空间，同上转储 | {KD_['pg2']:,} 部次：中華書局影印本《文苑英華》、嘉靖本《三國志通俗演義》、《晉書斠注》《後漢書集解》《唐文粹》等，底本册名见各校勘文件。多数未经人工校对 |
| 全唐诗、宋词等 | `chinese-poetry` @ `b8594f8`、`langkong/corpus` @ `c954654` | |
| 中医古籍 700 | `xiaopangxia/TCM-Ancient-Books` @ `db0155d` | 未注明来源，且多与殆知阁一字不差，**只列参考，不作证据**；维基文库中的简体转贴条目同样处理 |

同一系统的本子只算一票：高麗藏是大正藏的底本，与 CBETA 合算一票；正統道藏的涵芬樓本与三家本合算一票；Kanripo 佛部源自 CBETA，合算一票；同一版本的两次录入（如京大文渊阁本与维基四库本）合算一票；与 Kanripo 或殆知阁同读极高的本子也归并。另有「同缺检验」：殆知阁因编码丢掉的生僻字，如果某个本子在同样的位置也大半缺字，就说明两者出自同一份电子本（如维基文库未标版本的《普濟方》《類經》），判为同源，不计票；但同源本若与独立证本同读、只有殆知阁不同，说明这个错是殆知阁这份转抄时新添的，订正时用作旁证；据此判定的有 {sum(1 for m in MU if m['b']=='D' for w in m['w'] if w.get('same')):,} 部次。谱系由程序按异文重合度判定。

| 标记 | 含义 | 处数 |
|---|---|---|
| 多证异 | 两个以上独立证本读法相同，且都与殆知阁不同；最值得先查 | {MT('多证异'):,} |
| 同版互证 | 京大与维基各自录入同一版本，读法一致而与殆知阁不同；可确定该版本如此，但只算一个版本的证据 | {MT('同版互证'):,} |
| 有古本 | 殆知阁与今本不同，但宋、元、明等某部古藏经（含高麗藏影印本）正作此读，不宜轻改 | {MT('有古本'):,} |
| CBETA已订 | 殆知阁沿用大正藏等底本原字，CBETA 已校改 | {MT('CBETA已订'):,} |
| 京本独异 | 第三方支持殆知阁，只有 Kanripo 不同 | {MT('京本独异'):,} |
| 第三方独异 | Kanripo 支持殆知阁，只有第三方不同；只计数，不逐条列出 | {MT('第三方独异'):,} |
| 别本独异 | 只有京大的另一版本不同，京大主本和其他本都支持殆知阁；只计数 | {MT('别本独异'):,} |
| 分歧 / 单证异 | 各本互异 / 只有一个（或一系）证本不同 | {MT('分歧'):,} / {MT('单证异'):,} |

### 他校：用其他书的引文作证

每条异文取前后各 4 字，到京大全库、《古今圖書集成》《永樂大典》和维基文库各书里找相同的上下文，看别的书在这个位置写什么（已排除同一部书及其别本）。校勘条目末尾的「他书：殆 1、异 5」表示 1 部书同殆知阁、5 部书同证本。

- 他书证异（至少两部他书同证本，没有同殆知阁的）：{MT('他书证异'):,} 处
- 他书证殆（至少两部他书同殆知阁，没有同证本的）：{MT('他书证殆'):,} 处；这类不宜改动

### 篇段互校：没有整部证本的书

有 {len(SG_):,} 部殆知阁书在各来源里都找不到整部的对应本，但其中许多篇章见于别的书：总集与别集互收，实录、奏议被政书和选本转录，注本含有白文，方志、类书引用前代书。做法是把这些书与京大全库、维基文库各书和单篇、四部丛刊逐页本、《古今圖書集成》《永樂大典》以及殆知阁库内其他书逐段比对，凡连续 50 字以上文字相同的篇段（容许少量异文）都取来对勘；注文把正文切碎的注本（如水经注疏、论衡校释、黄帝素问），则与白文本整体对齐，只校正文，注文不在其内。

- 覆盖：这些书共 {sum(m['n'] for m in SG_)/1e8:.2f} 亿字，其中 {sum(m['n']*m['w'][0]['cov'] for m in SG_)/1e8:.2f} 亿字找到了可对勘的篇段；覆盖过半的 {sum(m['w'][0]['cov']>=.5 for m in SG_):,} 部，不足一成的 {sum(m['w'][0]['cov']<.1 for m in SG_):,} 部。没有覆盖到的文字仍然未经对勘。
- 计票：题名相同或互相包含的书只算一种；殆知阁库内其他书合计最多算一票，与底本几乎一字不差的判为同源，不计票。
- 标记：篇段多证（两种以上书读法相同而与底本不同，没有书支持底本）{MT('篇段多证'):,} 处；篇段两存（两种读法都有书作证）{MT('篇段两存'):,} 处，只列出多数反对底本的；篇段单证 {MT('篇段单证'):,} 处，只列三字以内的；单纯异体不列。
- 同源补字：来源未注明的简体转贴本与殆知阁几乎全同，不能当证据；但殆知阁因编码丢掉的字（□、防、私用区代码），同源本里有的仍完整，这类位置据以复原，标「同源补□」{MT('同源补□'):,} 处，或并入「乱码」「代码字」「已补」。
- 引文、选本常有删改，同题材的书也会改写，所以这类异文的可靠程度低于整部证本，订正条件相应更严（形近讹须三种以上他书作证）。

**还没订正的疑误在 `目录/疑误清单/`**：除去下节已订正入正文的，证本与他书都不支持殆知阁的还有 {sum(HN.values()):,} 处，按部类分文件，可能性大的排在前面；其中「用字」类（馀余、迳径等）{sum(v for (k,t),v in HN.items() if t=='用字'):,} 处一般不算错。他书引文常有节略改写，且辗转相抄，书数不等于独立证据数。字序颠倒（如「圣神」「神圣」）在校勘文件里会拆成一处脱、一处衍两条，读的时候请连着看。

校勘文件里的标记只说明各本支持情况，不是最后的是非判断。

## 审定订正

证据够强的讹误已经订正进殆知阁正文，共 **{len(DR):,}** 处，涉及 {len({r[0] for r in DR}):,} 部书。每处都记在 `目录/订正记录/<部类>.csv`（前文、原作、订正为、后文、类别、证本数、他书数），文件头 `corrected` 为处数，照记录可以逐处改回。校勘文件里〔 〕内写的仍是**订正前**的原读。

| 类别 | 例 | 处数 |
|---|---|---|
{chr(10).join(f"| {k} | {e} | {sum(DC[k].values()):,} |" for k,e in DE)}

各部类：{'；'.join(f'{k} {v:,}' for k,v in collections.Counter(r[0].split('/')[1] for r in DR).most_common())}。

条件：没有任何他书支持原读，且原读连同前后字（五字左右）在全库其他书里一次也不见，证本的读法则有他书作证；只有一个版本作证的，对他书数目要求更高。维基文库的条目常与殆知阁同出一份电子本，它们与殆知阁同读时不当作有力的反证，但只要出现，订正所需的他书数就提高到它的四倍以上。形近讹如果只有篇段或单一版本作证，而原读与证本读法同音，或原读能与邻字组成常见的词，除非是常见的固定讹字对或他书数较多，都当作可能两可的异文，留在疑误清单不改。例外有三类：「补□」「乱码字」中有些只凭两个以上独立证本，没有他书佐证，另有 {sum(r[8]=='同源补' for r in DR):,} 处「补□」据同源本复原（对勘结论一栏写「同源补」）；「拆字复原」是把录入时拆开的偏旁拼回原字，依据字形结构，不靠他书；记录里的他书数为 0 即属此类。{ACC}

**有意没改的**：

- 通假、异体、避讳与两可的字：馀余、迳径、郄（姓）、仇雠、才材、圆圜、论议等。
- 族名、敌我称谓的改写（虏、敌、辽人、契丹等），多半是清人或后人改字，不是手误。
- 里数、年数、卷数等数字的多一少一，如「一十五里」与「十五里」。这类是真正的数字异文，不是注号，留在疑误清单。
- 说文、字典、释文、考异一类讨论字形的书，只补阙字、复原乱码和拆开的字。
- 点校本可能已据别本改过，今本与旧本不同未必是错；证据不到上述条件的，一律留在疑误清单。

## 点校本注号

点校本的注号原来用中文数字写在括号里（〔一〕、【三二】、[四]、\\<五>），检索、对勘时会混进正文。史藏 {ZN['史藏']} 部、子部、经部 {ZN['子藏']+ZN['儒藏']+ZN['道藏']} 部（子藏 {ZN['子藏']}，儒藏 {ZN['儒藏']}，道藏中的庄、老 {ZN['道藏']}）、诗藏 {ZN['诗藏']} 部书的注号已改成阿拉伯数字 `[1]`，共 **{len(ZR):,}** 处；正文里的注号和后面注文开头的注号一起改，仍然一一对应，**注文没有删**。例：史记「贪戾无厌，〔四〕虐杀不已」→「贪戾无厌，[4]虐杀不已」。辽史的注文原以「一一：」起头，正文另有写坏成「」一一：」的注号，也一并统一。

- 每处记在 `目录/注号整理/<书名>.csv`，文件头 `notes` 为处数。
- 只改能与注文配对、或前后连号、或体例上确是注号的。校改字（如「（七）〔十〕」）、公元年、页码、卷次、条目序号、算书的数目、类书的子目序号不动；另有 {ZL} 处形似注号而两可的（多在校改字旁）也留原样。
- 庄子集释、庄子注一书有两套号：注疏用【一】，校记用（一），分别改为 `[1]` 与 `（1）`，不会相混。
- 庄子注、河南程氏遗书的源文件只有注号、没有注文，注号照改保留，注文无从补。
- 子午流注说难（医藏）的注号与条目序号用同一写法，分不清，未改。其余部类普查过，经部的孝经纪事、四书章句集注和诗藏的楚辞集注（正文【一】、校记〔一〕，都改为 `[n]`）已一并处理；剩下的括号数字多是卷次、条目、年份，不是注号。
- 原来就用圈码或阿拉伯数字的（①、[7]），如顺宗实录、宋史全文、入蜀记，不会混进汉字，未改。
- `tools/guji.py grep` 会自动跳过夹在字间的 `[n]`、`（n）`。

## 对原文做过的处理

**殆知阁「防」字乱码**：源文件把大量 GBK 以外的字（㑹、㫖、䝉、䇿、㸃……）都错成了「防」。凡与 Kanripo 或第三方证本逐字对齐、可确定原字的，已改为对应通行字，共 **{sum(map(fx,range(len(D)))):,}** 处（据 Kanripo {T('fang'):,}，据第三方 {MT('乱码'):,}，其余据他书引文），每处在校勘记中标「乱码」，文件头 `repaired` 为处数。

**殆知阁私用区代码**：四库系电子本里，GBK 外的字被存成 Unicode 私用区代码（如 `U+EA20`＝玄、`U+EA1F`＝弘、`U+EF33`＝類），一般显示为空白或方框。已还原 **{sum(map(dc,range(len(D)))):,}** 处，文件头 `decoded` 为处数：

- 按字表解码 {sum(x.get('dec',0) for x in D):,} 处：代码与字的对应由对勘反推，共 {len(PT['map']):,} 个，见 `目录/私用区字表.csv`；只用于确认采用这套编码的 {len(PT['books']):,} 部书（`目录/私用区_适用书目.csv`）。留出检验（用一半书学表，拿另一半书检验）约 75 万处中 99.8% 与 Kanripo 一致，余下多为弘／洪、候／侯之类异文。
- 其余书的编码不同或一码多字，只在对应本恰好一字对一字、前后都吻合时逐处还原 {T('pua')+MT('代码字'):,} 处，校勘记中标「代码字」。这部分依据的是校本读法，不能再当作殆知阁支持该读法的证据。
- 没有对应本或对不上的，再用他书引文求字：前后文相同的他书在此处用字一致才补，共代码 {sum(v[1] for v in WL.values()):,} 处、「防」{sum(v[0] for v in WL.values()):,} 处，逐条列在 `目录/他书补字.csv`。用已知答案的字检验，准确率约 98.2%～99.3%，因此这部分估计有百分之一左右补错或补成异文。
- 尚有 {VF[4]:,} 处无法确定，代码原样保留，校勘记中显示为 〓。

**殆知阁丢字**：另有扩展 B 区以后的字整字缺失。凡前后文都对齐、恰缺一字、证本该字正属此类的，已补回 **{sum(map(in_,range(len(D)))):,}** 处，标「已补」，文件头 `restored` 为处数。（本库早期版本把上述私用区代码误当作丢字，在代码旁补字共 61 万余处，现已全部从源文件重新生成。）

**写回用字**：校勘时简繁、异体先归一再比较，写回正文时则以证本原字为准：繁体转简体，生僻异体换成通行字（㝠→冥、䝉→蒙），但归一表里意义不同或用作人名、地名的 {len(json.load(open(S+'/work/nofold.json')))} 个字照录本字（洺、祐、愬、卨、頫、攽、昫、蚡、髃、槃等，见 `tools/build/nofold.json`）。早期版本在这一步误用归一字，曾把洺写成洛、卨写成契、蚡写成鼢，现已全部从源文件重新生成。

没有对应本的书仍可能残留这些损坏，读到不通的「防」、方框或缺字请留意。除此处与「点校本注号」「审定订正」两节所列之外，未改动殆知阁的汉字；其余缺字、异文只列入校勘记。

**Kanripo**：去掉版面断行并合并段落（按行满与否推断，个别分段可能不准）；页码保留为 `<!-- p.底本_卷-页 -->`，表示其后段落起始于该页；双行夹注转为（ ），少数底本左右行颠倒的按语感统计调正；外字 `&KRnnnn;` 按 KR-Gaiji 表还原为本字或通行异体，表中无对应的 {sum(x['un'] for x in K):,} 处原样保留。

标题层级由规则识别，可能有漏判、误判。

## 未收全的部分

Kanripo 总目著录 10,148 部，其中 {len(mis)} 部在 GitHub 上没有公开仓库，{len(K)-kn} 部有仓库但没有正文，清单见 `目录/Kanripo_未取得.csv`。

## 授权

CBETA 注明限非商业使用，本库未收其全文，只在校勘记中引用短异文。维基文库内容按其 CC BY-SA 条款使用，须署名并以相同方式共享。

两处来源的授权条款均**未能核实**：殆知阁仓库没有许可证文件；Kanripo 请以其官网声明为准，其佛典部分标注来自 CBETA 编号体系，可能另有限制。公开发布或商用前请先确认。
''')
print(sd,sk,len(mis),len(C))
