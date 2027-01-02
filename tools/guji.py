#!/usr/bin/env python3
"""中文古籍数字人文数据中心 CLI（仅 Python 标准库，跨平台支持 Windows / macOS / Linux）。

整合 15 亿字精校古籍全文库（殆知阁 × 京大 Kanripo）+ Unicode Unihan + CHISE IDS + 哈佛 CBDB + DILA 历代纪年。

核心命令:
  python tools/guji.py find 论语                         按书名/作者/朝代/编号查书（简繁异体归一，附质量分级与 CBDB 作者）
  python tools/guji.py grep 苏轼 --variants              跨平台全文检索（支持 FTS5 毫秒索引 + Unihan 简繁/异体扩展检索）
  python tools/guji.py show 殆知阁/儒藏/四书/论语.md     输出整部书正文（CRLF 兼容，自动拼接分卷并剥离 YAML 头）
  python tools/guji.py char 疏 襜 𣪁 [--corpus]          查 Unicode Unihan 字典 + CHISE 字形拆解 + 异体网 + 语料用例
  python tools/guji.py era 嘉祐三年 / 1058 [--grep]      历代帝王年号 ↔ 公元纪年/干支双向换算，并可一键检索同年史料
  python tools/guji.py person 苏轼 [--network] [--grep]  查哈佛 CBDB 传记/字号/历官/亲属交游/本库著述，并支持全别名联检
  python tools/guji.py place 临安 [--year 1200] [--grep] 查 CBDB/CHGIS 历史政区/经纬度/馆藏方志，并可一键检索语料
  python tools/guji.py index [-p 殆知阁]                 构建本地 SQLite FTS5 trigram 毫秒级全文索引
  python tools/guji.py export -o out.jsonl --enrich      导出 AI/RAG 语料（支持 --tier / --enrich 注入 CBDB 元数据）
  python tools/guji.py sync                              同步外部开源数据库（Unihan / CBDB / DILA）构建 .guji_cache/dh.db
  python tools/guji.py stats                             查看数字人文数据中心全库统计看板
"""

import argparse
import collections
import csv
import gzip
import itertools
import json
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import time

R = pathlib.Path(__file__).resolve().parent.parent
CACHE_DIR = R / '.guji_cache'
DEFAULT_DB = CACHE_DIR / 'fts5.db'
DEFAULT_DH_DB = CACHE_DIR / 'dh.db'
DATA_DIR = R / 'tools' / 'data'

FM_RE = re.compile(r'\A---\r?\n.*?\r?\n---\r?\n', re.DOTALL)
NOTE_RE = re.compile(r'\[\d{1,3}\]|（\d{1,3}）')
PUA_RE = re.compile(r'[\uE000-\uF8FF]')
DIGIT_MD_RE = re.compile(r'^\d+\.md$')

STEMS = '甲乙丙丁戊己庚辛壬癸'
BRANCHES = '子丑寅卯辰巳午未申酉戌亥'
CN_DIGITS = {'零': 0, '〇': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '元': 1}
KANGXI_RADICALS = (
    '', '一', '丨', '丶', '丿', '乙', '亅', '二', '亠', '人', '儿', '入', '八', '冂', '冖', '冫', '几', '凵', '刀', '力',
    '勹', '匕', '匚', '匸', '十', '卜', '卩', '厂', '厶', '又', '口', '囗', '土', '士', '夂', '夊', '夕', '大', '女', '子',
    '宀', '寸', '小', '尢', '尸', '屮', '山', '巛', '工', '己', '巾', '干', '幺', '广', '廴', '廾', '弋', '弓', '彐', '彡',
    '彳', '心', '戈', '戶', '手', '支', '攴', '文', '斗', '斤', '方', '无', '日', '曰', '月', '木', '欠', '止', '歹', '殳',
    '毋', '比', '毛', '氏', '气', '水', '火', '爪', '父', '爻', '爿', '片', '牙', '牛', '犬', '玄', '玉', '瓜', '瓦', '甘',
    '生', '用', '田', '疋', '疒', '癶', '白', '皮', '皿', '目', '矛', '矢', '石', '示', '禸', '禾', '穴', '立', '竹', '米',
    '糸', '缶', '网', '羊', '羽', '老', '而', '耒', '耳', '聿', '肉', '臣', '自', '至', '臼', '舌', '舛', '舟', '艮', '色',
    '艸', '虍', '虫', '血', '行', '衣', '襾', '見', '角', '言', '谷', '豆', '豕', '豸', '貝', '赤', '走', '足', '身', '車',
    '辛', '辰', '辵', '邑', '酉', '釆', '里', '金', '長', '門', '阜', '隶', '隹', '雨', '靑', '非', '面', '革', '韋', '韭',
    '音', '頁', '風', '飛', '食', '首', '香', '馬', '骨', '高', '髟', '鬥', '鬯', '鬲', '鬼', '魚', '鳥', '鹵', '鹿', '麥',
    '麻', '黃', '黍', '黑', '黹', '黽', '鼎', '鼓', '鼠', '鼻', '齊', '齒', '龍', '龜', '龠',
)

_VARIANTS_CACHE = None


def setup_stdio():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass


def read_csv_rows(name):
    p = R / '目录' / name
    if not p.exists():
        return []
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def load_variants():
    global _VARIANTS_CACHE
    if _VARIANTS_CACHE is not None:
        return _VARIANTS_CACHE
    vp = DATA_DIR / 'variants.json.gz'
    if vp.exists():
        with gzip.open(vp, 'rt', encoding='utf-8') as f:
            _VARIANTS_CACHE = json.load(f)
    else:
        fold = {r['字']: r['归一为'] for r in read_csv_rows('异体归一表.csv')}
        strict = collections.defaultdict(set)
        for a, b in fold.items():
            strict[a].add(b)
            strict[b].add(a)
        _VARIANTS_CACHE = {
            'meta': {'sources': ['目录/异体归一表.csv']},
            't2s': fold,
            'strict': {k: ''.join(sorted(v)) for k, v in strict.items()},
            'broad_extra': {},
        }
    return _VARIANTS_CACHE


def norm_str(s: str) -> str:
    v = load_variants()
    t2s = v.get('t2s', {})
    return ''.join(t2s.get(c, c) for c in (s or ''))


def get_char_variants(ch: str, mode: str = 'strict') -> str:
    v = load_variants()
    chars = [ch]
    for c in v.get('strict', {}).get(ch, ''):
        if c not in chars:
            chars.append(c)
    if mode == 'broad':
        for c in v.get('broad_extra', {}).get(ch, ''):
            if c not in chars:
                chars.append(c)
    return ''.join(chars)


def build_variant_regex(query: str, mode: str = 'strict', allow_notes: bool = True) -> str:
    parts = []
    for ch in query:
        vs = get_char_variants(ch, mode=mode)
        if len(vs) > 1:
            escaped = ''.join(re.escape(c) for c in vs)
            parts.append(f'[{escaped}]')
        else:
            parts.append(re.escape(ch))
    sep = r'(?:\[\d{1,3}\]|（\d{1,3}）)?' if allow_notes else ''
    return sep.join(parts)


def strip_frontmatter(text):
    if text.startswith('---\n') or text.startswith('---\r\n'):
        m = FM_RE.match(text)
        if m:
            return text[m.end():], text[:m.end()].count('\n')
    return text, 0


