import re,os,glob,urllib.parse as U
R='/home/user/guji-md';n=b=0
for f in [R+'/README.md']+glob.glob(R+'/目录/*.md'):
    for u in re.findall(r'\]\(([^)]+)\)',open(f,encoding='utf8').read()):
        if u.startswith('http'): continue
        n+=1;b+=not os.path.exists(os.path.join(os.path.dirname(f),U.unquote(u)))
print('链接',n,'失效',b)
