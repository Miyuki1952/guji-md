# 把 wit/wsr 的页面并成书(kind=ws) 与单篇(ws1)
import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import pickle,glob,os,json,collections,re
S='/tmp/claude-0/s/904275036739/scratchpad';O=S+'/wit/ws1/';os.makedirs(O,exist_ok=True);os.makedirs(S+'/wit/ws2',exist_ok=True)
from match import nt
TWO={'清實錄','明實錄','朝鮮王朝實錄','大南寔錄','廿二史考異'}
JX=re.compile('报告|讲话|社论|通告|公告|党|革命|主义|斗争|人民|白话|小说')
def cn(s):
    '卷次自然序'
    d={c:i for i,c in enumerate('零一二三四五六七八九')};d['〇']=0;o=[]
    for z in re.split(r'(\d+|[〇零一二三四五六七八九十百]+)',s):
        if z.isdigit(): o.append((1,int(z),''))
        elif z and all(c in d or c in '十百' for c in z):
            n=t=0
            if not set(z)&set('十百'): n=int(''.join(str(d[c]) for c in z))
            else:
                for c in z:
                    if c in d: t=d[c]
                    else: n+=(t or 1)*(10 if c=='十' else 100);t=0
                n+=t
            o.append((1,n,''))
        elif z: o.append((0,0,z))
    return o
if __name__=='__main__':
    H=collections.defaultdict(list);np_=0
    for f in sorted(glob.glob(S+'/wit/wsr/*.pkl')):
        for n,t,q,d in pickle.load(open(f,'rb')):
            p=n.split('/');r='/'.join(p[:2]) if p[0] in TWO and len(p)>2 else p[0];H[r].append((n,t,q,d));np_+=1
    for f in os.listdir(O): os.remove(O+f)
    M=[];one=[];z1=0
    for r,v in sorted(H.items()):
        n=sum(len(x[1]) for x in v)
        if len(v)>=3 and n>=1500 or n>=4000:
            v.sort(key=lambda x:cn(x[0]));al=''.join(x[1] for x in v)[:200000];sc=sum(map(al.count,'国说为这时来对学书会'));tc=sum(map(al.count,'國說説為爲這時來對學書會'))
            q=sorted(x[2] for x in v if x[2] is not None);f=f'{S}/wit/ws2/{len(M):05d}.pkl';pickle.dump(([x[1] for x in v],[]),open(f,'wb'),4)
            M.append(dict(kind='ws',simp=bool(sc>tc),id=r,title=r,f=f,n=n,apps=0,src=r,date=max(x[3] for x in v),q=q[len(q)//2] if q else None))
        else:
            for x in v:
                sc=sum(map(x[1].count,'国说为这时来对学书会'));tc=sum(map(x[1].count,'國說説為爲這時來對學書會'))
                if sc>tc or len(x[1])<40: continue
                one.append((x[0],x[1]));z1+=len(x[1])
    for i in range(0,len(one),1500): pickle.dump(one[i:i+1500],open(f'{O}{i//1500:03d}.pkl','wb'),4)
    json.dump(M,open(S+'/wit/ws2.json','w'),ensure_ascii=False)
    print('页',np_,'书',len(M),'字',sum(m['n'] for m in M)/1e6,'简体',sum(m['simp'] for m in M),'单篇',len(one),z1/1e6);print([(m['title'],m['n']) for m in sorted(M,key=lambda m:-m['n'])[:60]])
