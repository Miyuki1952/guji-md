# 审定规则 -> 订正决定
from tiers import *
import unicodedata,json
FN=set('之以而其于也者矣乎焉则乃且与及亦曰云为谓是此斯所有无不弗勿毋若如故即既又尔耳哉夫盖惟唯维')
NUM=set('〇○零一二三四五六七八九十百千万两廿卅')
ETH=set('虏胡夷狄敌贼汉满辽金蕃番戎蛮寇猺獞獠猓玀狪犵')
OKE=set('日曰 曰日 剌刺 刺剌 士土 土士 千干 干千 戌戍 戍戌 戊戍 戊戌 戌戊 戍戊 尢尤 王玉 玉王 母毋 毋母 待侍 侍待 侍恃 若苦 苦若 薄簿 簿薄 叉义 微徽 徽微 春舂 舂春 淮准 准淮 住往 往住 冶治 治冶 且旦 旦且 各名 名各 天夭 夭天 兔免 免兔 田由 由田 粱梁 梁粱 汩汨 享亨 亨享 侯候 候侯 儿几 壬王 王壬 睢雎 雎睢 甩用 古右 右古 密蜜 蜜密 列烈 情精 精情 清青 基其'.split())
CONV=set('迭叠 链炼 浓厚 实即 酰醯 合郃 狭陕 龠钥 艹草 郄却 酝蕴 仇雠'.split())-{'仇雠'}
NO=set('馀余 余馀 迳径 径迳 锺钟 钟锺 钜巨 巨钜 谘咨 咨谘 闲间 间闲 上右 右上 沪沪 复覆 覆复 侥徼 徼侥 盘磐 磐盘 纳内 内纳 阁合 合阁 阖合 合阖 符元 元符 炫衒 帖贴 贴帖 玄元 元玄 弘宏 宏弘 趾指 指趾 捆梱 扫埽 埽扫 振赈 赈振 乡向 响向 向响 倘傥 傥倘 猝卒 卒猝 趣趋 趋趣 悬县 县悬 暮莫 莫暮 煞杀 杀煞 叶协 协叶 辩辨 辨辩 辨办 办辨 账帐 帐账 陈阵 阵陈 尝常 常尝 当尝 当常 常当 享用 软耎 赍赉 赉赍 赉赍 齐斋 斋齐 斋赍 严岩 岩严 命令 令命 病疾 疾病 兵军 军兵 而面 面而 知智 智知 舆与 与舆 遗遣 缺阙 阙缺 关阙 阙关 鞴鞲 词辞 辞词 隽俊 俊隽 后俊 俊后 后复 资赀 赀资 衮兖 萧箫 寝浸 迩迹 镟旋 钞抄 抄钞 宴晏 晏宴 毙弊 弊毙 敝弊 弊敝 祀祠 奏奉 奉奏 述迹 边迹 迥回 回迥 尽画 预豫 豫预 奈柰 柰奈 只止 止只 只祗 祗只 花华 华花 垄垅 敦炖 炖敦 杆此 硷碱 碱咸 渖沉 沉渖 盥盐 录箓 箓录 识志 志识 彷徬 仿彷 瞠嗔 切咬 猿猨 腧输 输腧 胜腠 坎陷 玲冷 襄衰 衰襄 防弄 雨两 端专 恩思 数收 炼链 叠迭 厚浓 即实 即既 既即 着著 者着 坠堕 堕坠 患人 人患 上卜 尽进 飨享 享飨 效効 途涂 由繇 繇由 歧岐 岐歧 获护 护获 征微 受爱'.split())|set('划画 画划 箝柑 柑箝 婕倢 倢婕 哷埒 苎纻 纻苎 炁气 气炁 鲫鰿 民人 人民 营荣 荣营 症证 证症 澈彻 彻澈 柏檗 檗柏 亸躲 暗喑 喑暗 意义 义意 义议 议义 谕喻 喻谕 现见 见现 荫阴 阴荫 厌压 压厌 弊币 币弊 仪义 义仪 技枝 枝技 披被 被披 驼陀 绦条 条绦 涧磵 磵涧 堕隳 隳堕 诏召 召诏 邵劭 劭邵 故固 固故 衡冲 冲衡 盅钟 镫灯 灯镫 徭猺 猺徭 饼𫐌 耕𫐌 蜷踡 踡蜷 袱幞 疲罢 罢疲 资赍 屐履 履屐 桨乐 锡赐 赐锡 圜圆 圆圜 励厉 厉励 材才 才材 论议 议论 拥壅 壅拥 矛槊 槊矛 戮弑 弑戮 棡扛 仇雠 雠仇 铺敷 敷铺 骆络 绩积 众从 从众 鸿洪 洪鸿 佣庸 庸佣 趋促 尊樽 樽尊 决诀 诀决 沈沉 沉沈 欤与 磐般 般磐 般班 班般 班斑 斑班 磐盘 婚昏 昏婚 裁才 才裁 殖植 植殖 帛白 尔迩 与予 予与 返反 反返 伍五 五伍 仟千 佰百 疋匹 匹疋 辟僻 僻辟 避僻 殁没 没殁 殒陨 陨殒 辽寮 寮僚 诣指 颁班 班颁 妄亡 亡妄 贾价 价贾 售雠 糜靡 靡糜 摩磨 魔磨 磨魔 沽酤 酤沽 墟虚 虚墟 欲慾 熏薰 薰熏 燻熏 熏燻 纹文 文纹 坟墳 棱稜 廪禀 禀廪 廩禀 导道 道导 智知 振震 震振 惧瞿 廓郭 郭廓 雕彫 弘洪 佛拂 嘿默 默嘿 噉啖 啖噉 婬淫 淫婬 娠身 愿原 原愿 旁傍 傍旁 供共 共供 挂掛 挂卦 尊遵 遵尊 倡唱 唱倡 疆强 强疆 哀衰一'.split())-{'哀衰一','关阙','遗遣','遣遗','齐斋','雨两','端专','者着','面而','而面','恩思','思恩','舆与','数收','即既','既即','征微','获护','护获','受爱','奏奉','奉奏'}
WORD={'例程':'常式','复位':'重定','盒饭':'便当','营运':'运行','锻石':'石灰','批注':'注解','琼森':'强生','词组':'片语','帮助':'助益','协议':'合同','短剧':'小品','模拟':'类比','退出':'结束','鹦呜':'鸡鸣','剌吏':'刺史','桔桎':'桎梏','栓桔':'桎梏'}
COMP=set('亻忄扌讠阝纟衤艹氵刂豸钅饣犭礻疒宀辶攵冫糹釒飠')
ATOM=['人入八','未末木本术朱','日曰白自目且旦百','大太犬天夫夭','土士上工','干千于十','又乂叉文丈父交','王玉主五壬','刀力刃九','心必','水永冰','手毛牛午','田由甲申','古占吉右石','戈弋','几凡儿','今令','及乃','之乏','只六','令合','上止土','下不','正五王','四西','而面','史吏使','亦赤','生主','卜下','比此北','山出','丘兵','己巳','子予','元无','白曰','乎平','氏民','夭天','少小','月日用','其具','者考','书昼画','东束','万方','与兴','会曾','常当','于千']
AT=set(a+b for s in ATOM for a in s for b in s if a!=b)
IDS={};BI=set('⿰⿱⿲⿳⿴⿵⿶⿷⿸⿹⿺⿻')
for l in open(S+'/src/ids/ids.txt',encoding='utf8'):
    if l[0]!='U': continue
    q=l.rstrip('\n').split('\t');IDS[q[1]]=re.sub(r'\[.*?\]','',q[2])
