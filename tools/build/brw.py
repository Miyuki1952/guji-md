import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
from brprov import txt
import pickle
from multiprocessing import Pool
ED={'TKD':('高麗藏影印本','麗'),'WYG':('文淵閣四庫全書本','WYG'),'SBCK':('四部叢刊本','SBCK'),'ZTDZ':('正統道藏三家本','正統'),'HFL':('正統道藏涵芬樓本','正統'),'CK-KZ':('重刊道藏輯要','輯要'),'CK-KZ-jye':('重刊道藏輯要(jye)','輯要'),'YP-C':('原版道藏輯要','輯要')}
def one(l):
    _,n,k,sha=l.split();id,b=n.split('@')
    if b not in ED: return 'skip-tls'
    t=txt(f'{S}/src/br2/{n}~{k}');z=cps(t)[1];a=cps(txt(f'{S}/kr/{id}'))[1]
    if len(z)<50: return '空:'+b
    if len(a)==len(z) and (a==z).all(): return '与主本全同:'+b
    f=f'{S}/wit/br/{n}.pkl';pickle.dump(([t],[]),open(f,'wb'),4)
    return dict(kind='br',id=id,title=ED[b][0],ed=ED[b][1],f=f,n=len(z),apps=0,src=f'kanripo/{id} 分支 {b} @ {sha[:7]}')
if __name__=='__main__':
    os.makedirs(S+'/wit/br',exist_ok=True)
    with Pool(4) as p: R=p.map(one,open(S+'/work/getb.log').read().splitlines(),chunksize=16)
    M=[r for r in R if isinstance(r,dict)];json.dump(M,open(S+'/wit/br.json','w'),ensure_ascii=False)
    print(collections.Counter(r if isinstance(r,str) else r['title'] for r in R))
