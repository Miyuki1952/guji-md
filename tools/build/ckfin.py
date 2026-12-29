# 成品抽查: 从推送用的 目录/订正记录/*.csv 抽条目, 到成品 md 里找「前文+订正为+后文」; 再到源文件里找「前文+原作+后文」
import sys;sys.path.insert(0,'.')
from coll import *
import csv,glob,random,html,dzg
csv.field_size_limit(10**9);random.seed(int(sys.argv[1]));N=int(sys.argv[2]);R=[]
for f in glob.glob(OUT+'/目录/订正记录/*.csv'): R+=list(csv.DictReader(open(f,encoding='utf-8-sig',newline='')))
S_=random.sample(R,N);by=collections.defaultdict(list);PI={x['path']:x for x in D}
for r in S_: by[r['路径']].append(r)
han=lambda t:''.join(c for c in t if '\u3400'<=c<='\u9fff' or c>='\U00020000' or c in '□〓')
def ck(p):
    x=PI[p];b=han(''.join(loadD(x)[1]));t=dzg.dec(open(f"{dzg.R}/{x['id']}",'rb').read());a=han(html.unescape(t));o=[0,0,0];bad=[]
    for r in by[p]:
        l,q=han(r['前文'])[-4:],han(r['后文'])[:4];n='' if r['订正为']=='∅' else r['订正为'];y='' if r['原作']=='∅' else r['原作']
        g=l+han(n)+q in b;h=l[-2:]+han(y)+q[:2] in a or '〓' in l+q;o[0]+=g;o[1]+=h;o[2]+=1
        if not g: bad.append((r['书名'],r['前文'],r['原作'],r['订正为'],r['后文']))
    return o,bad
if __name__=='__main__':
    with Pool(4) as p: Z=p.map(ck,list(by),chunksize=4)
    print('抽',len(R),'取',N,'书',len(by),'成品相符',sum(z[0][0] for z in Z),'源文件有原读',sum(z[0][1] for z in Z));B=[y for z in Z for y in z[1]];print(len(B),B[:12])