def leaf(c,d=0):
    s=IDS.get(c,c)
    if s==c or d>4: return [c]
    return [z for x in s if x not in BI and not x.isascii() for z in leaf(x,d+1)]
import opencc;T2S=opencc.OpenCC('t2s');S2T=opencc.OpenCC('s2t')
_m={}
def sim(x,y):
    if x+y in AT: return 1
    k=x+y
    if k not in _m:
        b=0
        for a,c in((x,y),(S2T.convert(x),S2T.convert(y))):
            p,q=collections.Counter(leaf(a)),collections.Counter(leaf(c));n=sum((p&q).values());b=max(b,2*n/(sum(p.values())+sum(q.values())))
            ia,ic=IDS.get(a,a),IDS.get(c,c)
            if len(ia)==len(ic)==3 and ia[0]==ic[0] and (ia[1]==ic[1] or ia[2]==ic[2]): b=max(b,.6)
        _m[k]=b
    return _m[k]
def only_rad(x,y):
    '两字只共一个常见义符'
    if x+y in AT: return False
    for a,c in((x,y),(S2T.convert(x),S2T.convert(y))):
        com=collections.Counter(leaf(a))&collections.Counter(leaf(c));ia,ic=IDS.get(a,a),IDS.get(c,c)
        cs=[z for p,q in((1,1),(2,2)) if len(ia)==len(ic)==3 and ia[p]==ic[q] for z in ia[p]]
        if any(z not in RAD for z in list(com)+cs): return False
    return True
