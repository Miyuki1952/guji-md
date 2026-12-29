import pickle,sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
import dzg,html,os
UN=pickle.load(open(S+'/work/undo.pkl','rb')) if os.path.exists(S+'/work/undo.pkl') else {}
IX={id_:i for i,id_ in enumerate(x['id'] for x in D)}
class Bad(Exception): pass
def undo(i,b):
    '按记录把订正逐处还原; 任何一处对不上即报错'
    o=[];q=0
    for p,new,old in UN.get(i,[]):
        if b[p:p+len(new)]!=new or p<q: raise Bad(i)
        o.append(b[q:p]);o.append(old);q=p+len(new)
    o.append(b[q:]);return ''.join(o)
ZH=pickle.load(open(S+'/work/zh.pkl','rb')) if os.path.exists(S+'/work/zh.pkl') else {}
def cut(i,a):
    '去掉已改为 [n] 的注号数字; 位置上须确是中文数字'
    o=[];q=0
    for p,z in ZH.get(i,[]):
        if a[p:p+len(z)]!=z or p<q or z.strip('零一二三四五六七八九十百'): raise Bad(i,p,z,a[p:p+4])
        o.append(a[q:p]);q=p+len(z)
    o.append(a[q:]);return ''.join(o)
def v(x):
    cj=lambda t:''.join(c for c in t if '\u3400'<=c<='\u9fff' or c>='\U00020000' or '\ue000'<=c<'\uf900')
    t=dzg.dec(open(f"{dzg.R}/{x['id']}",'rb').read()); t=html.unescape(t) if '&' in t else t
    a=cut(IX[x['id']],cj(t));b=cj(undo(IX[x['id']],''.join(loadD(x)[1])));use=x['id'] in dzg.PB
    # 独立校验: 成品须能由原文按序得到, 只许 防->X / 私用区->X / 补字; 主表代码须恰为表中字
    i=f=n=d=u=0
    for j,ch in enumerate(b):
        z=a[i] if i<len(a) else ''
        if z and ch==z: i+=1
        elif use and z and dzg.PM.get(ord(z))==ch: d+=1;i+=1
        elif z and 0xe000<=ord(z)<0xf900 and not(use and ord(z) in dzg.PM): u+=1;i+=1
        elif z=='防' and not (b[j+1:j+2]=='防' and a[i+1:i+2]!='防'): f+=1;i+=1
        else: n+=1
    u=len(PU.findall(a))-d-len(PU.findall(b))   # 逐处解码 = 原有代码 - 表解 - 剩余(补字落在未解代码前时逐字比会多计)
    return f,n,d,u,len(PU.findall(b)),(x['id'] if i!=len(a) else None)
if __name__=='__main__':
    with Pool(4) as p: r=p.map(v,D,chunksize=16)
    A=json.load(open(S+'/work/coll.json'));M=json.load(open(S+'/work/multi.json')) if len(sys.argv)<2 else []
    WL=json.load(open(S+'/work/wild.json')).values() if len(sys.argv)<2 else []
    g=lambda k:sum(q['c'].get(k,0) for q in M);z=[sum(y[k] for y in r) for k in range(5)]
    print('实测 防',z[0],'补',z[1],'表解码',z[2],'逐处解码',z[3],'仍剩代码',z[4]);print('记录 防',sum(q['fang'] for q in A)+g('乱码')+sum(w[0] for w in WL),'补',sum(q['ins'] for q in A)+g('已补'),'表解码',sum(x['dec'] for x in D),'逐处解码',sum(q['pua'] for q in A)+g('代码字')+sum(w[1] for w in WL))
    print('原文字序被破坏的书',[y[5] for y in r if y[5]][:8]);print('订正处(原子操作)已全部按记录还原后再核对:',sum(map(len,UN.values())));json.dump(z,open(S+'/work/vf.json','w'))
    nz=0
    for i in ZH:
        n=sum(len(re.findall(r'\[\d{1,3}\]|（\d{1,3}）',b)) for b in loadD(D[i])[1]);src=html.unescape(dzg.dec(open(f"{dzg.R}/{D[i]['id']}",'rb').read()));n0=len(re.findall(r'\[\d{1,3}\]|（\d{1,3}）',src));nz+=n-n0
    print('注号: 成品新增 [n]',nz,'记录',sum(map(len,ZH.values())),'去掉的数字',sum(len(z) for v_ in ZH.values() for _,z in v_))
