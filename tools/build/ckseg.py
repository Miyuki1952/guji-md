# 独立核查: 从成品校勘 md 抽条目, 回被引原书全文里找 前文+异文+后文; 并核对底本读法确在正文(订正前)
import sys;sys.argv=['x','x'];sys.path.insert(0,'.')
import random,glob,time,seg;from seg import *
t0=time.time();random.seed(int(os.environ.get('SEED','11')));RF=refs();BT=collections.defaultdict(list)
for r in RF: BT[r[2]].append(r)
W1={}
M=[m for m in json.load(open('multi.json')) if m.get('seg') and m['path']];random.shuffle(M);ok=no=near=tie=0;tl=[];miss=[];fd=lambda s:cps(s)[1].tobytes()
n=0;ce={}
def ft(r):
    if r[3] not in ce: ce[r[3]]=[x[2].tobytes() for x in rtext(r)]
    return ce[r[3]]
def has(b,texts): return any(b in x for x in texts)
for m in M[:160]:
    if n>=int(os.environ.get('N','400')) or time.time()-t0>80: break
    p=OUT+'/'+m['path'];fs=[p] if not p.endswith('README.md') else glob.glob(os.path.dirname(p)+'/[0-9]*.md')
    L=[l for l in open(random.choice(fs),encoding='utf8') if l.startswith('- 篇段')]
    for l in random.sample(L,min(4,len(L))):
        z=re.match(r'- (篇段..) (.*?)〔(.*?)〕(.*?) ｜(.*)',l)
        if not z: continue
        pre,x,post,rs=z[2],z[3],z[4],z[5].split('｜')[0]
        for cl in rs.split('；'):
            q=re.match(r'((?:《.*?》(?:（库内）)?、?)+)(?:等\d+种)?＝(.*)$',cl)
            if not q or '〓' in pre+q[2]+post or '……' in q[2]+x: continue
            y=x if q[2]=='同本' else q[2];y='' if y=='∅' else y
            for ti,ku in re.findall(r'《(.*?)》(（库内）)?',q[1])[:1]:
                c=[r for r in BT.get(ti,[]) if (r[0]=='dz')==bool(ku) and r[0]!='sx' ]
                if not c: continue
                b=fd(pre[-3:]+y+post[:3]);n+=1
                if any(has(b,ft(r)) for r in c[:4]): ok+=1
                else:
                    from rapidfuzz import fuzz
                    d=lambda b_:b_.decode('utf-32-le');alt=[x]+[v for v in re.findall(r'＝([^；｜]*)',rs) if v not in(q[2],'同本')]
                    if q[2]!='同本': alt=[x]
                    sc=lambda y_:max(fuzz.partial_ratio(d(fd(pre+('' if y_=='∅' else y_)+post)),d(t_)) for r in c[:4] for t_ in ft(r))
                    s0=sc(y or '∅');s1=max([sc(v) for v in alt if v!=(y or '∅')] or [0])
                    if s0>s1 and s0>=60: near+=1
                    elif s0==s1: tie+=1;tl.append((m['title'],ti,ku,s0,s1,l[:150]))
                    else: no+=1;miss.append((m['title'],ti,ku,round(s0),round(s1),l[:170]))
print('核查引据',n,'原书中查到',ok,'邻处另有异文但读法吻合',near,'分不出高下',tie,'不符',no,round(time.time()-t0),'秒')
for x in miss[:12]: print(x)
print('--tie');[print(x) for x in tl[:8]]
