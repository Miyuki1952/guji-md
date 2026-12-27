# 四部叢刊占位码; 圖書集成/永樂大典按册配对殆知阁
import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
import pickle
from multiprocessing import Pool
def hh(t): h=hashes(cps(t)[1]);return np.unique(h[h%np.uint64(16)==0])
def hb(i): return hh(body(D[i]))
if __name__=='__main__':
    M=json.load(open(S+'/wit/sbp.json'))
    for m in M:
        c,a=pickle.load(open(m['f'],'rb'));pickle.dump(([re.sub(r'\d{3,}','〓',x) for x in c],a),open(m['f'],'wb'),4)
    os.makedirs(S+'/wit/ls',exist_ok=True);O=[]
    for k,nm,sel in(('gj','古今圖書集成(雍正銅活字本)',lambda x:'图书集成' in x['cat'] or '图书集成' in x['title']),('yl','永樂大典殘卷(影印本)',lambda x:x['title'].startswith('永乐大典残'))):
        V=collections.OrderedDict()
        for a,n,t,dt in sorted(pickle.load(open(f'{S}/wit/{k}.pkl','rb'))): V.setdefault(a,[]).append((t,dt))
        T=['\n'.join(re.sub(r'\d{3,}','〓',t) for t,_ in v) for v in V.values()];dts=[max(d for _,d in v) for v in V.values()];ids=list(V)
        I=[i for i,x in enumerate(D) if sel(x)]
        with Pool(4) as p: HV=p.map(hh,T);HB=p.map(hb,I,chunksize=4)
        miss=[]
        for i,h in zip(I,HB):
            s=[(len(np.intersect1d(h,v,assume_unique=True)),j) for j,v in enumerate(HV)]
            g=[j for c,j in s if c>=3 and (c>=.3*len(HV[j]) or c>=.25*max(1,len(h)))]
            if not g: miss.append(D[i]['title']);continue
            f=f'{S}/wit/ls/{k}{i}.pkl';ch=[T[j] for j in g];pickle.dump((ch,[]),open(f,'wb'),4)
            O.append(dict(kind='ls',bi=i,id=f'{k}{i}',title=nm,ed=k,f=f,n=sum(map(len,ch)),apps=0,src='維基文庫 Page 頁 册 '+','.join(str(ids[j]) for j in g[:12])+('…' if len(g)>12 else ''),date=max(dts[j] for j in g)))
        print(k,'册',len(T),'殆知阁',len(I),'配上',len(I)-len(miss),'未配',miss[:15])
    json.dump(O,open(S+'/wit/ls.json','w'),ensure_ascii=False)
