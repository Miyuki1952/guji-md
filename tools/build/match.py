import json,re,collections,numpy as np,sys
S='/tmp/claude-0/s/904275036739/scratchpad/work/'
F=np.load(S+'fold.npy')
D=json.load(open(S+'dzg.json'));K={x['id']:x for x in json.load(open(S+'kr.json'))}
J=json.load(open(S+'pairs.json'));KI=J['K'];n=J['n']
def nt(t):
    t=re.sub(r'[（(〔\[【].*?[)）〕\]】]','',t); t=''.join(chr(F[ord(c)]) for c in t if F[ord(c)])
    t=re.sub(r'^(钦定四库全书|钦定|御定|御纂|御制|御选|御批|佛说|新刊|新编|重刊|重修)','',t)
    return re.sub(r'(卷[一二三四五六七八九十百上中下]+|[一二三四五六七八九十]+卷|并序)$','',t) or t
nd=len(D);DT=[nt(x['title']) for x in D];KT={k:nt(K[k]['title']) for k in KI}
def rel(a,b):
    if a==b: return 1.
    s,l=sorted((a,b),key=len)
    if s and s in l and len(s)>=2: return .5+.4*len(s)/len(l)
    A,B=set(a),set(b); return .5*len(A&B)/max(1,len(A|B))
def cls(i,k,s,ca,cb):
    ts=rel(DT[i],KT[KI[k]]); lo,hi=min(ca,cb),max(ca,cb)
    if (ts>=.5 and lo>=.45) or (ts==1 and hi>=.3 and lo>=.1) or (ts>=.6 and lo>=.25): return ts,'同书'
    if lo>=.7: return ts,'文同题异'
    if hi>=.5 and s>=4 and lo<.45: return ts,'殆知阁本为部分' if ca>cb else 'Kanripo本为部分'
    if ts>=.6 and hi>=.15: return ts,'同题异本'
    if lo>=.45: return ts,'大段互见'
    return ts,None
if __name__=='__main__':
    c=collections.Counter();ex=collections.defaultdict(list);R=[]
    for i,k,s,ca,cb in J['pairs']:
        ts,r=cls(i,k,s,ca,cb)
        if r:
            R.append(dict(i=i,k=KI[k],s=s,ca=ca,cb=cb,ts=round(ts,2),rel=r)); c[r]+=1; ex[r].append((D[i]['title'],K[KI[k]]['title'],s,ca,cb,round(ts,2)))
    json.dump(R,open(S+'rel.json','w'),ensure_ascii=False)
    same={r['i'] for r in R if r['rel']=='同书'};ks={r['k'] for r in R if r['rel']=='同书'}
    best={}
    for r in R:
        if r['rel'] in('同书','文同题异'):
            q=(r['rel']=='同书',min(r['ca'],r['cb'])+.3*r['ts'])
            if r['i'] not in best or q>best[r['i']][0]: best[r['i']]=(q,r)
    json.dump([v[1] for v in best.values()],open(S+'best.json','w'),ensure_ascii=False); print('对勘对数',len(best),collections.Counter(v[1]['rel'] for v in best.values()))
    print(c,'dzg同书',len(same),'/',nd,'kr同书',len(ks),'/',len(KI))
    import random;random.seed(5)
    for r in ex:
        print('--',r); [print('  ',e) for e in random.sample(ex[r],12)]
    print('-- 同书但题名异'); [print('  ',e) for e in random.sample([e for e in ex['同书'] if e[5]<.6],15)]
    inv=collections.defaultdict(list); [inv[KT[k]].append(k) for k in KI]
    anyr={r['i'] for r in R}
    q=[(D[i]['title'],D[i]['cat'],D[i]['chars'],inv[DT[i]][:3],n[i]) for i in range(nd) if i not in anyr and DT[i] in inv]
    print('题同而正文未匹配',len(q)); [print('  ',e) for e in random.sample(q,min(25,len(q)))]