def load_tier_map():
    tiers = {}
    for r in read_csv_rows('质量分级清单.csv'):
        path = r.get('路径', '')
        if path:
            tiers[path] = r
    return tiers


def load_link_maps():
    by_dzg = {}
    by_kr = {}
    for r in read_csv_rows('人物书目关联.csv'):
        dp = r.get('殆知阁路径', '')
        kp = r.get('Kanripo编号', '')
        if dp and dp not in by_dzg:
            by_dzg[dp] = r
        if kp and kp not in by_kr:
            by_kr[kp] = r
    return by_dzg, by_kr


def book_rel_for(rel_posix):
    parts = rel_posix.split('/')
    if parts and DIGIT_MD_RE.match(parts[-1]):
        return '/'.join(parts[:-1]) + '/README.md'
    return rel_posix


def iter_md_files(subpath):
    target = (R / subpath) if not pathlib.Path(subpath).is_absolute() else pathlib.Path(subpath)
    if target.is_file():
        if target.name.lower() != 'readme.md' and target.suffix.lower() == '.md':
            yield target
        return
    if not target.exists():
        return
    for p in sorted(target.rglob('*.md')):
        if p.name.lower() == 'readme.md':
            continue
        yield p


def year_to_ganzhi(year: int) -> str:
    """历史纪年（无公元 0 年：-1 = 公元前 1 年，4 = 甲子）转干支。"""
    astro = year if year > 0 else year + 1
    idx = (astro - 4) % 60
    return STEMS[idx % 10] + BRANCHES[idx % 12]


def fmt_year(year) -> str:
    if year is None or year == '':
        return '?'
    y = int(year)
    return f'前{-y}' if y < 0 else str(y)


def parse_cn_num(s: str):
    s = (s or '').strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if s == '元':
        return 1
    if s in CN_DIGITS:
        return CN_DIGITS[s]
    s = s.replace('廿', '二十').replace('卅', '三十')
    if '十' in s:
        a, b = s.split('十', 1)
        tens = CN_DIGITS.get(a, 1) if a else 1
        ones = CN_DIGITS.get(b, 0) if b else 0
        return tens * 10 + ones
    # 两位纯汉字如 二三
    val = 0
    for ch in s:
        if ch not in CN_DIGITS:
            return None
        val = val * 10 + CN_DIGITS[ch]
    return val


def num_to_cn_reign_year(n: int) -> str:
    if n == 1:
        return '元'
    digits = '零一二三四五六七八九'
    if n < 10:
        return digits[n]
    if n == 10:
        return '十'
    if n < 20:
        return '十' + digits[n % 10]
    t, o = divmod(n, 10)
    return digits[t] + '十' + (digits[o] if o else '')


def unicode_block_name(cp: int) -> str:
    ranges = (
        (0x3400, 0x4DBF, 'CJK Extension A'),
        (0x4E00, 0x9FFF, 'CJK Unified Ideographs (BMP)'),
        (0xF900, 0xFAFF, 'CJK Compatibility Ideographs'),
        (0x20000, 0x2A6DF, 'CJK Extension B'),
        (0x2A700, 0x2B73F, 'CJK Extension C'),
        (0x2B740, 0x2B81F, 'CJK Extension D'),
        (0x2B820, 0x2CEAF, 'CJK Extension E'),
        (0x2CEB0, 0x2EBEF, 'CJK Extension F'),
        (0x2EBF0, 0x2EE5F, 'CJK Extension I'),
        (0x30000, 0x3134F, 'CJK Extension G'),
        (0x31350, 0x323AF, 'CJK Extension H'),
    )
    for lo, hi, name in ranges:
        if lo <= cp <= hi:
            return name
    return 'Other Unicode'


# ============================================================================
# 子命令 1: find
# ============================================================================

def cmd_find(a):
    q = norm_str(a.q)
    dy_filter = norm_str(a.dynasty) if getattr(a, 'dynasty', '') else ''
    allow_tiers = set(t.strip().upper() for t in a.tier.split(',') if t.strip()) if a.tier else None
    tier_map = load_tier_map()
    by_dzg, _ = load_link_maps()
    ids = set()
    shown = 0

    for r in read_csv_rows('殆知阁.csv'):
        link = by_dzg.get(r['路径'])
        dy = link['朝代'] if link else ''
        auth = link['CBDB规范名'] if link else ''
        hit = q in norm_str(r['书名']) or (link and (q in norm_str(auth) or q in norm_str(link.get('目录作者', ''))))
        if not hit:
            continue
        if dy_filter and dy_filter not in norm_str(dy):
            continue
        tinfo = tier_map.get(r['路径'])
        tier = tinfo['等级'] if tinfo else '-'
        if allow_tiers and tier not in allow_tiers:
            continue
        if r.get('Kanripo主对应'):
            ids.add(r['Kanripo主对应'])
        auth_tag = f'{dy}·{auth}(CBDB:{link["CBDB_ID"]})' if link else '-'
        print('殆知阁', f'[{tier}]', r['书名'], auth_tag, r['字数'] + '字', r['对照状态'], r['Kanripo主对应'], r['路径'], sep='\t')
        shown += 1
        if a.limit and shown >= a.limit:
            return

    if not allow_tiers:
        for r in read_csv_rows('Kanripo.csv'):
            if dy_filter and dy_filter not in norm_str(r['朝代']):
                continue
            if r['编号'] in ids or any(q in norm_str(r[k]) for k in ('书名', '作者', '编号')):
                print('Kanripo', r['编号'], r['书名'], r['朝代'], r['作者'], r['底本'], r['字数'] + '字', r['路径'], sep='\t')
                shown += 1
                if a.limit and shown >= a.limit:
                    return


# ============================================================================
# 子命令 2: grep (支持 --variants 简繁/异体扩展检索)
# ============================================================================

def _grep_fts5(q_list, subpath, limit, db_path, rx):
    conn = sqlite3.connect(str(db_path))
    try:
        fts_q = ' OR '.join('"' + q.replace('"', '""') + '"' for q in q_list)
        prefix = subpath.replace('\\', '/').rstrip('/')
        if prefix in ('', '.'):
            sql = 'SELECT path, line_no, raw_text FROM docs WHERE docs MATCH ? LIMIT ?'
            params = (fts_q, limit * 6)
        else:
            sql = 'SELECT path, line_no, raw_text FROM docs WHERE docs MATCH ? AND (path = ? OR path LIKE ?) LIMIT ?'
            params = (fts_q, prefix, prefix + '/%', limit * 6)

        k = 0
        for path, line_no, raw_text in conn.execute(sql, params):
            for m in rx.finditer(raw_text):
                if k >= limit:
                    print(f'…只显示前 {limit} 条（-n 调整，FTS5 索引命中）')
                    return True
                k += 1
                print(f'{path}:{line_no}:{m.group(0)}')
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()


