import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
import dzg,html
def v(x):
    cj=lambda t:''.join(c for c in t if '\u3400'<=c<='\u9fff' or c>='\U00020000')
    t=dzg.dec(open(f"{dzg.R}/{x['id']}",'rb').read()); t=html.unescape(t) if '&' in t else t
    a=cj(t);b=cj(''.join(loadD(x)[1]))
    if a==b: return 0,0,None
    # 独立校验: 成品去掉所补字后必须等于原文(仅允许 防->X)
    i=f=n=0
    for j,ch in enumerate(b):
        if i<len(a) and ch==a[i]: i+=1
        elif i<len(a) and a[i]=='防' and not (b[j+1:j+2]=='防' and a[i+1:i+2]!='防'): 
            # 原文此处为防: 可能是替换, 也可能是防前补字
            f+=1;i+=1
        else: n+=1
    return f,n,(x['id'] if i!=len(a) else None)
if __name__=='__main__':
    with Pool(4) as p: r=p.map(v,D,chunksize=16)
    A=json.load(open(S+'/work/coll.json'));M=json.load(open(S+'/work/multi.json')) if len(sys.argv)<2 else []
    print('替换防+补字 实测',sum(z[0]+z[1] for z in r),'(',sum(z[0] for z in r),sum(z[1] for z in r),') 记录',sum(q['fang']+q['ins'] for q in A)+sum(q['c'].get('乱码',0)+q['c'].get('已补',0) for q in M),'(',sum(q['fang'] for q in A)+sum(q['c'].get('乱码',0) for q in M),sum(q['ins'] for q in A)+sum(q['c'].get('已补',0) for q in M),') 原文字序被破坏的书',[z[2] for z in r if z[2]][:5])
