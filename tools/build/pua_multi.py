# 多码表私用区解码 + 他书补字回流 + 书内一致传播 (扩展 pua4.py)
# 解决 pua4.py 仅使用 EM 第 0 组甲表(1,001 码)的局限, 针对剩余 430,336 处未解私用区代码:
#   1. 对 pua3.py 聚出的全部簇 Ms[0..K-1] 逐簇做 50/50 留出验证, 保留一致率 >= 98% 的次码表;
#   2. 吸收 wild.csv(他书补字) 中跨 >=5 书、一致率 >=96% 的新增稳定码(如 U+ECB7=潜 等 600+ 码);
#   3. 书内一致传播: 同一部书内某非通配 PUA 码若已被多处(>=3) 100% 稳定确定为同一字, 传播至该书其余未命中位置。
from pua4 import *
import csv, os

WILDCARD_MIN_DISTINCT = 6   # 单书内映射到 >=6 个不同字者视为通配占位码(如 U+E7E8/U+E7E9), 禁止书内传播

def eval_cluster(M, ci_set, mn=3, s=0.92):
    '对单个 EM 簇做留出检验, 返回 (acc, total, table, members, non_members)'
    A_ = [i for i in ci_set if (lambda r, t: t >= 5 and r / t >= 0.9)(*score(i, M))]
    X_ = [i for i in ci_set if (lambda r, t: t >= 5 and r / t < 0.6)(*score(i, M))]
    if len(A_) < 8:
        return 0.0, 0, {}, A_, X_
    rng = random.Random(42)
    A_shuf = list(A_); rng.shuffle(A_shuf)
    tr, te = set(A_shuf[::2]), set(A_shuf[1::2])
    T_tr = mp(tr, mn=mn, s=s)
    r = w = 0
    for i, C, _ in L:
        if i in te:
            for (x, z), n in C.items():
                if x in T_tr and z not in '∅〓□丨':
                    g = fo(z) == T_tr[x][0]
                    r += n * g; w += n * (not g)
    acc = r / max(1, r + w)
    T_full = mp(set(A_), mn=mn, s=s)
    return acc, r + w, T_full, A_, X_

def load_wild_stable(wild_csv, min_books=5, min_ratio=0.96):
    '从他书补字(wild.csv)提取跨多书高度稳定的新增 PUA 码, 并返回书内一致映射与通配码集合'
    if not os.path.exists(wild_csv):
        return {}, {}, set()
    code_ch = collections.defaultdict(collections.Counter)
    code_bk = collections.defaultdict(lambda: collections.defaultdict(set))
    book_code = collections.defaultdict(collections.Counter)
    with open(wild_csv, encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            code = row['原代码']; ch = row['补为']; bk = row['路径']
            if code == '防' or not code.startswith('U+') or ch in '∅〓□丨':
                continue
            cp = chr(int(code[2:], 16))
            code_ch[cp][ch] += 1
            code_bk[cp][ch].add(bk)
            book_code[bk, cp][ch] += 1
    wildcards = {cp for (bk, cp), c in book_code.items() if len(c) >= WILDCARD_MIN_DISTINCT}
    stable = {}
    for cp, c in code_ch.items():
        if cp in wildcards: continue
        tot = sum(c.values()); ch, k = c.most_common(1)[0]
        nbks = len(code_bk[cp][ch])
        if nbks >= min_books and k / tot >= min_ratio:
            stable[cp] = (ch, k, tot, nbks)
    # 书内 >=3 次且 100% 一致的专属码, 供书内传播
    book_local = {}
    for (bk, cp), c in book_code.items():
        if cp in wildcards or len(c) != 1: continue
        ch, k = next(iter(c.items()))
        if k >= 3:
            book_local[bk, cp] = (ch, k)
    return stable, book_local, wildcards

def build_multi_tables(wild_csv=S + '/work/wild.csv', min_acc=0.98):
    assigned = set()
    tables = []
    for g, M in enumerate(Ms):
        rem = [i for i in C1 if i not in assigned]
        acc, tot, tab, A_, X_ = eval_cluster(M, rem)
        print(f'簇 {g}: 匹配书 {len(A_)}, 码表 {len(tab)}, 留出一致率 {acc:.4f} ({tot} 处)')
        if acc < min_acc or not tab:
            continue
        f_nb = nb(A_, X_) if len(X_) >= 5 else (lambda i: -1)
        U = [i for i in N if i not in assigned and i not in set(A_) | set(X_)]
        S2 = [i for i in U if f_nb(i) > 4 and not (i in C1 and score(i, M)[1] >= 3 and score(i, M)[0] / score(i, M)[1] < 0.6)]
        use = set(A_) | set(S2)
        assigned |= use
        tables.append(dict(cluster=g, acc=round(acc, 4), books=sorted(use), map={f'U+{ord(k):04X}': list(v) for k, v in tab.items()}))
    wild_stable, book_local, wildcards = load_wild_stable(wild_csv)
    print(f'他书补字回流稳定新码: {len(wild_stable)} | 书内一致可传播码组: {len(book_local)} | 识别通配占位码: {len(wildcards)}')
    out = dict(
        tables=tables,
        wild_stable={f'U+{ord(k):04X}': list(v) for k, v in wild_stable.items()},
        book_local={f'{bk}|U+{ord(cp):04X}': list(v) for (bk, cp), v in book_local.items()},
        wildcards=sorted(f'U+{ord(c):04X}' for c in wildcards),
    )
    json.dump(out, open(S + '/work/pua_multi.json', 'w', encoding='utf8'), ensure_ascii=False)
    print('已写出', S + '/work/pua_multi.json')
    return out

if __name__ == '__main__':
    build_multi_tables()