LEX=re.compile('考异|考異|校勘|正误|字典|说文|释文|正韵|集韵|玉篇|字汇|类篇|刊误|音义|广韵|韵会|五经文字|干禄|匡谬|隶|札记|四库')
RAD=set('讠言訁亻人忄心扌手氵水艹艸木钅金釒纟糸糹口土女火灬疒犭日月目衤衣礻示竹⺮贝貝辶阝宀王玉石禾米足𧾷虫魚鱼鳥鸟馬马車车广尸刂力彳')
WANT={'仇雠':1}
CIX=collections.defaultdict(set);PN={'訁':'讠','言':'讠','糸':'纟','糹':'纟','釒':'钅','金':'钅','飠':'饣','食':'饣','⺼':'月','𤣩':'王','⺡':'氵','艸':'艹','䒑':'艹'}
for ch,s in IDS.items():
    if len(s)==3 and s[0] in '⿰⿱⿺⿸' and len(ch)==1:
        a,b=PN.get(s[1],s[1]),PN.get(s[2],s[2]);CIX[a,T2S.convert(s[2])].add(ch);CIX[T2S.convert(s[1]),b].add(ch)
SPLIT2=set()   # 罕见字拆字防护: (a,b) 可拼成非 GB2312 单字时, 不按衍重删去其一
for ch,s in IDS.items():
    if len(s)==3 and s[0] in '⿰⿱⿺⿸' and len(ch)==1 and not gb(ch):
        SPLIT2.add((s[1],s[2]));SPLIT2.add((T2S.convert(s[1]),T2S.convert(s[2])))
def compose(part,pre,post):
    'part 与相邻字拼回原字: 返回 (方向, 字)'
    for d,k in ((0,(pre,part)),(1,(part,post))):
        if part=='阝' and d==1 and post in '人子为音邑氏公也有可九而之': continue
        if part=='刂' and d==1: continue
        if d==0 and part not in '刂阝攵': continue
        z=CIX.get(k)
        if z:
            o={T2S.convert(c) for c in z};g=[c for c in o if gb(c)] or [c for c in o if ord(c)<0xa000] or list(o)
            if len(set(g))==1 and (ord(g[0])<0xa000 or g[0] in '𫄸𬩽') and k not in(('夕','阝'),('日','攵')): return d,'劄' if g[0]=='札' else g[0]
    return None
