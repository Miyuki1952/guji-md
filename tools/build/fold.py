import numpy as np,json,os
import opencc
S='/tmp/claude-0/s/904275036739/scratchpad/work/'
def build(extra={}):
    F=np.zeros(0x110000,np.uint32)
    c=opencc.OpenCC('t2s')
    jp=None
    try: jp=opencc.OpenCC('jp2t')
    except Exception: pass
    for a,b in((0x3007,0x3008),(0x3400,0x4dc0),(0x4e00,0xa000),(0xf900,0xfb00),(0x20000,0x323b0)):
        for o in range(a,b):
            import unicodedata
            ch=unicodedata.normalize('NFC',chr(o)); 
            r=c.convert(ch); 
            if r==ch and jp and o<0xa000:
                r=c.convert(jp.convert(ch))
            F[o]=ord(r) if len(r)==1 else o
    for k,v in extra.items(): 
        F[F==ord(k)]=ord(v)
    return F
if __name__=='__main__':
    ex=json.load(open(S+'extra.json')) if os.path.exists(S+'extra.json') else {}
    F=build(ex); np.save(S+'fold.npy',F)
    print([chr(F[ord(x)]) for x in '說説爲為巻卷徳絶縁戸乾干後后論国䇿'])
