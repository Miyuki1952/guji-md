# zh.py 之后即刻核对: 源文件汉字去掉记录中的注号数字后, 须与成品逐字相同; 新增 [n] 数须等于记录数
from verify_fix import *
cj=lambda t:''.join(c for c in t if '\u3400'<=c<='\u9fff' or c>='\U00020000' or '\ue000'<=c<'\uf900')
bad=0
for i in ZH:
    t=html.unescape(dzg.dec(open(f"{dzg.R}/{D[i]['id']}",'rb').read()));B=''.join(loadD(D[i])[1])
    a=dzg.undo(D[i]['id'],cut(i,cj(t)))[0];n=len(re.findall(r'\[\d{1,3}\]|（\d{1,3}）',B))-len(re.findall(r'\[\d{1,3}\]|（\d{1,3}）',t))
    if a!=cj(B) or n!=len(ZH[i]): bad+=1;print('不符',D[i]['title'],len(a),len(cj(B)),n,len(ZH[i]))
print('注号即时核对',len(ZH),'部',sum(map(len,ZH.values())),'处, 不符',bad);sys.exit(bad>0)
