import json,glob,collections,numpy as np
S='/tmp/claude-0/s/904275036739/scratchpad/'
import sys;sys.path.insert(0,S+'work')
import fold
F=fold.build()
E=collections.defaultdict(set)
for f in glob.glob(S+'cjkvi/r/*.txt'):
    for l in open(f,encoding='utf8'):
        p=l.split('#')[0].strip().split(',') if ',' in l else l.split('\t')
        if len(p)>=3 and len(p[0])==1 and len(p[2].strip()[:1])==1 and '<' not in l[:1]:
            a,b=int(F[ord(p[0])]),int(F[ord(p[2].strip()[0])])
            if a and b and a!=b: E[a].add(b);E[b].add(a)
L=json.load(open(S+'work/subs_all.json'))
manual='着著 防X 会㑹 旨㫖 策䇿 微㣲 护䕶 蒙䝉 几㡬 点㸃 丧䘮 叙敍 传𫝊 历厯 阴隂 于扵 谷榖 疏䟽 疏疎 疏踈 参㕘 虚虗 看㸔 幼㓜 发𤼵 寝㝱'.split()
no=set('己已巳 日曰 上右 义议 浓厚 天夭 但伹 裹里 华花 问间 官宫 二三 一二 太大 第弟 乌鸟 他它 束东 匕七 曰日 和龢 以已 邪耶 间闲 尝常 复覆 辩辨 利痢 他佗 只祇 只秖 知智 无毋 辞词 唯惟 才材 反返 弃去 犹由 与予 女汝 见现 说悦 坐座 大太 弟悌 县悬 奉捧 莫暮 然燃 孰熟 债责 景影 内纳 受授 不否 无亡 共供 士仕 舍捨 皇黄 伯百 百佰 生性 亡忘 诸之 小少 而如 罪辠'.split())
no|={w[::-1] for w in no}

gb=lambda ch: 0x4e00<=ord(ch)<0xa000 and ch.encode('gb2312','ignore')!=b''
isx=lambda ch: ord(ch)<0x4e00 or ord(ch)>0xffff
T=collections.defaultdict(collections.Counter)
for x,y,c,_,_ in L:
    if x!='防' and y!='防':
        if gb(x) and not gb(y): T[y][x]+=c
        if gb(y) and not gb(x): T[x][y]+=c
ex={'著':'着'};rej=[]
WL=set('焰𦦨 哉㢤 纸𥿄 裕𥙿 欲𣣔 缚䌸 宁𩕳 叠㲲 降䧏 跳𨁝 蚕𧖟 牟𤚥 蔬𬞞 冤𡨚 衷𠂻 袍𫀆 起𧺫 紫𬗋 导𨗳 痕㾗 复𣸪 柒㭍 岐𡵨 袂𬒮 开𨳩 管𬋩 款𣢾 敲𫾣 褊𥚹 述𫐠 褶𫌇 麟𬴊 矛𥎞 样㨾 浚𤀹 榷㩁 简𫈉'.split())
for r,t in T.items():
    tot=sum(t.values()); best=None
    for g,c in t.most_common(3):
        if ord(g) in E[ord(r)] and c>=.3*tot and c>=3: best=g;break
    g,c=t.most_common(1)[0]
    if not best and isx(r) and c>=10 and c>=.6*tot and g+r not in no: best=g
    if best and ord(best) not in E[ord(r)] and best+r not in WL: best=None
    if best and best+r not in no and r+best not in no: ex[r]=best
    elif c>=60: rej.append((c,g+r))
# 表内异体->常用字 但语料少见者
for w in '粗麁 只祇 只秖 佑祐 但伹 貌貎 柳桞 概槩 窗忩 檗蘖 沉沈 熏薰 已己 已巳 众觽 垓姟 绛綘 群髃 登豋 即卽 锻煅 煅煆 博慱 无旡 捻撚 昧昩'.split(): ex[w[1]]=w[0]
json.dump(ex,open(S+'work/extra.json','w'),ensure_ascii=False)
print(len(ex),' '.join(v+k for k,v in list(ex.items())[:500]))
print('无表依据', ' '.join(v+k for k,v in ex.items() if ord(v) not in E[ord(k)])[:900])
print('rej',sorted(rej,reverse=True)[:90])