KEEP={'閤','郤','乾'};NOFOLD=set(json.load(open(S+'/work/nofold.json')))
for z_ in '监鉴 捡检 岩崖 从纵 偏遍 论谕 俟候 慈兹 兹滋 呼乎 死薨 杀弑 到至 雇顾 向尚 伎妓 较校 练炼 臻致 仗杖 愈逾 意忆 摇飖 遥飖 鉴览 源原 匪非 怜念 喧暄 消销 响飨 炸煠 鞧秋 釭缸 钟盅 沦瀹 惟维 歌謌 饥饑 遍徧 予与 于於 已已 常恒 忘亡 说悦 说脱 避辟 譬辟 僻辟 弟悌 智知 属嘱 贾价 景影 反返 见现 县悬 责债 取娶 女汝 尔耳 由犹 犹由 繇由 蚤早 归馈 馈饋 飧餐 食餐 唱倡 纷芬 疆强 彊强 刑形 形刑 奉捧 奉俸 内纳 蛮銮 磨摩 摩磨 磨靡 抵抵 底抵 砥底 氐抵 希稀 稀希 采彩 彩采 采採 綵彩 庄莊 决诀 诀决 采寀 梢稍 稍梢 蹋踏 踏蹋 掺搀 捻拈 拈捻 拏拿 只祇 祗祇 祇祗 祗抵 祇只 哀怜 冯凭 凭冯 嗔瞋 谪讁 辟闢 辟僻 皇惶 惶皇 皇遑 遑皇 徨皇 皇黄 熙禧 襁繦 泻写 写泻 尝赏'.split():
    NO|={z_,z_[::-1]}
NO-={'尝赏','赏尝'}
EXC=re.compile('简帛|帛书|竹简|竹书|汉墓|汉简|楚简|楚墓|秦简|秦墓|睡虎地|银雀山|马王堆|郭店|敦煌|变文|吐鲁番|金石|甲骨|殷虚|殷墟|铭文|石刻|碑铭|碑录|墓志')   # 出土、石刻材料的 □ 是原物残缺, 不补
NO|=set(json.load(open(S+'/work/nopairs.json')));OKP=(set(json.load(open(S+'/work/okpairs.json')))|OKE|AT)-NO   # 人工过目的不改字对 / 准许字对
from pypinyin import pinyin as _py,Style as _St
_pc={}
def pys(c):
    if c not in _pc: _pc[c]={z for q in _py(c,style=_St.NORMAL,heteronym=True) for z in q}
    return _pc[c]
def plaus(x,pre,post):
    '原读与邻字在全库自成常用词 -> 可能是两可异文而非讹字'
    from coll import bgf,F
    f=lambda c:int(F[ord(c)]) if c else 0
    return max(bgf(f(pre[-1:]),f(x)),bgf(f(x),f(post[:1])))>=3.4
def outc(raw,tv,ctx,trad):
    if trad: return raw if all(S2T.convert(c)==c for c in raw) else None
    if raw=='徵' and set(ctx)&set('宫商角羽') : return raw
    r=''.join(c if c in KEEP else T2S.convert(c) for c in raw)
    if len(r)!=len(tv): return r
    return ''.join(r_ if q in NOFOLD else t if r_ not in KEEP and not gb(r_) and gb(t) else r_ for q,r_,t in zip(raw,r,tv))   # NOFOLD: 归一表里意义不同的字, 照录证本本字
