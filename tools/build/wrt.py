# 证本原字 -> 写入正文的字: 繁转简; 生僻异体换通行字; 但归一表里意义不同的字(nofold.json)照录
import os,json,opencc,numpy as np
_S=os.environ.get('GUJI_SCRATCH','/tmp/claude-0/s/904275036739/scratchpad')
NOFOLD=set(json.load(open(_S+'/work/nofold.json')));KEEP={'閤','郤','乾'}
_T=opencc.OpenCC('t2s');_F=np.load(_S+'/work/fold.npy')
gb=lambda c:c.encode('gb2312','ignore')!=b''
def wr(c):
    if c in KEEP: return c
    r=_T.convert(c)
    if len(r)!=1: r=c
    if c in NOFOLD or gb(r): return r
    t=chr(_F[ord(c)]) if _F[ord(c)] else r
    return t if gb(t) else r