def _grep_rg(subpath, limit, pat, rx):
    rg = shutil.which('rg')
    if not rg:
        return False
    target = R / subpath
    if not target.exists():
        print(f'路径不存在或未稀疏检出：{subpath}', file=sys.stderr)
        return True
    cmd = [rg, '--no-heading', '--line-number', '--color', 'never', '-g', '*.md', '-g', '!README.md', '-e', pat, subpath]
    p = subprocess.Popen(cmd, cwd=R, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace')
    k = 0
    try:
        for line in p.stdout:
            parts = line.rstrip('\r\n').split(':', 2)
            if len(parts) < 3:
                continue
            f, n, t = parts
            f = f.replace('\\', '/')
            for m in rx.finditer(t):
                if k >= limit:
                    p.kill()
                    print(f'…只显示前 {limit} 条（-n 调整）')
                    return True
                k += 1
                print(f'{f}:{n}:{m.group(0)}')
    finally:
        p.wait()
    return True


def _grep_python(subpath, limit, rx):
    k = 0
    for f in iter_md_files(subpath):
        rel = f.relative_to(R).as_posix()
        try:
            text = f.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        body, fm_lines = strip_frontmatter(text)
        for idx, line in enumerate(body.splitlines(), start=fm_lines + 1):
            for m in rx.finditer(line):
                if k >= limit:
                    print(f'…只显示前 {limit} 条（-n 调整）')
                    return
                k += 1
                print(f'{rel}:{idx}:{m.group(0)}')


def run_corpus_grep(query, subpath='殆知阁', limit=30, db='', no_index=False, pure_python=False, regex=False, variants=''):
    db_path = pathlib.Path(db) if db else DEFAULT_DB

    if regex:
        pat = query
        fts_queries = None
    elif variants:
        q_clean = NOTE_RE.sub('', query)
        pat = build_variant_regex(q_clean, mode=variants, allow_notes=True)
        # 若所有异体展开组合 <= 24 且长度 >= 3，优先走 FTS5 OR 毫秒检索！
        fts_queries = None
        if len(q_clean) >= 3:
            char_sets = [get_char_variants(c, mode=variants) for c in q_clean]
            prod = 1
            for cs in char_sets:
                prod *= len(cs)
                if prod > 24:
                    break
            if prod <= 24:
                fts_queries = [''.join(t) for t in itertools.product(*char_sets)]
    else:
        q_clean = NOTE_RE.sub('', query)
        pat = r'(?:\[\d{1,3}\]|（\d{1,3}）)?'.join(map(re.escape, q_clean))
        fts_queries = [q_clean] if len(q_clean) >= 3 else None

    rx = re.compile('.{0,30}' + pat + '.{0,40}')

    if not no_index and fts_queries and db_path.exists():
        if _grep_fts5(fts_queries, subpath, limit, db_path, rx):
            return

    if not pure_python and _grep_rg(subpath, limit, pat, rx):
        return
    _grep_python(subpath, limit, rx)


def cmd_grep(a):
    run_corpus_grep(
        query=a.q,
        subpath=a.p,
        limit=a.n,
        db=a.db,
        no_index=a.no_index,
        pure_python=a.pure_python,
        regex=a.regex,
        variants=a.variants or '',
    )


# ============================================================================
# 子命令 3: show
# ============================================================================

def cmd_show(a):
    p = R / a.path
    if not p.exists():
        sys.exit(f'文件不存在（若使用稀疏检出，请先 git sparse-checkout add）：{a.path}')
    if p.name.lower() == 'readme.md':
        files = sorted(
            (x for x in p.parent.iterdir() if x.suffix.lower() == '.md' and x.name.lower() != 'readme.md'),
            key=lambda x: (0, int(x.stem)) if x.stem.isdigit() else (1, x.name),
        )
    else:
        files = [p]
    for f in files:
        txt = f.read_text(encoding='utf-8')
        if not a.raw:
            txt, _ = strip_frontmatter(txt)
        print(txt)


# ============================================================================
# 子命令 4: char (Unicode Unihan + CHISE IDS + 异体网 + 语料用例)
# ============================================================================

def _parse_char_args(items):
    out = []
    for tok in items:
        tok = tok.strip()
        if not tok:
            continue
        if re.fullmatch(r'(?:U\+)?[0-9A-Fa-f]{4,6}', tok) and tok.upper().startswith('U+'):
            out.append(chr(int(tok[2:], 16)))
        else:
            for ch in tok:
                if not ch.isspace() and ch not in out:
                    out.append(ch)
    return out


def cmd_char(a):
    targets = _parse_char_args(a.chars)
    if not targets:
        sys.exit('请提供至少一个汉字或 Unicode 码位（如：guji.py char 疏 襜 U+23A81）')

    dict_path = DATA_DIR / 'char_dict.tsv.gz'
    if not dict_path.exists():
        sys.exit(f'未找到内置字表 {dict_path}，请先运行 python tools/guji.py sync --build-dist')

    wanted = set(targets)
    found = {}
    with gzip.open(dict_path, 'rt', encoding='utf-8') as f:
        header = f.readline().rstrip('\n').split('\t')
        for line in f:
            if not line or line[0] not in wanted:
                continue
            cols = line.rstrip('\n').split('\t')
            if len(cols) >= len(header):
                found[cols[0]] = dict(zip(header, cols))
                if len(found) == len(wanted):
                    break

    for idx, ch in enumerate(targets):
        if idx > 0:
            print()
        cp = ord(ch)
        rec = found.get(ch, {})
        rs = rec.get('rs', '')
        rs_fmt = ''
        if rs and '.' in rs:
            rad_part, rem_part = rs.split('.', 1)
            rad_num = int(rad_part.rstrip("'")) if rad_part.rstrip("'").isdigit() else 0
            rad_gl = KANGXI_RADICALS[rad_num] if 1 <= rad_num < len(KANGXI_RADICALS) else ''
            rs_fmt = f'{rad_gl}部({rad_part})+{rem_part}画'
        print(f'=== {ch}  U+{cp:04X}  [{unicode_block_name(cp)}] ===')
        if rs_fmt or rec.get('strokes'):
            print(f'  部首笔画 : {rs_fmt or "-"}  |  总笔画: {rec.get("strokes") or "-"}')
        if rec.get('ids'):
            print(f'  字形拆解 : {rec["ids"]}  (CHISE/CJKVI IDS)')
        readings = []
        if rec.get('mandarin'):
            readings.append(f'普通话: {rec["mandarin"]}')
        if rec.get('cantonese'):
            readings.append(f'粤语: {rec["cantonese"]}')
        if rec.get('tang'):
            readings.append(f'中古唐音: {rec["tang"]}')
        if rec.get('fanqie'):
            readings.append(f'反切: {rec["fanqie"]}')
        if readings:
            print('  字音     : ' + '  |  '.join(readings))
        dicts = []
        if rec.get('kangxi'):
            dicts.append(f'康熙字典 {rec["kangxi"]}')
        if rec.get('hanyu'):
            dicts.append(f'汉语大字典 {rec["hanyu"]}')
        if rec.get('sbgy'):
            dicts.append(f'宋本广韵 {rec["sbgy"]}')
        if dicts:
            print('  辞书索引 : ' + '  |  '.join(dicts))
        if rec.get('definition'):
            print(f'  Unihan释 : {rec["definition"]}')
        if rec.get('variants'):
            print(f'  Unihan异 : {rec["variants"]}')
        sv = get_char_variants(ch, 'strict')
        bv = get_char_variants(ch, 'broad')
        if len(sv) > 1 or len(bv) > 1:
            print(f'  等价检索 : strict=[{sv}]' + (f'  |  broad=[{bv}]' if bv != sv else ''))

        if a.corpus:
            print(f'  --- 语料用例（目录: {a.p}，最多 {a.n} 条）---')
            run_corpus_grep(ch, subpath=a.p, limit=a.n, no_index=True)


# ============================================================================
# 子命令 5: era (历代年号 ↔ 公元纪年/干支双向换算)
# ============================================================================

def load_reigns():
    p = DATA_DIR / 'reigns.tsv'
    if not p.exists():
        sys.exit(f'未找到年号表 {p}，请先运行 python tools/guji.py sync --build-dist')
    with open(p, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def cmd_era(a):
    reigns = load_reigns()
    raw_q = a.q.strip()
    dy_filter = norm_str(a.dynasty) if a.dynasty else ''

    # 模式 A：按公元纪年查询（如 1058 / -140 / 公元前140年 / BC140）
    m_yr = re.fullmatch(r'(?:公元)?(前|BC|BCE|-)?\s*(\d{1,4})\s*年?', raw_q, re.I)
    if m_yr:
        yr = int(m_yr.group(2))
        if m_yr.group(1):
            yr = -yr
        if yr == 0:
            sys.exit('历史纪年无公元 0 年（公元前 1 年即 -1，次年为公元 1 年）。')
        gz = year_to_ganzhi(yr)
        print(f'=== 公元 {fmt_year(yr)} 年（干支：{gz}）并发年号 ===')
        hits = []
        for r in reigns:
            sy, ey = int(r['start_year']), int(r['end_year'])
            if sy <= yr <= ey:
                if dy_filter and dy_filter not in norm_str(r['dynasty']):
                    continue
                offset = yr - sy + 1
                if sy < 0 < yr:
                    offset -= 1
                hits.append((r, offset))
        if not hits:
            print('  （未检得对应中国历代年号记录）')
            return
        for r, offset in hits:
            emp = r['emperor'] or '-'
            cn_y = num_to_cn_reign_year(offset)
            print(f"  {r['dynasty']}\t{emp}\t{r['era_trad']}{cn_y}年（第{offset}年）\t[{fmt_year(r['start_year'])}..{fmt_year(r['end_year'])}]\t({r['source']})")
        if a.grep and hits:
            top_r, top_off = hits[0]
            q_str = top_r['era_simp'] + num_to_cn_reign_year(top_off) + '年'
            print(f'\n--- 语料史料检索：{q_str}（自动异体扩展，目录: {a.p}）---')
            run_corpus_grep(q_str, subpath=a.p, limit=a.n, variants='strict')
        return

    # 模式 B：按年号（+年数）查询（如 嘉祐三年 / 贞观17年 / 乾隆 / 建元元年）
    q_clean = re.sub(r'\s+', '', raw_q)
    m_era = re.match(r'^([\u4e00-\u9fff]{2,4}?)(?:(元|[一二三四五六七八九十廿卅〇零\d]{1,3})年?)?$', q_clean)
    if not m_era:
        sys.exit(f'无法解析纪年查询：{raw_q}（示例：嘉祐三年、康熙、1058、公元前140年）')

    era_part = m_era.group(1)
    yr_part = m_era.group(2)
    yr_num = parse_cn_num(yr_part) if yr_part else None
    era_norm = norm_str(era_part)
    # 同时支持用 strict 异体容错匹配（如 嘉佑 <-> 嘉祐）
    era_rx = re.compile('^' + build_variant_regex(era_part, mode='strict', allow_notes=False) + '$')

    hits = []
    for r in reigns:
        if r['era_simp'] == era_norm or r['era_trad'] == era_part or era_rx.match(r['era_trad']) or era_rx.match(r['era_simp']):
            if dy_filter and dy_filter not in norm_str(r['dynasty']):
                continue
            hits.append(r)

    if not hits:
        print(f'未检得年号：{era_part}')
        return

    if yr_num is not None:
        print(f'=== {era_part}{num_to_cn_reign_year(yr_num)}年（第 {yr_num} 年）换算 ===')
    else:
        print(f'=== 历代年号「{era_part}」（共 {len(hits)} 条）===')

    for r in hits:
        sy, ey, max_y = int(r['start_year']), int(r['end_year']), int(r['max_reign_year'])
        emp = r['emperor'] or '-'
        if yr_num is not None:
            calc_y = sy + yr_num - 1
            if sy < 0 and calc_y >= 0:
                calc_y += 1
            valid = '' if calc_y <= ey else f' [超出本年号止年 {fmt_year(ey)}]'
            gz = year_to_ganzhi(calc_y)
            print(f"  {r['dynasty']}\t{emp}\t{r['era_trad']}{num_to_cn_reign_year(yr_num)}年\t= 公元 {fmt_year(calc_y)} 年（{gz}）\t[本年号 {fmt_year(sy)}..{fmt_year(ey)}]{valid}")
        else:
            print(f"  {r['dynasty']}\t{emp}\t{r['era_trad']}\t公元 {fmt_year(sy)}..{fmt_year(ey)} 年（{year_to_ganzhi(sy)}..{year_to_ganzhi(ey)}，共{max_y}年）\t({r['source']})")

    if a.grep:
        q_str = (hits[0]['era_simp'] + num_to_cn_reign_year(yr_num) + '年') if yr_num is not None else hits[0]['era_simp']
        print(f'\n--- 语料史料检索：{q_str}（自动异体扩展，目录: {a.p}）---')
        run_corpus_grep(q_str, subpath=a.p, limit=a.n, variants='strict')


# ============================================================================
# 子命令 6: person (哈佛 CBDB 传记/字号/历官/亲属交游/本库著述 + 全别名联检)
# ============================================================================

def _person_offline_csv(a):
    q = a.q.strip()
    q_norm = norm_str(q)
    dy_filter = norm_str(a.dynasty) if a.dynasty else ''
    rows = read_csv_rows('人物书目关联.csv')
    by_pid = collections.defaultdict(list)
    for r in rows:
        if q.isdigit() and r['CBDB_ID'] == q:
            hit = True
        else:
            hit = (q_norm == norm_str(r['CBDB规范名']) or q_norm == norm_str(r['目录作者']) or q_norm in norm_str(r['别称字号']))
        if not hit:
            continue
        if dy_filter and dy_filter not in norm_str(r['朝代']):
            continue
        by_pid[r['CBDB_ID']].append(r)

    if not by_pid:
        print(f'内置关联表中未检得「{q}」（提示：运行 python tools/guji.py sync 可解锁全部 64.9 万位哈佛 CBDB 历史人物）。')
        return

    print(f'[离线轻量模式：命中 {len(by_pid)} 位馆藏著者；运行 python tools/guji.py sync 可解锁 64.9 万 CBDB 全库与社会网络]')
    tier_ord = {'S': 0, 'A': 1, 'B': 2, 'C': 3, 'D': 4, '-': 5}
    for pid, books in list(by_pid.items())[:a.limit]:
        b0 = books[0]
        print(f"\n=== {b0['CBDB规范名']}  [CBDB #{pid}]  ({b0['朝代']}，{fmt_year(b0['生年'])}–{fmt_year(b0['卒年'])}) ===")
        if b0['籍贯']:
            print(f"  籍贯     : {b0['籍贯']}")
        if b0['别称字号']:
            print(f"  别称字号 : {b0['别称字号']}")
        print(f"  CBDB链接 : {b0['CBDB链接']}")
        books.sort(key=lambda x: (tier_ord.get(x['质量等级'], 9), x['书名']))
        print(f'  馆藏著述 : 共 {len(books)} 部')
        for b in books[:15]:
            loc = b['殆知阁路径'] or b['Kanripo编号']
            print(f"    [{b['质量等级']}] {b['书名']}\t{loc}")
        if a.grep:
            terms = [b0['CBDB规范名']]
            for seg in b0['别称字号'].split('；'):
                nm = seg.split('(', 1)[0].strip()
                if 2 <= len(nm) <= 4 and nm not in terms:
                    terms.append(nm)
            pat = '|'.join(build_variant_regex(t, mode='strict', allow_notes=False) for t in terms[:6])
            print(f'  --- 全别名联检（{" | ".join(terms[:6])}，目录: {a.p}）---')
            run_corpus_grep(pat, subpath=a.p, limit=a.n, regex=True)


def cmd_person(a):
    dh_path = pathlib.Path(a.dh_db) if a.dh_db else DEFAULT_DH_DB
    if not dh_path.exists():
        _person_offline_csv(a)
        return

    q = a.q.strip()
    q_norm = norm_str(q)
    dy_filter = norm_str(a.dynasty) if a.dynasty else ''
    conn = sqlite3.connect(str(dh_path))
    try:
        pids = []
        if q.isdigit():
            row = conn.execute('SELECT person_id FROM persons WHERE person_id = ?', (int(q),)).fetchone()
            if row:
                pids = [row[0]]
        else:
            # 先查规范名，再查字号别称精确匹配，若仍无命中且>=2字则做字号前缀匹配（如 东坡 -> 東坡居士）
            for r in conn.execute('SELECT person_id FROM persons WHERE name_simp = ? OR name_trad = ?', (q_norm, q)):
                pids.append(r[0])
            for r in conn.execute('SELECT DISTINCT person_id FROM altnames WHERE alt_simp = ? OR alt_trad = ?', (q_norm, q)):
                if r[0] not in pids:
                    pids.append(r[0])
            if not pids and len(q_norm) >= 2:
                for r in conn.execute('SELECT DISTINCT person_id FROM altnames WHERE alt_simp LIKE ? LIMIT 50', (q_norm + '%',)):
                    if r[0] not in pids:
                        pids.append(r[0])

        if not pids:
            print(f'CBDB 64.9 万人物库中未检得「{q}」。')
            return

        # 读取候选并按“本库馆藏著述数 + CBDB著述数 + 历官数”排序，优先展示最知名历史人物
        ranked = []
        for pid in pids[:100]:
            p = conn.execute(
                'SELECT person_id, name_trad, name_simp, pinyin, dynasty, birth_year, death_year, index_year, native_place, lon, lat, notes '
                'FROM persons WHERE person_id = ?', (pid,)
            ).fetchone()
            if not p:
                continue
            if dy_filter and dy_filter not in norm_str(p[4] or ''):
                continue
            c_cnt = conn.execute('SELECT COUNT(*) FROM corpus_links WHERE cbdb_id = ?', (pid,)).fetchone()[0]
            t_cnt = conn.execute('SELECT COUNT(*) FROM person_texts WHERE person_id = ?', (pid,)).fetchone()[0]
            o_cnt = conn.execute('SELECT COUNT(*) FROM offices WHERE person_id = ?', (pid,)).fetchone()[0]
            exact_name = 1 if (p[2] == q_norm or p[1] == q) else 0
            ranked.append(((c_cnt > 0, exact_name, c_cnt * 20 + t_cnt * 5 + o_cnt, -pid), p))

        ranked.sort(key=lambda x: x[0], reverse=True)
        if not ranked:
            print(f'在朝代筛选「{a.dynasty}」下未检得「{q}」。')
            return

        total_hits = len(ranked)
        if total_hits > a.limit:
            print(f'共检得 {total_hits} 位历史人物，按学术关联度显示前 {a.limit} 位（--limit 调整，--dynasty 限朝代）：')

        tier_ord = {'S': 0, 'A': 1, 'B': 2, 'C': 3, 'D': 4, '-': 5}
        for _, p in ranked[:a.limit]:
            pid, n_trad, n_simp, pinyin, dy, by, dy_yr, idx_yr, native, lon, lat, notes = p
            life = f'{fmt_year(by)}–{fmt_year(dy_yr)}' if (by or dy_yr) else (f'指数年 {fmt_year(idx_yr)}' if idx_yr else '生卒未详')
            print(f'\n=== {n_trad} ({pinyin})  [CBDB #{pid}]  {dy or "朝代未详"} · {life} ===')
            if native:
                coord = f' ({lon:.3f}E, {lat:.3f}N)' if (lon is not None and lat is not None) else ''
                print(f'  籍贯     : {native}{coord}')
            print(f'  CBDB链接 : https://cbdb.fas.harvard.edu/cbdbapi/person.php?id={pid}')

            alts = conn.execute('SELECT alt_trad, alt_type FROM altnames WHERE person_id = ? LIMIT 20', (pid,)).fetchall()
            if alts:
                seen_a = []
                for at, tp in alts:
                    lbl = f'{at}({tp})' if tp else at
                    if lbl not in seen_a:
                        seen_a.append(lbl)
                print('  字号别称 : ' + '；'.join(seen_a[:12]))

            offs = conn.execute('SELECT DISTINCT office_trad FROM offices WHERE person_id = ? LIMIT 15', (pid,)).fetchall()
            if offs:
                print('  主要历官 : ' + '、'.join(r[0] for r in offs[:10]))

            # 本库馆藏著述
            c_books = conn.execute(
                'SELECT tier, title, dzg_path, kr_id FROM corpus_links WHERE cbdb_id = ?', (pid,)
            ).fetchall()
            if c_books:
                c_books.sort(key=lambda x: (tier_ord.get(x[0], 9), x[1]))
                print(f'  馆藏著述 : 共 {len(c_books)} 部（可直接 guji.py show 阅读）')
                for tier, title, dp, kp in c_books[:15]:
                    print(f'    [{tier}] {title}\t{dp or kp}')
                if len(c_books) > 15:
                    print(f'    …其余 {len(c_books) - 15} 部省略')

            # CBDB 著录书目（补充）
            cbdb_texts = conn.execute(
                'SELECT DISTINCT title_trad, role FROM person_texts WHERE person_id = ? LIMIT 12', (pid,)
            ).fetchall()
            if cbdb_texts:
                print('  CBDB著录 : ' + '；'.join(f'《{t}》({r})' if r else f'《{t}》' for t, r in cbdb_texts[:8]))

            if a.network:
                kins = conn.execute('SELECT rel_chn, kin_name, kin_id FROM kinship WHERE person_id = ? LIMIT 15', (pid,)).fetchall()
                if kins:
                    print('  亲属关系 : ' + '；'.join(f'{rel}:{kn}(#{kid})' for rel, kn, kid in kins[:12]))
                assocs = conn.execute('SELECT assoc_desc, assoc_name, assoc_id FROM assoc WHERE person_id = ? LIMIT 15', (pid,)).fetchall()
                if assocs:
                    print('  社会交游 : ' + '；'.join(f'{ad}:{an}(#{aid})' for ad, an, aid in assocs[:12]))

            if a.grep:
                # 组合规范名 + 高区分度字/别号（排除通用两字谥号如 文忠/文正 避免混入他人）进行全库联合检索
                terms = [n_trad]
                for at, tp in alts:
                    if tp in ('字', '室名、別號', '别名、曾用名', '法號', '道號') and 2 <= len(at) <= 4:
                        if norm_str(at) not in [norm_str(x) for x in terms]:
                            terms.append(at)
                        # 若号以 居士/先生/道人/散人 结尾（如 東坡居士），同时纳入简称（東坡）
                        if len(at) == 4 and at.endswith(('居士', '先生', '道人', '散人', '山人', '老人')):
                            short_at = at[:2]
                            if norm_str(short_at) not in [norm_str(x) for x in terms]:
                                terms.append(short_at)
                    if len(terms) >= 6:
                        break
                pat = '|'.join(build_variant_regex(t, mode='strict', allow_notes=False) for t in terms)
                print(f'  --- 全别名语料联检（{" | ".join(terms)}，目录: {a.p}）---')
                run_corpus_grep(pat, subpath=a.p, limit=a.n, regex=True)
    finally:
        conn.close()


# ============================================================================
# 子命令 7: place (CBDB/CHGIS 历史政区 + 经纬度 + 馆藏方志 + 语料检索)
# ============================================================================

def cmd_place(a):
    q = a.q.strip()
    q_norm = norm_str(q)
    dh_path = pathlib.Path(a.dh_db) if a.dh_db else DEFAULT_DH_DB

    if dh_path.exists():
        conn = sqlite3.connect(str(dh_path))
        try:
            if q.isdigit():
                rows = conn.execute(
                    'SELECT addr_id, name_trad, name_simp, admin_type, first_year, last_year, parent_name, lon, lat, alt_names '
                    'FROM places WHERE addr_id = ?', (int(q),)
                ).fetchall()
            else:
                rows = conn.execute(
                    'SELECT addr_id, name_trad, name_simp, admin_type, first_year, last_year, parent_name, lon, lat, alt_names '
                    'FROM places WHERE name_simp = ? OR name_trad = ? OR name_simp LIKE ? ORDER BY (name_simp = ?) DESC, addr_id ASC LIMIT 30',
                    (q_norm, q, q_norm + '%', q_norm)
                ).fetchall()

            if a.year is not None:
                rows = [r for r in rows if (r[4] is None or r[4] <= a.year) and (r[5] is None or r[5] >= a.year)]

            if not rows:
                print(f'CHGIS/CBDB 历史地名库中未检得「{q}」。')
            else:
                print(f'=== 历史政区「{q}」（CHGIS/CBDB 命中 {len(rows)} 条）===')
                for r in rows[:a.limit]:
                    aid, nt, ns, atype, fy, ly, par, lon, lat, alts = r
                    span = f'{fmt_year(fy)}..{fmt_year(ly)}' if (fy is not None or ly is not None) else '年代未详'
                    coord = f'{lon:.4f}E, {lat:.4f}N' if (lon is not None and lat is not None) else '无坐标'
                    par_s = f'隶属:{par}' if par else ''
                    print(f'  [#{aid}] {nt} ({atype or "-"})  {span}  {par_s}  [{coord}]' + (f'  别名:{alts}' if alts else ''))

            gaz = conn.execute(
                'SELECT tier, title, place_trad, category, path FROM gazetteers WHERE place_simp LIKE ? OR title LIKE ? LIMIT 20',
                (f'%{q_norm}%', f'%{q_norm}%')
            ).fetchall()
            if gaz:
                print(f'\n=== 馆藏相关方志与地理典籍（{len(gaz)} 部）===')
                for tier, title, pt, cat, path in gaz:
                    print(f'  [{tier}] {title}\t({pt} · {cat})\t{path}')
        finally:
            conn.close()
    else:
        gaz_rows = read_csv_rows('地名方志索引.csv')
        hits = [r for r in gaz_rows if q_norm in norm_str(r['地名']) or q_norm in norm_str(r['书名'])]
        print('[离线轻量模式；运行 python tools/guji.py sync 可解锁全部 30,156 条 CHGIS/CBDB 历史政区与经纬度]')
        if not hits:
            print(f'内置方志索引中未检得「{q}」。')
        else:
            for r in hits[:a.limit]:
                print(f"  [{r['质量等级']}] {r['书名']}\t{r['地名']}({r['政区级别']}, {r['上级政区']}, {r['经度']},{r['纬度']})\t{r['路径']}")

    if a.grep:
        print(f'\n--- 语料史料检索：{q}（自动异体扩展，目录: {a.p}）---')
        run_corpus_grep(q, subpath=a.p, limit=a.n, variants='strict')


# ============================================================================
# 子命令 8: index
# ============================================================================

def cmd_index(a):
    t0 = time.time()
    db_path = pathlib.Path(a.db) if a.db else DEFAULT_DB
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    conn.execute('PRAGMA synchronous = OFF')
    conn.execute('PRAGMA journal_mode = OFF')
    conn.execute('PRAGMA temp_store = MEMORY')
    conn.execute('CREATE VIRTUAL TABLE docs USING fts5(path UNINDEXED, line_no UNINDEXED, raw_text UNINDEXED, body, tokenize=trigram)')

    batch = []
    file_cnt = 0
    row_cnt = 0
    char_cnt = 0

    for f in iter_md_files(a.p):
        rel = f.relative_to(R).as_posix()
        txt = f.read_text(encoding='utf-8', errors='replace')
        body, fm_lines = strip_frontmatter(txt)
        file_cnt += 1
        for idx, line in enumerate(body.splitlines(), start=fm_lines + 1):
            s = line.strip()
            if not s:
                continue
            clean = NOTE_RE.sub('', s)
            batch.append((rel, idx, s, clean))
            row_cnt += 1
            char_cnt += len(clean)
            if len(batch) >= 20000:
                conn.executemany('INSERT INTO docs(path, line_no, raw_text, body) VALUES (?,?,?,?)', batch)
                batch.clear()

    if batch:
        conn.executemany('INSERT INTO docs(path, line_no, raw_text, body) VALUES (?,?,?,?)', batch)
    conn.commit()
    conn.close()
    dt = time.time() - t0
    mb = db_path.stat().st_size / (1024 * 1024)
    print(f'[INDEX OK] files={file_cnt:,} | lines={row_cnt:,} | chars={char_cnt:,} | db={db_path} ({mb:.1f} MB) | {dt:.1f}s')


# ============================================================================
# 子命令 9: export (新增 --enrich 注入 CBDB 人物元数据 & --normalize-variants)
# ============================================================================

def cmd_export(a):
    t0 = time.time()
    tier_map = load_tier_map()
    cat_map = {r['路径']: (r['书名'], r['分类'], r.get('Kanripo主对应', '')) for r in read_csv_rows('殆知阁.csv')}
    by_dzg, by_kr = load_link_maps() if a.enrich else ({}, {})
    kr_meta = {r['编号']: (r['朝代'], r['作者']) for r in read_csv_rows('Kanripo.csv')} if a.enrich else {}
    t2s_trans = str.maketrans(load_variants().get('t2s', {})) if a.normalize_variants else None
    allow_tiers = set(t.strip().upper() for t in a.tier.split(',') if t.strip()) if a.tier else None

    out_path = pathlib.Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rec_cnt = 0
    char_cnt = 0

    with open(out_path, 'w', encoding='utf-8') as out:
        for f in iter_md_files(a.p):
            rel = f.relative_to(R).as_posix()
            brel = book_rel_for(rel)
            tinfo = tier_map.get(brel)
            tier = tinfo['等级'] if tinfo else 'U'
            if allow_tiers and tier not in allow_tiers:
                continue
            book, cat, kr_id = cat_map.get(brel, (f.stem, '', ''))
            txt = f.read_text(encoding='utf-8', errors='replace')
            body, _ = strip_frontmatter(txt)
            body = body.strip()
            if not body:
                continue
            pua_n = len(PUA_RE.findall(body))
            if a.mask_pua and pua_n:
                body = PUA_RE.sub('〓', body)
            if a.strip_notes:
                body = NOTE_RE.sub('', body)
            if t2s_trans is not None:
                body = body.translate(t2s_trans)

            extra_meta = {}
            if a.enrich:
                link = by_dzg.get(brel) or (by_kr.get(kr_id) if kr_id else None)
                if kr_id:
                    extra_meta['kanripo_id'] = kr_id
                if link:
                    extra_meta['dynasty'] = link['朝代']
                    extra_meta['author'] = link['CBDB规范名']
                    extra_meta['cbdb_person_id'] = int(link['CBDB_ID'])
                    if link['生年']:
                        extra_meta['birth_year'] = int(link['生年'])
                    if link['卒年']:
                        extra_meta['death_year'] = int(link['卒年'])
                    if link['籍贯']:
                        extra_meta['native_place'] = link['籍贯']
                elif kr_id and kr_id in kr_meta:
                    dy, au = kr_meta[kr_id]
                    if dy:
                        extra_meta['dynasty'] = dy
                    if au:
                        extra_meta['author'] = au

            chunks = []
            if a.max_chars and len(body) > a.max_chars:
                cur, cur_len = [], 0
                for para in body.splitlines():
                    if cur and cur_len + len(para) + 1 > a.max_chars:
                        chunks.append('\n'.join(cur))
                        cur, cur_len = [], 0
                    cur.append(para)
                    cur_len += len(para) + 1
                if cur:
                    chunks.append('\n'.join(cur))
            else:
                chunks = [body]

            for ci, ch in enumerate(chunks):
                rec = {
                    'book': book,
                    'category': cat,
                    'book_path': brel,
                    'file': rel,
                    'chunk': ci,
                    'tier': tier,
                    'pua_count': pua_n if len(chunks) == 1 else len(PUA_RE.findall(ch)),
                    'chars': len(ch),
                }
                if extra_meta:
                    rec.update(extra_meta)
                rec['text'] = ch
                out.write(json.dumps(rec, ensure_ascii=False) + '\n')
                rec_cnt += 1
                char_cnt += len(ch)

    dt = time.time() - t0
    mb = out_path.stat().st_size / (1024 * 1024)
    print(f'[EXPORT OK] records={rec_cnt:,} | chars={char_cnt:,} | enrich={a.enrich} | out={out_path} ({mb:.1f} MB) | {dt:.1f}s')


# ============================================================================
# 子命令 10: sync (调用 dh_sync.py)
# ============================================================================

def cmd_sync(a):
    sync_script = R / 'tools' / 'dh_sync.py'
    cmd = [sys.executable, str(sync_script), '--sources', a.sources]
    if a.fetch_only:
        cmd.append('--fetch-only')
    if a.compile_only:
        cmd.append('--compile-only')
    if a.build_dist:
        cmd.append('--build-dist')
    if a.force:
        cmd.append('--force')
    if a.inspect:
        cmd.append('--inspect')
    rc = subprocess.call(cmd, cwd=R)
    if rc != 0:
        sys.exit(rc)


# ============================================================================
# 子命令 11: stats (数据中心全景统计看板)
# ============================================================================

def cmd_stats(_a):
    print('========================================================================')
    print('  中文古籍数字人文数据中心（guji-md）全景统计看板')
    print('========================================================================')

    dzg = read_csv_rows('殆知阁.csv')
    kr = read_csv_rows('Kanripo.csv')
    tiers = read_csv_rows('质量分级清单.csv')
    dzg_chars = sum(int(r['字数']) for r in dzg if r.get('字数', '').isdigit())
    kr_chars = sum(int(r['字数']) for r in kr if r.get('字数', '').isdigit())
    tier_cnt = collections.Counter(r['等级'] for r in tiers)
    tier_pua = sum(int(r['PUA残码数']) for r in tiers if r.get('PUA残码数', '').isdigit())
    print(f'[1] 古籍全文语料库')
    print(f'    殆知阁（简体精校） : {len(dzg):>7,} 部  |  {dzg_chars:>13,} 汉字  |  残留 PUA: {tier_pua:,}')
    print(f'    Kanripo（繁體底本）: {len(kr):>7,} 部  |  {kr_chars:>13,} 汉字')
    if tier_cnt:
        t_str = '  '.join(f'{k}:{tier_cnt[k]:,}' for k in ('S', 'A', 'B', 'C', 'D') if k in tier_cnt)
        print(f'    质量分级分布       : {t_str}')

    print(f'\n[2] 仓库内置轻量权威知识表（零下载即用）')
    v = load_variants()
    vm = v.get('meta', {})
    print(f'    Unihan 异体关系网  : {vm.get("strict_chars", 0):,} 字 (strict) | 繁简映射 {vm.get("t2s_chars", 0):,} 字')
    dict_p = DATA_DIR / 'char_dict.tsv.gz'
    if dict_p.exists():
        print(f'    Unihan+IDS 古籍字典: {dict_p.stat().st_size / (1024 * 1024):.2f} MB ({dict_p.relative_to(R).as_posix()})')
    reigns_p = DATA_DIR / 'reigns.tsv'
    if reigns_p.exists():
        rcnt = sum(1 for _ in open(reigns_p, encoding='utf-8')) - 1
        print(f'    DILA+CBDB 历代年号 : {rcnt:,} 条 ({reigns_p.relative_to(R).as_posix()})')
    links = read_csv_rows('人物书目关联.csv')
    if links:
        upids = len({r['CBDB_ID'] for r in links})
        print(f'    CBDB 人物书目关联  : {len(links):,} 部书目 ↔ {upids:,} 位独立历史人物 (目录/人物书目关联.csv)')
    gaz = read_csv_rows('地名方志索引.csv')
    if gaz:
        print(f'    CHGIS 地名方志索引 : {len(gaz):,} 部方志/地理典籍 (目录/地名方志索引.csv)')

    print(f'\n[3] 本地高速索引与外部权威库缓存 (.guji_cache/)')
    if DEFAULT_DH_DB.exists():
        conn = sqlite3.connect(str(DEFAULT_DH_DB))
        meta = dict(conn.execute('SELECT key, value FROM meta').fetchall())
        conn.close()
        mb = DEFAULT_DH_DB.stat().st_size / (1024 * 1024)
        print(f'    dh.db (CBDB+CHGIS) : 已就绪 ({mb:.1f} MB, CBDB {meta.get("cbdb_release", "")})')
        print(f'                         人物 {int(meta.get("persons_count", 0)):,} | 字号 {int(meta.get("altnames_count", 0)):,} | 政区 {int(meta.get("places_count", 0)):,} | 亲属 {int(meta.get("kinship_count", 0)):,} | 交游 {int(meta.get("assoc_count", 0)):,}')
    else:
        print('    dh.db (CBDB+CHGIS) : 未构建（运行 python tools/guji.py sync 一键拉取 64.9 万 CBDB 人物库）')
    if DEFAULT_DB.exists():
        mb = DEFAULT_DB.stat().st_size / (1024 * 1024)
        print(f'    fts5.db (全文索引) : 已就绪 ({mb:.1f} MB)')
    else:
        print('    fts5.db (全文索引) : 未构建（运行 python tools/guji.py index 构建毫秒级全文索引）')


def main():
    setup_stdio()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)

    p_find = sub.add_parser('find', help='按书名/作者/朝代/编号查书（支持简繁与异体归一）')
    p_find.add_argument('q')
    p_find.add_argument('--tier', default='', help='按质量等级筛选，如 S,A')
    p_find.add_argument('--dynasty', default='', help='按朝代筛选，如 宋、唐、清')
    p_find.add_argument('-n', '--limit', type=int, default=0, help='最多返回条数')
    p_find.set_defaults(f=cmd_find)

    p_grep = sub.add_parser('grep', help='跨平台全文检索（支持 FTS5 与 --variants Unihan 简繁/异体扩展）')
    p_grep.add_argument('q')
    p_grep.add_argument('-p', default='殆知阁', help='检索目录前缀（默认 殆知阁）')
    p_grep.add_argument('-n', type=int, default=30, help='最多返回条数')
    p_grep.add_argument('--db', default='', help='自定义 FTS5 索引数据库路径')
    p_grep.add_argument('--variants', nargs='?', const='strict', choices=('strict', 'broad'), default='',
                        help='启用 Unihan 简繁/异体自动扩展检索（strict=精准简繁/Z异体，broad=含语义异体）')
    p_grep.add_argument('--no-index', action='store_true', help='跳过 FTS5 索引，直接扫描文件')
    p_grep.add_argument('--pure-python', action='store_true', help='强制使用纯 Python 扫描')
    p_grep.add_argument('--regex', action='store_true', help='将查询词作为正则表达式')
    p_grep.set_defaults(f=cmd_grep)

    p_show = sub.add_parser('show', help='输出整部书正文（自动拼接分卷）')
    p_show.add_argument('path')
    p_show.add_argument('--raw', action='store_true', help='保留 YAML frontmatter')
    p_show.set_defaults(f=cmd_show)

    p_char = sub.add_parser('char', help='查 Unicode Unihan 字典 + CHISE IDS 字形拆解 + 异体网 + 语料用例')
    p_char.add_argument('chars', nargs='+', help='一个或多个汉字或 U+XXXX 码位')
    p_char.add_argument('--corpus', action='store_true', help='同时在语料库中抽检该字用例')
    p_char.add_argument('-p', default='殆知阁', help='语料抽检目录前缀（默认 殆知阁）')
    p_char.add_argument('-n', type=int, default=10, help='语料抽检最多显示条数')
    p_char.set_defaults(f=cmd_char)

    p_era = sub.add_parser('era', help='中国历代年号 ↔ 公元纪年/干支双向换算（支持 --grep 联动查史料）')
    p_era.add_argument('q', help='年号（如 嘉祐三年、乾隆）或公元年（如 1058、公元前140年、-140）')
    p_era.add_argument('--dynasty', default='', help='按朝代筛选（如 宋、唐、清）')
    p_era.add_argument('--grep', action='store_true', help='自动在古籍库中检索该纪年史料')
    p_era.add_argument('-p', default='殆知阁', help='检索目录前缀（默认 殆知阁）')
    p_era.add_argument('-n', type=int, default=20, help='检索最多显示条数')
    p_era.set_defaults(f=cmd_era)

    p_person = sub.add_parser('person', help='查哈佛 CBDB 历史人物传记/字号/历官/亲属交游/本库著述与全别名联检')
    p_person.add_argument('q', help='人名、字号、别称或 CBDB 数字 ID')
    p_person.add_argument('--dynasty', default='', help='按朝代筛选')
    p_person.add_argument('--network', action='store_true', help='显示 CBDB 亲属关系与社会交游网络')
    p_person.add_argument('--grep', action='store_true', help='用规范名 + 字号别称联合检索全库语料')
    p_person.add_argument('-p', default='殆知阁', help='语料联检目录前缀（默认 殆知阁）')
    p_person.add_argument('-n', type=int, default=20, help='语料联检最多显示条数')
    p_person.add_argument('--limit', type=int, default=5, help='同名人物最多显示位数（默认 5）')
    p_person.add_argument('--dh-db', default='', help='自定义 dh.db 路径')
    p_person.set_defaults(f=cmd_person)

    p_place = sub.add_parser('place', help='查 CBDB/CHGIS 历史政区/经纬度/馆藏方志与语料检索')
    p_place.add_argument('q', help='古地名或 CBDB_ADDR_ID')
    p_place.add_argument('--year', type=int, default=None, help='筛选特定公元年存续的政区（如 1200）')
    p_place.add_argument('--grep', action='store_true', help='自动在语料库中检索该古地名')
    p_place.add_argument('-p', default='殆知阁', help='检索目录前缀（默认 殆知阁）')
    p_place.add_argument('-n', type=int, default=20, help='检索最多显示条数')
    p_place.add_argument('--limit', type=int, default=12, help='最多显示政区条数')
    p_place.add_argument('--dh-db', default='', help='自定义 dh.db 路径')
    p_place.set_defaults(f=cmd_place)

    p_idx = sub.add_parser('index', help='构建本地 SQLite FTS5 trigram 毫秒级全文索引')
    p_idx.add_argument('-p', default='殆知阁', help='要索引的目录（默认 殆知阁）')
    p_idx.add_argument('--db', default='', help='输出 SQLite 文件路径（默认 .guji_cache/fts5.db）')
    p_idx.set_defaults(f=cmd_index)

    p_exp = sub.add_parser('export', help='导出 AI 训练 / RAG 就绪的 JSONL 语料（支持 --enrich 注入 CBDB 元数据）')
    p_exp.add_argument('-o', '--out', required=True, help='输出 JSONL 文件路径')
    p_exp.add_argument('-p', default='殆知阁', help='导出目录（默认 殆知阁）')
    p_exp.add_argument('--tier', default='', help='按质量等级筛选，如 S,A')
    p_exp.add_argument('--enrich', action='store_true', help='注入朝代/作者/CBDB_ID/生卒年/籍贯等数字人文元数据')
    p_exp.add_argument('--normalize-variants', action='store_true', help='安全归一非专名繁体/异体字')
    p_exp.add_argument('--mask-pua', action='store_true', help='将残留私用区字符替换为 〓')
    p_exp.add_argument('--strip-notes', action='store_true', help='去除正文中 [1]/（1） 注号')
    p_exp.add_argument('--max-chars', type=int, default=0, help='按最大字数自动切分 RAG 块（0=整卷不切）')
    p_exp.set_defaults(f=cmd_export)

    p_sync = sub.add_parser('sync', help='同步外部开源数据库（Unihan / IDS / DILA / Harvard CBDB）')
    p_sync.add_argument('--sources', default='unihan,ids,dila,cbdb', help='数据源列表')
    p_sync.add_argument('--fetch-only', action='store_true', help='仅下载原始数据包')
    p_sync.add_argument('--compile-only', action='store_true', help='仅离线编译')
    p_sync.add_argument('--build-dist', action='store_true', help='同时重建仓库内置轻量表')
    p_sync.add_argument('--force', action='store_true', help='强制重新下载')
    p_sync.add_argument('--inspect', action='store_true', help='查看缓存状态')
    p_sync.set_defaults(f=cmd_sync)

    p_stats = sub.add_parser('stats', help='查看数字人文数据中心全景统计看板')
    p_stats.set_defaults(f=cmd_stats)

    args = parser.parse_args()
    try:
        args.f(args)
    except BrokenPipeError:
        sys.stderr.close()


if __name__ == '__main__':
    main()
