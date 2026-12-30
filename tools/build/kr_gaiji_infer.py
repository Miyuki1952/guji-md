# Kanripo 未还原外字(&KRnnnn;) 反向对齐反推脚本
# 现状: Kanripo 共有 234,392 处未还原外字, 其中 210,694 处(89.9%)位于已与殆知阁配对「同书」的 2,835 部书中。
# 方法: 对齐 Kanripo 原文与已配对的殆知阁正文, 收集每个未映射 &KRnnnn; 的对应字,
#       做 50/50 按书留出检验 (n>=3, 一致率>=95%, 跨书>=2), 输出 work/kr_gaiji_extra.json 供 kr.py 加载。
import sys; sys.path.insert(0, '/tmp/claude-0/s/904275036739/scratchpad/work')
from coll import *
import csv, glob, random, pickle
from multiprocessing import Pool

GAIJI_RE = re.compile(r'&(KR\d+);')

def load_known_gaiji():
    G = {}
    ids_map = {}
    p = S + '/KR-Gaiji/r/charlist.org.txt'
    if os.path.exists(p):
        for l in open(p, encoding='utf8'):
            q = l.rstrip('\n').split('\t')
            if len(q) >= 4 and q[0].startswith('KR'):
                a, b = q[2].strip(), q[3].strip()
                if a: G[q[0]] = a
                elif b: G[q[0]] = b
                if len(q) >= 5 and q[4].strip():
                    ids_map[q[0]] = q[4].strip()
    return G, ids_map

KNOWN_G, IDS_MAP = load_known_gaiji()

def kr_raw_with_tags(kid):
    '读取 Kanripo 原文, 返回 (替换已知外字后的纯正文, 未映射外字在序列中的位置 -> KR编号)'
    d = f'{S}/kr/{kid}'
    fs = sorted(f for f in glob.glob(f'{d}/{kid}*.txt') if re.search(r'_\d+[a-z]?\.txt$', f))
    chunks = []
    for fn in fs:
        for l in open(fn, encoding='utf-8-sig', errors='replace').read().replace('\r', '').split('\n'):
            if re.match(r'^#|\s*:[A-Za-z_-]+:', l): continue
            l = re.sub(r'<(?:pb|md):[^>]*>|¶|@fw', '', l)
            chunks.append(l)
    txt = '\n'.join(chunks)
    # 已知外字先替换, 未知外字替换为占位符 〓 并按顺序记录编号
    tags = []
    def rep(m):
        k = m[1]
        if k in KNOWN_G: return KNOWN_G[k]
        tags.append(k)
        return '\u3013'
    txt = GAIJI_RE.sub(rep, txt)
    c, f = cps(txt)
    pos = np.nonzero(f == 0x3013)[0]
    tag_at = {}
    if len(pos) == len(tags):
        tag_at = dict(zip(pos.tolist(), tags))
    return c, f, tag_at

def pair_one(pair):
    i, kid = pair
    ck, fk, tag_at = kr_raw_with_tags(kid)
    if not tag_at:
        return kid, {}
    hs, bs = loadD(D[i])
    cd, fd = cps(''.join(bs))
    R, eq = diff(fk, fd)
    if R is None or eq < 200:
        return kid, {}
    obs = collections.defaultdict(collections.Counter)
    for a0, a1, b0, b1 in R:
        if a1 - a0 == 1 and b1 - b0 == 1 and a0 in tag_at:
            ch = chr(int(cd[b0]))
            if ch not in '〓□丨防' and not (0xe000 <= ord(ch) < 0xf900):
                obs[tag_at[a0]][ch] += 1
    return kid, {k: dict(v) for k, v in obs.items()}

def build_table(items, mn=3, min_ratio=0.95, min_books=2):
    G = collections.defaultdict(collections.Counter)
    B = collections.defaultdict(lambda: collections.defaultdict(set))
    for kid, obs in items:
        for code, c in obs.items():
            for ch, n in c.items():
                G[code][ch] += n
                B[code][ch].add(kid)
    T = {}
    for code, c in G.items():
        tot = sum(c.values())
        ch, k = c.most_common(1)[0]
        nbks = len(B[code][ch])
        if k >= mn and k / tot >= min_ratio and nbks >= min_books:
            T[code] = (ch, k, tot, nbks)
    return T

if __name__ == '__main__':
    best = json.load(open(S + '/work/best.json', encoding='utf8'))
    pairs = [(r['i'], r['k']) for r in best if r['rel'] in ('同书', '文同题异')]
    print('待反推对齐书对:', len(pairs))
    with Pool(4) as p:
        res = [z for z in p.imap_unordered(pair_one, pairs, chunksize=4) if z[1]]
    print('提取到未映射外字书数:', len(res))
    rng = random.Random(7); rng.shuffle(res); h = len(res) // 2
    tr_tab = build_table(res[:h])
    r = w = 0
    for kid, obs in res[h:]:
        for code, c in obs.items():
            if code in tr_tab:
                target = int(F[ord(tr_tab[code][0])])
                for ch, n in c.items():
                    ok = (int(F[ord(ch)]) == target)
                    r += n * ok; w += n * (not ok)
    print(f'50/50 留出检验: 码表 {len(tr_tab)} 个, 一致率 {r/max(1,r+w):.4f} ({r}/{r+w})')
    full_tab = build_table(res)
    json.dump({k: v[0] for k, v in full_tab.items()}, open(S + '/work/kr_gaiji_extra.json', 'w', encoding='utf8'), ensure_ascii=False)
    with open(S + '/work/kr_gaiji_extra.csv', 'w', encoding='utf-8-sig', newline='') as f:
        wr_ = csv.writer(f)
        wr_.writerow(['外字编号', '反推汉字', '支持处数', '总处数', '见于书数', 'KR-Gaiji_IDS'])
        for k, (ch, cnt_, tot, nbks) in sorted(full_tab.items(), key=lambda z: -z[1][1]):
            wr_.writerow([k, ch, cnt_, tot, nbks, IDS_MAP.get(k, '')])
    print('已写出补充映射:', len(full_tab), '个外字 -> work/kr_gaiji_extra.json & .csv')
