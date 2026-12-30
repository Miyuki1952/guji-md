import os,re,json
S=os.environ.get('GUJI_SCRATCH','/tmp/claude-0/s/904275036739/scratchpad')
OUT=os.environ.get('GUJI_OUT','/home/user/guji-md')
MAXB=380_000      # 超过则拆分
def yq(s): return '"'+str(s).replace('\\','\\\\').replace('"','\\"')+'"'
def front(d):
    return '---\n'+''.join(f'{k}: {yq(v) if isinstance(v,str) else v}\n' for k,v in d.items() if v not in('',None))+'---\n\n'
_ls=re.compile(r'^([#>+\-=~|]|\d+[.)] )')
def esc(s):
    s=s.replace('\\','\\\\').replace('*','\\*').replace('_','\\_').replace('`','\\`').replace('<','\\<')
    return '\\'+s if _ls.match(s) and not s[0].isdigit() else s
def safe(n): return re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',n).strip().rstrip('.')
def nb(s): return len(s.encode('utf8'))
def pack(blocks,limit=MAXB):
    """blocks: list of (is_heading_level or 0, text). 按标题边界打包成若干份, 单份不超过 limit(无标题处才在段落处断)."""
    segs=[];cur=[];
    for lv,t in blocks:
        if lv and cur: segs.append(cur);cur=[]
        cur.append(t)
    if cur: segs.append(cur)
    parts=[];p=[];n=0
    for s in segs:
        b=sum(nb(x)+2 for x in s)
        if p and n+b>limit: parts.append(p);p=[];n=0
        if b>limit:
            for x in s:
                bx=nb(x)+2
                if p and n+bx>limit: parts.append(p);p=[];n=0
                p.append(x);n+=bx
        else: p+=s;n+=b
    if p: parts.append(p)
    return parts
def write(base,title,meta,blocks):
    """返回相对路径列表"""
    parts=pack(blocks); out=[]
    if len(parts)<=1:
        fp=base+'.md'; os.makedirs(os.path.dirname(OUT+'/'+fp),exist_ok=True)
        with open(OUT+'/'+fp,'w',encoding='utf8') as f: f.write(front(meta)+f'# {title}\n\n'+'\n\n'.join(parts[0] if parts else [])+'\n')
        return [fp]
    os.makedirs(OUT+'/'+base,exist_ok=True); w=max(3,len(str(len(parts)))); toc=[]
    for i,p in enumerate(parts,1):
        fp=f'{base}/{i:0{w}d}.md'
        with open(OUT+'/'+fp,'w',encoding='utf8') as f: f.write(front({**meta,'part':i,'parts':len(parts)})+f'# {title}（{i}/{len(parts)}）\n\n'+'\n\n'.join(p)+'\n')
        out.append(fp)
        hs=[x.lstrip('# ').strip() for x in p if x.startswith('#')]
        lab=(hs[0] if len(hs)==1 else f'{hs[0]} … {hs[-1]}') if hs else p[0][:24].split('\n')[0]
        toc.append(f'- [{i:0{w}d}]({i:0{w}d}.md) {lab}')
    with open(f'{OUT}/{base}/README.md','w',encoding='utf8') as f: f.write(front({**meta,'parts':len(parts)})+f'# {title}\n\n'+'\n'.join(toc)+'\n')
    return out
