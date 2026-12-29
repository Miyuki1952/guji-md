import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
from fp import *
from match import rel,nt
import pickle,collections
def load(m): return pickle.load(open(m['f'],'rb'))
def ww(m): h=hashes(cps('\n'.join(load(m)[0]))[1]); return np.unique(h[h%np.uint64(32)==0])
if __name__=='__main__':
    t=time.time();D=json.load(open('dzg.json'));K=json.load(open('kr.json'));has={r['k'] for r in json.load(open('rel.json')) if r['rel'] in('同书','文同题异')}
    B=[dict(b='D',i=i,title=x['title'],path=x['path'],files=x['files']) for i,x in enumerate(D)]+[dict(b='K',i=x['id'],title=x['title'],path=x['path'],files=x['files']) for x in K if x['chars'] and x['id'] not in has]
    M=[m for k in('cbeta','wiki','tcm','poem','ws','ws2','sbp','pg2') for m in json.load(open(f'{S}/wit/{k}.json')) if m['n']>=250 and not(m['kind']=='pg2' and re.search('新青年|公报|Gazette|判决|Treaty|Verdict',m['title']))]
    import threading
    with Pool(4) as p: rb=p.map_async(w,B,chunksize=16);HM=p.map(ww,M,chunksize=16);HB=rb.get()
    print('hash',round(time.time()-t),len(B),len(M))
    hk=np.concatenate(HM);ik=np.repeat(np.arange(len(M)),[len(h) for h in HM]);o=np.argsort(hk);hk=hk[o];ik=ik[o]
    BT=[nt(b['title']) for b in B];MT=[nt(m['title'].split('(')[0].split('/')[-1]) or 'x' for m in M];res=[];RW=[];c=collections.Counter()
    for bi,(b,h) in enumerate(zip(B,HB)):
        if not len(h): continue
        a=np.searchsorted(hk,h,'left');z=np.searchsorted(hk,h,'right');n=z-a;m=(n>0)&(n<=400);a=a[m];n=n[m]
        if not len(a): continue
        q=np.bincount(ik[np.repeat(a-np.concatenate([[0],np.cumsum(n)[:-1]]),n)+np.arange(n.sum())]);L=collections.defaultdict(list)
        for k in np.nonzero(q)[0]:
            s=int(q[k]);ca=s/len(h);cb=s/len(HM[k]);lo=min(ca,cb)
            if s<2: continue
            if b['b']=='D' and M[k]['kind']=='ws' and (s>=4 and max(ca,cb)>=.3): RW.append((b['i'],M[k]['f']))
            ts=rel(BT[bi],MT[k])
            if (ts>=.5 and lo>=.4) or (ts==1 and max(ca,cb)>=.3 and lo>=.1) or lo>=.7 or (ts>=.6 and ca>=.6): L[M[k]['kind']].append((lo+.3*ts+.1*ca,int(k),round(ca,3),round(cb,3),round(ts,2)))
        if 'ws' in L:
            for z in ('wiki',): L.pop(z,None)
        for kd,v in L.items():
            for x in sorted(v,reverse=True)[:2 if kd in('wiki','poem','ws','pg2') else 1]: res.append((bi,x[1],*x[2:]));c[b['b'],kd]+=1
    json.dump(RW,open('relw.json','w'))
    BR=collections.defaultdict(list);KC={q['i']:q['k'] for q in json.load(open('coll.json'))}
    for m in json.load(open(S+'/wit/br.json')): BR[m['id']].append(len(M));M.append(m)
    LS=collections.defaultdict(list)
    for m in json.load(open(S+'/wit/ls.json')): LS[m['bi']].append(len(M));M.append(m)
    for bi,b in enumerate(B):
        for k in BR[KC.get(b['i']) if b['b']=='D' else b['i']]+(LS[b['i']] if b['b']=='D' else []): res.append((bi,k,0,0,1));c[b['b'],M[k]['kind']]+=1
    json.dump(dict(B=B,M=M,R=res),open('wit.json','w'),ensure_ascii=False)
    print(c,round(time.time()-t)); C={q['i'] for q in json.load(open('coll.json'))}
    n0={r[0] for r in res if B[r[0]]['b']=='D'}; print('殆知阁有第三方证本',len(n0),'其中原无京大对应',len([i for i in n0 if i not in C]))
    import random;random.seed(3)
    for kd in('ws',):
        v=[r for r in res if M[r[1]]['kind']==kd];print(kd,[(B[r[0]]['title'],M[r[1]]['title'],r[2:]) for r in random.sample(v,min(25,len(v)))])
