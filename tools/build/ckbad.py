# 复查: 归一错字常见搭配, 成品处数 vs 源文件处数(源文件自带的不改)
import sys;sys.path.insert(0,'.')
from coll import *
import dzg
W='田鼢 肩群 群骨 万俟契 赵孟俯 孟俯 李诉 刘煦 刘颁 临灾 神只 地只 守卒 涅盘 洛州 孔急 子诉 大脯 赐脯 田峻 杨宣 李宣 契丹'.split();X=re.compile('|'.join(W))
G=[('万俟','契','卨'),('赵孟','俯','頫'),('地','只','祇')]
def f(i):
    x=D[i];hs,bs=loadD(x);b=collections.Counter(X.findall(''.join(bs)));t=dzg.dec(open(f"{dzg.R}/{x['id']}",'rb').read());return i,b,collections.Counter(X.findall(t))
if __name__=='__main__':
    B=collections.Counter();A=collections.Counter();bk=collections.defaultdict(list)
    with Pool(4) as p:
        for i,b,a in p.imap_unordered(f,range(len(D)),chunksize=64):
            B+=b;A+=a
            for w in b:
                if b[w]>a[w]: bk[w].append((D[i]['title'],b[w]-a[w]))
    for w in W: print(w,'成品',B[w],'源',A[w],'多出',sorted(bk[w],key=lambda z:-z[1])[:4])
