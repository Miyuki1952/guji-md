import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import pickle,collections,random,json,glob,re
S='/tmp/claude-0/s/904275036739/scratchpad'
A=pickle.load(open(S+'/work/cand.pkl','rb'))
gb=lambda ch:len(ch)==1 and 0x4e00<=ord(ch)<0xa000 and ch.encode('gb2312','ignore')!=b''
E=collections.defaultdict(set)
for f in glob.glob(S+'/cjkvi/r/*.txt'):
    for l in open(f,encoding='utf8'):
        p=l.split('#')[0].strip().split(',') if ',' in l else l.split('\t')
        if len(p)>=3 and len(p[0])==1 and len(p[2].strip()[:1])==1: E[p[0]].add(p[2].strip()[0]);E[p[2].strip()[0]].add(p[0])
DG=re.compile('^[〇○零一二三四五六七八九十百]+$')
def cat(c):
    x,y=c[3],c[4];lx=0 if x=='∅' else len(x);ly=0 if y=='∅' else len(y)
    if x=='□' and ly==1: return '缺字'
    if '□' in x: return '缺字多'
    if lx==ly==1: return '一对一'
    if lx==0: return '补脱'
    if ly==0: return '注码' if DG.match(x) else '删衍'
    return '多字'
if __name__=='__main__':
    B=[z for z in A if z[1].split('/')[1] in('儒藏','史藏')];print(len(B),collections.Counter((cat(z[3]),z[3][0]) for z in B).most_common(30))
    g=collections.defaultdict(list)
    for i,p,t,c,cx,cy in B:
        k=cat(c);k0,ind,n1,n2=c[0],c[6],c[7],c[8];x,y=c[3],c[4]
        if k=='缺字': g['缺字·'+('强' if n2>=2 or ind>=2 else '弱')].append((t,c,cx,cy))
        elif k=='一对一':
            if y in E[x]: g['异体表'].append((t,c,cx,cy))
            elif not gb(x): g['怪字·多证' if k0=='多证异' else '怪字·单'].append((t,c,cx,cy))
            elif cx==0 and cy>=3 and n1==0 and n2>=2: g['一对一·'+k0].append((t,c,cx,cy))
            else: g['一对一·余'].append((t,c,cx,cy))
        elif k in('补脱','删衍','多字') and cx==0 and cy>=3 and n1==0 and n2>=2: g[k+'·'+k0].append((t,c,cx,cy))
        else: g[k+'·余'].append((t,c,cx,cy))
    random.seed(5)
    for k,v in g.items():
        print('\n##',k,len(v))
        if '余' in k or k in('异体表',): 
            if k!='异体表': continue
        for t,c,cx,cy in random.sample(v,min(30,len(v))): print(t[:9],c[2]+'〔'+c[3]+'→'+c[4]+'〕'+c[5],c[6],c[7],c[8],cx,cy,end=' ; ')
