#!/usr/bin/env python3
"""古籍库检索（仅标准库）。
  guji.py find 论语            按书名/作者/编号查书（简繁均可尝试），列出路径与对应本
  guji.py grep 学而时习之 [-p 殆知阁/儒藏] [-n 20]   全文检索
  guji.py show <路径>          打印一部书全文（自动拼接分卷）
"""
import argparse,csv,pathlib,subprocess,sys
R=pathlib.Path(__file__).resolve().parent.parent
def rows(n): return csv.DictReader(open(R/'目录'/n,encoding='utf-8-sig',newline=''))
def find(a):
    fold={r['字']:r['归一为'] for r in rows('异体归一表.csv')}
    z=lambda s:''.join(fold.get(c,c) for c in s)
    q=z(a.q);ids=set()
    for r in rows('殆知阁.csv'):
        if q in z(r['书名']): ids.add(r['Kanripo主对应']);print('殆知阁',r['书名'],r['字数']+'字',r['对照状态'],r['Kanripo主对应'],r['路径'],sep='\t')
    for r in rows('Kanripo.csv'):
        if r['编号'] in ids or any(q in z(r[k]) for k in('书名','作者','编号')): print('Kanripo',r['编号'],r['书名'],r['朝代'],r['作者'],r['底本'],r['字数']+'字',r['路径'],sep='\t')
def grep(a):
    # 字间可夹注号 [n]; 先由 grep 定位整行, 再截取前后文
    import re
    c=r'(?:\[\d{1,3}\]|（\d{1,3}）)?'.join(map(re.escape,a.q));rx=re.compile('.{0,30}'+c+'.{0,40}');k=0
    p=subprocess.Popen(['grep','-rnP','--include=*.md',c,a.p],cwd=R,stdout=subprocess.PIPE,text=True,encoding='utf8')
    for l in p.stdout:
        f,n,t=l.rstrip('\n').split(':',2)
        for m in rx.finditer(t):
            if k>=a.n: p.kill();print(f'…只显示前 {a.n} 条（-n 调整）');return
            k+=1;print(f'{f}:{n}:{m[0]}')
def show(a):
    p=R/a.path
    for f in (sorted(x for x in p.parent.iterdir() if x.name!='README.md') if p.name=='README.md' else [p]): print(f.read_text(encoding='utf8').split('\n---\n',1)[-1])
P=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);s=P.add_subparsers(required=True)
x=s.add_parser('find');x.add_argument('q');x.set_defaults(f=find)
x=s.add_parser('grep');x.add_argument('q');x.add_argument('-p',default='殆知阁');x.add_argument('-n',type=int,default=30);x.set_defaults(f=grep)
x=s.add_parser('show');x.add_argument('path');x.set_defaults(f=show)
a=P.parse_args()
try: a.f(a)
except BrokenPipeError: sys.stderr.close()
