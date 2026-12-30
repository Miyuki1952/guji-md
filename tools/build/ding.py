# 把审定结果(decide.pkl)订正进正文, 逐处留记录; 记下终稿位置供 verify_fix 回退核对
from coll import *
import csv,pickle,glob
O=pickle.load(open(S+'/work/decide.pkl','rb'))
INA={}
for f in glob.glob(S+'/work/cand/*.pkl'):
    z=pickle.load(open(f,'rb'))
    if z[0] in O: INA[z[0]]=sorted(z[4])
def one(i):
    x=D[i];hs,bs=loadD(x);t=''.join(bs);a=np.frombuffer(t.encode('utf-32-le'),np.uint32);f=F[a];pos=np.nonzero(f)[0];fa=f[pos]
    na=INA[i];L=list(t);used=set();rows=[];bad=0;sub={};ins={};cnt=collections.Counter();ends=np.cumsum([len(b) for b in bs])
    for z in sorted(O[i],key=lambda z:(z[0],z[1])):
        k=bisect.bisect_right(na,z[0]);p0=z[0]+k;n=z[1]-z[0]
        o=np.frombuffer(z[2],np.uint32);w='' if z[9]=='∅' else z[9]
        if not (fa[p0:p0+n]==o).all() or len(fa[p0:p0+n])!=n: bad+=1;continue
        if z[5]=='衍重' and n>=1:
            # 句界/换行防护: 仅当相邻同文紧邻且中间不含标点、换行或标题符时才删衍重(防「主明目，目中寒风」类误删)
            _sep=re.compile(r'[，。；：？！、,.!?;:\n\r#「」『』（）()【】《》—…]')
            _adjL=(p0>=n and (fa[p0-n:p0]==o).all() and not _sep.search(t[int(pos[p0-1])+1:int(pos[p0])]))
            _adjR=(p0+2*n<=len(fa) and (fa[p0+n:p0+2*n]==o).all() and not _sep.search(t[int(pos[p0+n-1])+1:int(pos[p0+n])]))
            if not (_adjL or _adjR): bad+=1;continue
        rg=set(range(p0,p0+n)) if n else {p0-.5}
        if rg&used or (n and any(p0+j-.5 in used for j in range(1,n))) or (not n and p0-1 in used and p0 in used): bad+=1;continue
        if n and any(ispu(a[pos[q]]) for q in range(p0,p0+n)): bad+=1;continue
        used|=rg
        if n:
            for j in range(n): sub[int(pos[p0+j])]=w[j:j+1]
            if len(w)>n: ins[int(pos[p0+n-1])+1]=w[n:]
            q=int(pos[p0])
        else:
            q=ipos(pos,fa,p0,int(F[ord(w[0])]) or ord(w[0]));ins[q]=ins.get(q,'')+w
        cnt[min(int(np.searchsorted(ends,q,'right')),len(bs)-1)]+=1
        orig=''.join(t[pos[p0+j]] for j in range(n)) or '∅'
        rows.append([x['path'],x['title'],z[6],z[7],orig,w or '∅',z[10],z[5],z[11],z[12],z[13],z[14],i,(z[6],*z[16])])
    # 终稿位置
    un=[];d=0
    for p in sorted(set(sub)|set(ins)):
        if p in ins: un.append((p+d,ins[p],''));d+=len(ins[p])
        if p in sub: un.append((p+d,sub[p],t[p]));d+=len(sub[p])-1
    for p,c in sub.items(): L[p]=c
    for p,c in ins.items():
        if p<len(L): L[p]=c+L[p]
        else: L[-1]+=c
    s=0
    for j,(fn,h,b) in enumerate(zip(filesof(x),hs,bs)):
        e=s+len(b);open(fn,'w',encoding='utf8',newline='').write(addm(h,'corrected',cnt[j])+''.join(L[s:e]));s=e
    return i,un,rows,bad
if __name__=='__main__':
    t=time.time()
    with Pool(4) as p: Z=p.map(one,sorted(O),chunksize=4)
    pickle.dump({i:u for i,u,_,_ in Z},open(S+'/work/undo.pkl','wb'),4)
    R=[r for z in Z for r in z[2]];pickle.dump(R,open(S+'/work/ding.pkl','wb'),4)
    print('订正',len(R),'书',sum(1 for z in Z if z[2]),'位置冲突未用',sum(z[3] for z in Z),collections.Counter(r[7] for r in R),collections.Counter(r[0].split('/')[1] for r in R),round(time.time()-t),'秒')