NOX={('殿','止'),('汉','坠'),('县','土'),('使','请'),('胜','于')}   # 重字可通, 不删
def main():
    import json
    from coll import loadD,D
    TR=set();TN=set();SEEN=set();INV=[]
    A=pickle.load(open(S+'/work/cand.pkl','rb'));T=collections.Counter()
    # 被编码丢掉的字: 补脱次数相对用字频率异常高
    fr=collections.Counter()
    for d in random.Random(1).sample(sorted(glob.glob(S+'/kr/KR[1-4]*')),250):
        for f in glob.glob(d+'/*_*.txt')[:6]: fr.update(open(f,encoding='utf8',errors='replace').read())
    from coll import F
    ff=collections.Counter()
    for ch,n in fr.items():
        z=int(F[ord(ch)]) if ord(ch)<len(F) else 0
        if z: ff[chr(z)]+=n
    ins=collections.Counter();insb=collections.defaultdict(set);tot=sum(ff.values())
    bm=collections.defaultdict(collections.Counter);pb=collections.defaultdict(set)
    for i,p,t,c,cx,cy in A:
        k=cat(c)
        if k=='补脱' and len(c[4])==1 and c[8]>=1 and c[0]!='篇段异': ins[c[4]]+=1;insb[c[4]].add(i)
        if k=='一对一' and not gb(c[3]): bm[i,c[3]][c[4]]+=1
        if k=='一对一': pb[c[3]+c[4]].add(i)
    base=sum(ins[z] for z in '之以而不人为有')/sum(ff[z] for z in '之以而不人为有')
    DROP={z for z,n in ins.items() if len(insb[z])>=2 and z not in NUM and n/(ff[z]+20)>=12*base or not gb(z)}
    print('丢字集',len(DROP),''.join(sorted((z for z in DROP),key=lambda z:-ins[z])[:140]))
    DEL=collections.defaultdict(set)   # 倒文防护: 同一字在邻近一处补、一处删, 是颠倒不是脱衍
    for i,p,t,c,cx,cy in A:
        if c[4]=='∅':
            for ch in c[3]: DEL[i].add((c[10],ch))
    O=collections.defaultdict(list);seen=set()
    for i,p,t,c,cx,cy in A:
        kd,hd,pre,x,y,post,ind,n1,n2,bk,a0,a1,o1,tv,l2,r2,raw=c[:17];n1w=c[17] if len(c)>17 else 0;k=cat(c);kd0,ind0=kd,ind
        if len(c)>18 and c[18] and kd in('同版互证','单证异'): kd='多证异';ind=max(2,ind+1)   # 同源本旁证
        if k=='删衍' and x in COMP and pre and post and pre[-1] not in '□〓' and post[0] not in '□〓' and raw=='':
            z=compose(x,pre[-1],post[0])
            if z:
                f=lambda q:int(F[ord(q)]).to_bytes(4,'little');d,w=z
                if d: O[i].append((a0,a0+2,o1+f(post[0]),f(w),w,'拆字复原',hd,pre,x+post[0],w,post[1:],kd,ind,n2,bk,cy,(pre,x,'∅',post)))
                else: O[i].append((a0-1,a0+1,f(pre[-1])+o1,f(w),w,'拆字复原',hd,pre[:-1],pre[-1]+x,w,post,kd,ind,n2,bk,cy,(pre,x,'∅',post)))
                T[p.split('/')[1],'拆字复原']+=1;continue
        if n1 or cx or not raw and k not in('删衍','注码'): continue
        r=None
        if x and '□' in x and EXC.search(t+p): continue
        if kd=='同源补': r='补□' if y not in '□〓' and '〓' not in y else None
        elif k=='缺字':
            if cy>=1 and (n2>=1 or (ind>=2 and cy>=2)) and y not in '也□': r='补□'
        elif k=='一对一':
            pr=x+y
            if x=='防' or y in '□〓': pass
            elif not gb(x):
                if unicodedata.category(x)!='Lo' or x in ETH: pass
                elif y in E[x] or pr in NO: pass
                else:
                    m=bm[i,x];dom=m[y]>=3 and m[y]>=.9*sum(m.values());s=sim(x,y)
                    tx=T2S.convert(x);norm_bk=(0x4e00<=ord(x)<0xa000) and ((tx!=x and (tx==y or y in E[tx] or tx+y in NO)) or plaus(x,pre,post))
                    if dom and not(s>=.34 and len(pb[pr])>=3) and cy>=1 and (n2>=1 or ind>=2): r='乱码字'
                    elif s<.34 and n2>=2 and cy>=2 and gb(y) and (not norm_bk or (kd=='多证异' and ind>=2 and n2>=5 and cy>=5)): r='乱码字'
            elif LEX.search(t) or pr in NO or {x,y}<=FN or {x,y}&(NUM|ETH) and not({x,y}&{'千','十','百','五','四','八','一','二','三','万'} and pr in AT and pr not in('八六',)) and not(pr in OKP and kd=='多证异' and ind>=2 and n2>=10 and cy>=10): pass
            elif NUM>={x,y}: pass
            elif pr=='郄却' and (raw not in '却卻' or post[:1] in '克縠锜犨至芮缺诜鉴愔超正昙俭氏献家雍谷縠犫称隆虑曼州' or pre[-1:] in '晋胥栾姓刘'): pass
            elif pr in CONV: r='繁简转换' if n2>=2 and cy>=2 else None
            elif y in E[x] and pr not in OKE: pass
            elif gb(y) or len(y)==1:
                s=(sim(x,y)>=.5 and not only_rad(x,y)) or pr in OKE
                if s and kd=='多证异' and n2>=2 and cy>=2: r='形近讹'
                elif s and n2>=3 and cy>=3 and (pr in OKP or not(pys(x)&pys(y)) and (kd!='篇段异' or not plaus(x,pre,post)) or kd!='篇段异' and n2>=5 and cy>=5): r='形近讹'
                elif kd=='多证异' and ind>=2 and n2>=5 and cy>=5 and not {x,y}&FN: r='讹字'
        elif k=='多字':
            if set(x)=={'防'} and len(y)==len(x) and n2>=2 and cy>=2: r='「防」乱码'
            elif WORD.get(x)==y and n2>=1 and cy>=1: r='繁简转换'
            elif len(x)==len(y)>=2 and all(a==b or a+b in CONV for a,b in zip(x,y)) and n2>=2 and cy>=2: r='繁简转换'
        elif k=='补脱':
            if DG.match(y) or LEX.search(t) or '□' in y: pass
            elif any((a0+d_,ch) in DEL[i] for d_ in range(-6,7) for ch in y): INV.append((t,pre+'〔+'+y+'〕'+post))
            elif kd=='篇段异' and any(ch in pre[-4:]+post[:4] and not(pre[-1:]==ch or post[:1]==ch) for ch in y): pass
            elif len(y)==1 and y in DROP and n2>=2 and cy>=2: r='编码丢字'
            elif kd=='多证异' and ind>=2 and n2>=8 and cy>=8 and len(y)<=2 and not set(y)<=FN|NUM|ETH: r='脱字'
        elif k=='删衍':
            if x=='岛' and pre.endswith('州') and n2>=1: r='繁简转换'
            elif x=='交' and pre.endswith('公') and post.startswith('车') and n2>=1: r='繁简转换'
            elif kd=='多证异' and ind>=2 and n2>=3 and cy>=3 and (pre.endswith(x) or post.startswith(x)) and not LEX.search(t) and x not in '一二三' and (pre[-1:],post[:1]) not in NOX and not (len(x)==1 and ((x,post[:1]) in SPLIT2 or (pre[-1:],x) in SPLIT2)): r='衍重'
        if r in('脱字','编码丢字') and len(y)==1 and raw and len(raw)==1:   # 叠字: 与邻字同一字者取邻字字形
            fo=lambda q:int(F[ord(q)]) if q else -1
            for q in(pre[-1:],post[:1]):
                if q and q!=y and fo(q)==fo(raw): y=raw=q
        if r in('形近讹','讹字','衍重') and n1w and n2<4*n1w: r=None   # 维基文库另有书同原读
        if r and y!='∅':
            if i not in SEEN:
                SEEN.add(i);t_=''.join(loadD(D[i])[1])[:200000];n_=lambda s:sum(t_.count(c) for c in s)
                if n_('為國來時會')>n_('为国来时会'): TR.add(i)
            w=outc(raw or y,y,pre[-3:]+post[:3],i in TR)
            if not w or w==x: continue
            y=w
        if r: O[i].append((a0,a1,o1,tv,raw,r,hd,pre,x,y,post,kd0,ind0,n2,bk,cy,(pre,x,c[4],post)));T[p.split('/')[1],r]+=1
    print('倒文不补',len(INV),INV[:12]);print('繁体书',len(TR))
    pickle.dump(dict(O),open(S+'/work/decide.pkl','wb'),4)
    z=collections.defaultdict(dict)
    for (a,b),n in T.items(): z[a][b]=n
    for a,b in z.items(): print(a,sum(b.values()),b)
    return O
if __name__=='__main__':
    main()
