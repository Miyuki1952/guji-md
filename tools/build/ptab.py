# 由对勘所见证本原字重定私用区字表: 归一表里意义不同的字不再并写
import sys;sys.path.insert(0,'/tmp/claude-0/s/904275036739/scratchpad/work')
import json,pickle,collections
from fp import F,S
from wrt import wr
N,L=pickle.load(open(S+'/work/pua.pkl','rb'));use,TB,A=pickle.load(open(S+'/work/pua_tab.pkl','rb'));P=json.load(open(S+'/work/old/pua_tab_old.json'))
G=collections.defaultdict(collections.Counter)
for i,C,_ in L:
    if i in A:
        for (x,z),n in C.items():
            if z not in '∅〓□丨': G[x][z]+=min(n,50)
ch=[];none=[]
for k,v in P['map'].items():
    f=F[ord(v[0])];c=collections.Counter({z:n for z,n in G[k].items() if F[ord(z)]==f})
    if not c: none.append((k,v[0]));continue
    z,n=c.most_common(1)[0];w=wr(z)
    if w!=v[0]: ch.append((k,v[0],w,dict(c.most_common(4)),v[1]));P['map'][k]=[w,*v[1:]]
if __name__=='__main__':
    print('改',len(ch),'处数',sum(x[4] for x in ch),'查不到原字',len(none),none[:20])
    for x in sorted(ch,key=lambda x:-x[4]): print(f'{x[1]}→{x[2]}{x[4]}',''.join(f'{a}{b}' for a,b in x[3].items()),end=' ; ')
    if 'w' in sys.argv: json.dump(P,open(S+'/work/pua_tab.json','w'),ensure_ascii=False);print('\n已写')
