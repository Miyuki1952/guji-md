#!/usr/bin/env python3
"""中文古籍数字人文数据中心 CLI（仅 Python 标准库，跨平台支持 Windows / macOS / Linux）。

整合 15 亿字精校古籍全文库（殆知阁 × 京大 Kanripo）与十大开源权威汉学数据库：
  Unihan + CHISE IDS + 《说文解字》 + 《大宋重修广韵》(CC0) + 《四库全书总目提要》
  + 哈佛 CBDB(人物/职官/科举/网络) + 法鼓 DILA(佛学人物/地名/经录/年号)
  + 哈佛-复旦 CHGIS TGAZ(8.2万历史政区) + CC-CEDICT(12.5万汉英词典) + 历代度量衡表

核心命令:
  python tools/guji.py stats                             查看数字人文数据中心全景统计看板
  python tools/guji.py find 论语 [--dynasty 宋]          按书名/作者/朝代/编号查书（简繁异体归一，附质量分级与权威ID）
  python tools/guji.py book 资治通鉴 [--full]            查典籍全景卡片（馆藏路径/分级 + CBDB/DILA著者 + 《四库提要》）
  python tools/guji.py grep 苏轼 --variants              跨平台全文检索（FTS5 毫秒索引 + Unihan 简繁/异体扩展）
  python tools/guji.py show 殆知阁/儒藏/四书/论语.md     输出整部书正文（CRLF 兼容，自动拼接分卷）
  python tools/guji.py char 疏 襜 U+23A81 [--corpus]     五维字书字典（Unihan + IDS + 《说文》 + 《广韵》 + 语料用例）
  python tools/guji.py rhyme 东 / 魚                     查《大宋重修广韵》中古音韵地位、反切、小韵同音字与同韵目字
  python tools/guji.py era 嘉祐三年 / 1058 [--grep]      历代帝王年号 ↔ 公元纪年/干支双向换算，联动查史料
  python tools/guji.py person 苏轼 / 玄奘 [--network]    双库查哈佛 CBDB（64.9万）+ DILA 佛学人物（5.2万），支持全别名联检
  python tools/guji.py office 翰林学士 [--grep]          查 CBDB 3.4 万历代职官（含 Hucker 英译）与历任名臣
  python tools/guji.py place 临安 / 五台山 [--year 1200] 三库查 CHGIS TGAZ（8.2万）+ DILA 圣地寺庙（5.9万）+ CBDB + 方志
  python tools/guji.py unit 10 汉尺 / 尺                 中国历代度量衡（先秦至清 12 朝）↔ 现代公制换算
  python tools/guji.py dict 格物致知 [--grep]            多源古今词典检索（CC-CEDICT + CBDB职官 + 说文/广韵 + DILA）
  python tools/guji.py index [-p 殆知阁]                 构建本地 SQLite FTS5 trigram 毫秒级全文索引
  python tools/guji.py export -o out.jsonl --enrich      导出 AI/RAG 语料（自动注入 CBDB/DILA 富元数据）
  python tools/guji.py sync                              一键同步外部开源数据库构建 .guji_cache/dh.db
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
PAGE_COMMENT_RE = re.compile(r'<!--.*?-->')
PUA_RE = re.compile(r'[\uE000-\uF8FF]')
DIGIT_MD_RE = re.compile(r'^\d+\.md$')
PARENS_RE = re.compile(r'[\(（\[【][^\)）\]】]*[\)）\]】]')
KANRIPO_INC_STATES = {'仅此库', '殆知阁本为部分', '同题异本'}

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


def norm_title(s: str) -> str:
    s = norm_str(s)
    s = PARENS_RE.sub('', s)
    return re.sub(r'[\s·・\-—_：:《》「」『』、，。\.]+', '', s)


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
    return {r['路径']: r for r in read_csv_rows('质量分级清单.csv') if r.get('路径')}


def load_link_maps():
    by_dzg, by_kr = {}, {}
    for r in read_csv_rows('人物书目关联.csv'):
        dp, kp = r.get('殆知阁路径', ''), r.get('Kanripo编号', '')
        if dp and dp not in by_dzg:
            by_dzg[dp] = r
        if kp and kp not in by_kr:
            by_kr[kp] = r
    return by_dzg, by_kr


def load_buddhist_link_maps():
    by_dzg, by_kr = {}, {}
    for r in read_csv_rows('佛典书目关联.csv'):
        dp, kp = r.get('殆知阁路径', ''), r.get('Kanripo编号', '')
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
    astro = year if year > 0 else year + 1
    idx = (astro - 4) % 60
    return STEMS[idx % 10] + BRANCHES[idx % 12]


def fmt_year(year) -> str:
    if year is None or year == '':
        return '?'
    y = int(year)
    if y == 9999:
        return '今'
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


def _has_table(conn, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


# ============================================================================
# 1. find
# ============================================================================

def cmd_find(a):
    q = norm_str(a.q)
    dy_filter = norm_str(a.dynasty) if getattr(a, 'dynasty', '') else ''
    allow_tiers = set(t.strip().upper() for t in a.tier.split(',') if t.strip()) if a.tier else None
    tier_map = load_tier_map()
    cbdb_dzg, _ = load_link_maps()
    bud_dzg, _ = load_buddhist_link_maps()
    ids = set()
    shown = 0

    for r in read_csv_rows('殆知阁.csv'):
        clink = cbdb_dzg.get(r['路径'])
        blink = bud_dzg.get(r['路径'])
        dy = (clink['朝代'] if clink else '') or (blink['朝代'] if blink else '')
        auth = (clink['CBDB规范名'] if clink else '') or (blink['DILA规范名'] if blink else '')
        hit = (
            q in norm_str(r['书名'])
            or (clink and (q in norm_str(clink['CBDB规范名']) or q in norm_str(clink.get('目录作者', ''))))
            or (blink and (q in norm_str(blink['DILA规范名']) or q in norm_str(blink.get('大藏经编号', ''))))
        )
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
        if clink:
            auth_tag = f'{dy}·{auth}(CBDB:{clink["CBDB_ID"]})'
        elif blink:
            cid_s = f'/{blink["大藏经编号"]}' if blink.get('大藏经编号') else ''
            auth_tag = f'{dy}·{auth}(DILA:{blink["DILA人物ID"]}{cid_s})'
        else:
            auth_tag = '-'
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
# 2. book (典籍全景卡片：馆藏分级 + CBDB/DILA著者 + 《四库全书总目提要》)
# ============================================================================

def cmd_book(a):
    q_raw = a.q.strip()
    qn = norm_title(q_raw)
    tier_map = load_tier_map()
    cbdb_dzg, cbdb_kr = load_link_maps()
    bud_dzg, bud_kr = load_buddhist_link_maps()

    # 1. 查找馆藏殆知阁书目
    dzg_hits = []
    for r in read_csv_rows('殆知阁.csv'):
        tn = norm_title(r['书名'])
        if tn == qn or qn in tn:
            dzg_hits.append((0 if tn == qn else 1, len(tn), r))
    dzg_hits.sort(key=lambda x: (x[0], x[1]))

    # 2. 查找《四库全书总目提要》
    sk_hits = []
    sk_path = DATA_DIR / 'siku_tiyao.tsv.gz'
    if sk_path.exists():
        with gzip.open(sk_path, 'rt', encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split('\t')
            for line in f:
                cols = line.rstrip('\n').split('\t')
                if len(cols) < 7:
                    continue
                tn = cols[2]
                if tn == qn or (len(qn) >= 2 and qn in tn):
                    sk_hits.append((0 if tn == qn else 1, len(tn), dict(zip(hdr, cols))))
    sk_hits.sort(key=lambda x: (x[0], x[1]))

    if not dzg_hits and not sk_hits:
        print(f'未检得典籍「{q_raw}」。')
        return

    if dzg_hits:
        print(f'=== 馆藏典籍命中（共 {len(dzg_hits)} 部，显示前 {min(a.limit, len(dzg_hits))} 部）===')
        for _, _, r in dzg_hits[:a.limit]:
            dp = r['路径']
            kr = r.get('Kanripo主对应', '')
            ti = tier_map.get(dp, {})
            tier = ti.get('等级', '-')
            pua = ti.get('PUA残码数', '-')
            corr = ti.get('审定订正数', '-')
            print(f"\n  《{r['书名']}》  [{tier}级]  {r['分类']}  |  {int(r['字数']):,} 字  |  PUA:{pua}  审定订正:{corr}")
            print(f'    路径     : {dp}' + (f'  |  Kanripo: {kr} ({r["对照状态"]})' if kr else ''))
            cl = cbdb_dzg.get(dp) or (cbdb_kr.get(kr) if kr else None)
            bl = bud_dzg.get(dp) or (bud_kr.get(kr) if kr else None)
            if cl:
                print(f"    CBDB著者 : {cl['朝代']}·{cl['CBDB规范名']} [CBDB #{cl['CBDB_ID']}] ({fmt_year(cl['生年'])}–{fmt_year(cl['卒年'])}, {cl['籍贯'] or '籍贯未详'})")
            if bl:
                cid_s = f" [{bl['大藏经编号']}]" if bl.get('大藏经编号') else ''
                print(f"    DILA佛典 : {bl['朝代']}·{bl['DILA规范名']} [DILA {bl['DILA人物ID']}]{cid_s}  题署:{bl['题署'] or '-'}")

    if sk_hits:
        print(f'\n=== 《钦定四库全书总目提要》（命中 {len(sk_hits)} 条，显示前 {min(a.limit, len(sk_hits))} 条）===')
        for _, _, sk in sk_hits[:a.limit]:
            print(f"\n  [{sk['cat']}] 《{sk['title']}》 {sk['vols']}")
            if sk['dzg_path'] or sk['kr_id']:
                print(f"    对应馆藏 : {sk['dzg_path'] or sk['kr_id']}")
            abs_txt = sk['abstract']
            if not a.full and len(abs_txt) > 550:
                print(f'    提要节录 : {abs_txt[:550]}…（加 --full 查看全文，共 {len(abs_txt)} 字）')
            else:
                print(f'    提要全文 : {abs_txt}')


# ============================================================================
# 3. grep (FTS5 + --variants 简繁/异体扩展检索)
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
            display_line = PAGE_COMMENT_RE.sub('', raw_text)
            for m in rx.finditer(display_line):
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


def run_corpus_grep(query, subpath='', limit=30, db='', no_index=False, pure_python=False, regex=False, variants=''):
    db_path = pathlib.Path(db) if db else DEFAULT_DB

    if regex:
        pat = query
        fts_queries = None
    elif variants:
        q_clean = NOTE_RE.sub('', query)
        pat = build_variant_regex(q_clean, mode=variants, allow_notes=True)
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

    scan_path = subpath if subpath else '殆知阁'
    if not pure_python and _grep_rg(scan_path, limit, pat, rx):
        return
    _grep_python(scan_path, limit, rx)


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
# 4. show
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
# 5. char (五维字书字典：Unihan + CHISE IDS + 《说文解字》 + 《广韵》 + 语料用例)
# ============================================================================

def _parse_char_args(items):
    out = []
    for tok in items:
        tok = tok.strip()
        if not tok:
            continue
        if re.fullmatch(r'U\+[0-9A-Fa-f]{4,6}', tok, re.I):
            out.append(chr(int(tok[2:], 16)))
        else:
            for ch in tok:
                if not ch.isspace() and ch not in out:
                    out.append(ch)
    return out


def _lookup_shuowen(chars_set):
    res = collections.defaultdict(list)
    p = DATA_DIR / 'shuowen.tsv.gz'
    if not p.exists():
        return res
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        hdr = f.readline().rstrip('\n').split('\t')
        for line in f:
            cols = line.rstrip('\n').split('\t')
            if len(cols) >= 7 and (cols[0] in chars_set or cols[1] in chars_set):
                rec = dict(zip(hdr, cols))
                for k in (cols[0], cols[1]):
                    if k in chars_set and rec not in res[k]:
                        res[k].append(rec)
    return res


def _lookup_guangyun(chars_set):
    res = collections.defaultdict(list)
    p = DATA_DIR / 'guangyun.tsv.gz'
    if not p.exists():
        return res
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        hdr = f.readline().rstrip('\n').split('\t')
        for line in f:
            cols = line.rstrip('\n').split('\t')
            if len(cols) >= 7 and (cols[0] in chars_set or cols[1] in chars_set):
                rec = dict(zip(hdr, cols))
                for k in (cols[0], cols[1]):
                    if k in chars_set and rec not in res[k]:
                        res[k].append(rec)
    return res


def cmd_char(a):
    targets = _parse_char_args(a.chars)
    if not targets:
        sys.exit('请提供至少一个汉字或 Unicode 码位（如：guji.py char 疏 襜 U+23A81）')

    dict_path = DATA_DIR / 'char_dict.tsv.gz'
    if not dict_path.exists():
        sys.exit(f'未找到内置字表 {dict_path}，请先运行 python tools/guji.py sync --build-dist')

    # 同时纳入简繁等价字去查《说文》与《广韵》（原书为繁体字头）
    wanted_exact = set(targets)
    wanted_expanded = set(targets)
    for ch in targets:
        for v in get_char_variants(ch, 'strict'):
            wanted_expanded.add(v)

    found = {}
    with gzip.open(dict_path, 'rt', encoding='utf-8') as f:
        header = f.readline().rstrip('\n').split('\t')
        for line in f:
            if not line or line[0] not in wanted_exact:
                continue
            cols = line.rstrip('\n').split('\t')
            if len(cols) >= len(header):
                found[cols[0]] = dict(zip(header, cols))
                if len(found) == len(wanted_exact):
                    break

    sw_map = _lookup_shuowen(wanted_expanded)
    gy_map = _lookup_guangyun(wanted_expanded)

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

        # 《说文解字》原书说解
        sw_hits = sw_map.get(ch, [])
        if not sw_hits:
            for v in sv:
                if sw_map.get(v):
                    sw_hits = sw_map[v]
                    break
        for sw in sw_hits[:2]:
            fq_s = f' [{sw["fanqie"]}]' if sw['fanqie'] else ''
            print(f'  《说文》 : {sw["char"]}（{sw["radical"]}#{sw["id"]}）{sw["gloss"]}{fq_s}')

        # 《大宋重修广韵》中古音韵与古注
        gy_hits = gy_map.get(ch, [])
        if not gy_hits:
            for v in sv:
                if gy_map.get(v):
                    gy_hits = gy_map[v]
                    break
        for gy in gy_hits[:3]:
            fq_s = (gy['fanqie'] + '切') if gy['fanqie'] else '-'
            gl_s = gy['gloss'][:110] + ('…' if len(gy['gloss']) > 110 else '')
            print(f'  《广韵》 : {gy["char"]} [{gy["pos"]} · {gy["yunmu"]}韵 · {fq_s}] {gl_s}')
        if len(gy_hits) > 3:
            print(f'             …另有 {len(gy_hits)-3} 个《广韵》音项（用 guji.py rhyme {ch} 查全表）')

        if a.corpus:
            print(f'  --- 语料用例（目录: {a.p}，最多 {a.n} 条）---')
            run_corpus_grep(ch, subpath=a.p, limit=a.n, no_index=True)


# ============================================================================
# 6. rhyme (《大宋重修广韵》中古音韵、小韵同音字与韵部检索)
# ============================================================================

def cmd_rhyme(a):
    p = DATA_DIR / 'guangyun.tsv.gz'
    if not p.exists():
        sys.exit(f'未找到《广韵》表 {p}，请先运行 python tools/guji.py sync --build-dist')
    q = a.q.strip()
    qn = norm_str(q)

    rows = []
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        hdr = f.readline().rstrip('\n').split('\t')
        for line in f:
            cols = line.rstrip('\n').split('\t')
            if len(cols) >= 7:
                rows.append(cols)

    # 先按单字查（支持简繁自动对应）
    if len(q) == 1:
        cands = set(get_char_variants(q, 'strict'))
        hits = [r for r in rows if r[0] in cands or r[1] == qn]
        if not hits:
            print(f'《广韵》中未检得字「{q}」。')
            return
        by_xy = collections.defaultdict(list)
        by_ym = collections.defaultdict(list)
        for r in rows:
            by_xy[r[2]].append(r[0])
            by_ym[r[3]].append(r[0])

        print(f'=== 《大宋重修广韵》「{q}」（共 {len(hits)} 个音项）===')
        for ch, ch_s, xy, ym, pos, fq, gloss in hits:
            homos = ''.join(dict.fromkeys(by_xy[xy]))
            fq_s = (fq + '切') if fq else '-'
            print(f'\n  字头:{ch}  |  音韵地位:{pos}  |  韵目:{ym}  |  反切:{fq_s}  |  小韵#{xy}')
            print(f'  古注   : {gloss[:220]}' + ('…' if len(gloss) > 220 else ''))
            print(f'  同音字 : ({len(homos)}字) {homos[:60]}' + ('…' if len(homos) > 60 else ''))
            if a.same_rhyme:
                rm_chars = ''.join(dict.fromkeys(by_ym[ym]))
                print(f'  同韵目 : ({ym}韵共{len(rm_chars)}字) {rm_chars[:80]}…')
        return

    # 按韵目/音韵地位关键词查询（如 "東平"、"魚"、"端一東"）
    hits = [r for r in rows if q in r[3] or q in r[4] or qn in norm_str(r[3]) or qn in norm_str(r[4])]
    if not hits:
        print(f'《广韵》中未检得韵部/地位「{q}」。')
        return
    by_xy = collections.OrderedDict()
    for ch, _, xy, ym, pos, fq, _ in hits:
        by_xy.setdefault((xy, ym, pos, fq), []).append(ch)
    print(f'=== 《广韵》韵部/音韵地位「{q}」（共 {len(by_xy)} 个小韵，{len(hits)} 字）===')
    for (xy, ym, pos, fq), chars in list(by_xy.items())[:a.limit]:
        fq_s = (fq + '切') if fq else '-'
        print(f'  小韵#{xy:<5s} [{ym}韵 · {pos} · {fq_s}] ({len(chars)}字) {"".join(chars[:30])}')


# ============================================================================
# 7. era (历代年号 ↔ 公元纪年/干支双向换算)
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

    q_clean = re.sub(r'\s+', '', raw_q)
    m_era = re.match(r'^([\u4e00-\u9fff]{2,4}?)(?:(元|[一二三四五六七八九十廿卅〇零\d]{1,3})年?)?$', q_clean)
    if not m_era:
        sys.exit(f'无法解析纪年查询：{raw_q}（示例：嘉祐三年、康熙、1058、公元前140年）')

    era_part = m_era.group(1)
    yr_part = m_era.group(2)
    yr_num = parse_cn_num(yr_part) if yr_part else None
    era_norm = norm_str(era_part)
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
# 8. person (双库引擎：Harvard CBDB 64.9万 + DILA 佛学人物 5.2万)
# ============================================================================

def _person_offline_csv(a):
    q = a.q.strip()
    q_norm = norm_str(q)
    dy_filter = norm_str(a.dynasty) if a.dynasty else ''
    tier_ord = {'S': 0, 'A': 1, 'B': 2, 'C': 3, 'D': 4, '-': 5}
    any_hit = False

    # 1. CBDB 人物书目关联.csv
    cbdb_rows = read_csv_rows('人物书目关联.csv')
    by_pid = collections.defaultdict(list)
    for r in cbdb_rows:
        hit = (q.isdigit() and r['CBDB_ID'] == q) or (
            not q.isdigit() and (q_norm == norm_str(r['CBDB规范名']) or q_norm == norm_str(r['目录作者']) or q_norm in norm_str(r['别称字号']))
        )
        if not hit:
            continue
        if dy_filter and dy_filter not in norm_str(r['朝代']):
            continue
        by_pid[r['CBDB_ID']].append(r)

    # 2. DILA 佛典书目关联.csv
    bud_rows = read_csv_rows('佛典书目关联.csv')
    by_did = collections.defaultdict(list)
    for r in bud_rows:
        hit = (q.upper() == r['DILA人物ID'].upper()) or (q_norm == norm_str(r['DILA规范名']) or q == r['DILA规范名'])
        if not hit:
            continue
        if dy_filter and dy_filter not in norm_str(r['朝代']):
            continue
        by_did[r['DILA人物ID']].append(r)

    if not by_pid and not by_did:
        print(f'内置关联表中未检得「{q}」（提示：运行 python tools/guji.py sync 可解锁全部 64.9 万 CBDB + 5.2 万 DILA 人物全库）。')
        return

    print('[离线轻量模式；运行 python tools/guji.py sync 可解锁 64.9 万 CBDB + 5.2 万 DILA 完整传记与社会网络]')
    for pid, books in list(by_pid.items())[:a.limit]:
        any_hit = True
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
            print(f"    [{b['质量等级']}] {b['书名']}\t{b['殆知阁路径'] or b['Kanripo编号']}")

    for did, books in list(by_did.items())[:a.limit]:
        any_hit = True
        b0 = books[0]
        print(f"\n=== {b0['DILA规范名']}  [DILA {did}]  ({b0['朝代']}，{fmt_year(b0['生年'])}–{fmt_year(b0['卒年'])}) ===")
        print(f"  DILA链接 : {b0['DILA链接']}")
        books.sort(key=lambda x: (tier_ord.get(x['质量等级'], 9), x['书名']))
        print(f'  佛藏译著 : 共 {len(books)} 部')
        for b in books[:15]:
            cid_s = f"({b['大藏经编号']}) " if b['大藏经编号'] else ''
            print(f"    [{b['质量等级']}] {cid_s}{b['书名']}\t{b['殆知阁路径'] or b['Kanripo编号']}")
    _ = any_hit


def cmd_person(a):
    dh_path = pathlib.Path(a.dh_db) if a.dh_db else DEFAULT_DH_DB
    if not dh_path.exists():
        _person_offline_csv(a)
        return

    q = a.q.strip()
    q_norm = norm_str(q)
    dy_filter = norm_str(a.dynasty) if a.dynasty else ''
    tier_ord = {'S': 0, 'A': 1, 'B': 2, 'C': 3, 'D': 4, '-': 5}
    conn = sqlite3.connect(str(dh_path))
    found_any = False

    try:
        # ------------------------------------------------------------------
        # A. 哈佛 CBDB 64.9 万世俗历史人物库
        # ------------------------------------------------------------------
        is_dila_id = bool(re.fullmatch(r'A\d{5,7}', q, re.I))
        cbdb_pids = []
        if not is_dila_id:
            if q.isdigit():
                row = conn.execute('SELECT person_id FROM persons WHERE person_id = ?', (int(q),)).fetchone()
                if row:
                    cbdb_pids = [row[0]]
            else:
                for r in conn.execute('SELECT person_id FROM persons WHERE name_simp = ? OR name_trad = ?', (q_norm, q)):
                    cbdb_pids.append(r[0])
                for r in conn.execute('SELECT DISTINCT person_id FROM altnames WHERE alt_simp = ? OR alt_trad = ?', (q_norm, q)):
                    if r[0] not in cbdb_pids:
                        cbdb_pids.append(r[0])
                if not cbdb_pids and len(q_norm) >= 2:
                    for r in conn.execute('SELECT DISTINCT person_id FROM altnames WHERE alt_simp LIKE ? LIMIT 50', (q_norm + '%',)):
                        if r[0] not in cbdb_pids:
                            cbdb_pids.append(r[0])

        has_entries = _has_table(conn, 'entries')
        ranked = []
        for pid in cbdb_pids[:100]:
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

        if ranked:
            found_any = True
            if len(ranked) > a.limit:
                print(f'[CBDB] 共检得 {len(ranked)} 位历史人物，按关联度显示前 {a.limit} 位（--limit 调整，--dynasty 限朝代）：')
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

                if has_entries:
                    ents = conn.execute('SELECT year, entry_chn, exam_rank FROM entries WHERE person_id = ? LIMIT 8', (pid,)).fetchall()
                    if ents:
                        e_fmt = []
                        for ey, ec, rk in ents:
                            seg = f'{fmt_year(ey)}年 {ec}' if ey else ec
                            if rk:
                                seg += f'({rk})'
                            if seg not in e_fmt:
                                e_fmt.append(seg)
                        print('  科举入仕 : ' + '；'.join(e_fmt[:6]))

                offs = conn.execute('SELECT DISTINCT office_trad FROM offices WHERE person_id = ? LIMIT 15', (pid,)).fetchall()
                if offs:
                    print('  主要历官 : ' + '、'.join(r[0] for r in offs[:10]))

                c_books = conn.execute('SELECT tier, title, dzg_path, kr_id FROM corpus_links WHERE cbdb_id = ?', (pid,)).fetchall()
                if c_books:
                    c_books.sort(key=lambda x: (tier_ord.get(x[0], 9), x[1]))
                    print(f'  馆藏著述 : 共 {len(c_books)} 部（可直接 guji.py show 阅读）')
                    for tier, title, dp, kp in c_books[:12]:
                        print(f'    [{tier}] {title}\t{dp or kp}')
                    if len(c_books) > 12:
                        print(f'    …其余 {len(c_books) - 12} 部省略')

                cbdb_texts = conn.execute('SELECT DISTINCT title_trad, role FROM person_texts WHERE person_id = ? LIMIT 12', (pid,)).fetchall()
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
                    terms = [n_trad]
                    for at, tp in alts:
                        if tp in ('字', '室名、別號', '别名、曾用名', '法號', '道號') and 2 <= len(at) <= 4:
                            if norm_str(at) not in [norm_str(x) for x in terms]:
                                terms.append(at)
                            if len(at) == 4 and at.endswith(('居士', '先生', '道人', '散人', '山人', '老人')):
                                short_at = at[:2]
                                if norm_str(short_at) not in [norm_str(x) for x in terms]:
                                    terms.append(short_at)
                        if len(terms) >= 6:
                            break
                    pat = '|'.join(build_variant_regex(t, mode='strict', allow_notes=False) for t in terms)
                    print(f'  --- 全别名语料联检（{" | ".join(terms)}，目录: {a.p}）---')
                    run_corpus_grep(pat, subpath=a.p, limit=a.n, regex=True)

        # ------------------------------------------------------------------
        # B. 法鼓文理学院 DILA 佛学人物规范库（52,311 位高僧/译师/祖师）
        # ------------------------------------------------------------------
        if not q.isdigit() and _has_table(conn, 'dila_persons'):
            dila_ids = []
            if is_dila_id:
                row = conn.execute('SELECT dila_id FROM dila_persons WHERE dila_id = ?', (q.upper(),)).fetchone()
                if row:
                    dila_ids = [row[0]]
            else:
                for r in conn.execute('SELECT dila_id FROM dila_persons WHERE name_simp = ? OR name_trad = ?', (q_norm, q)):
                    dila_ids.append(r[0])
                for r in conn.execute('SELECT DISTINCT dila_id FROM dila_person_alts WHERE alt_simp = ? OR alt_trad = ?', (q_norm, q)):
                    if r[0] not in dila_ids:
                        dila_ids.append(r[0])
                if not dila_ids and len(q_norm) >= 2:
                    for r in conn.execute('SELECT DISTINCT dila_id FROM dila_person_alts WHERE alt_simp LIKE ? LIMIT 30', (q_norm + '%',)):
                        if r[0] not in dila_ids:
                            dila_ids.append(r[0])

            d_ranked = []
            for did in dila_ids[:60]:
                dp = conn.execute(
                    'SELECT dila_id, name_trad, name_simp, dynasty, birth_year, death_year, origin, is_monk, concise, works, altnames '
                    'FROM dila_persons WHERE dila_id = ?', (did,)
                ).fetchone()
                if not dp:
                    continue
                if dy_filter and dy_filter not in norm_str(dp[3] or ''):
                    continue
                b_cnt = conn.execute('SELECT COUNT(*) FROM buddhist_links WHERE dila_person_id = ?', (did,)).fetchone()[0]
                exact_n = 1 if (dp[2] == q_norm or dp[1] == q) else 0
                has_bio = 1 if dp[8] else 0
                d_ranked.append(((b_cnt > 0, exact_n, b_cnt * 10 + has_bio * 3, dp[4] is not None), dp))
            d_ranked.sort(key=lambda x: x[0], reverse=True)

            if d_ranked:
                found_any = True
                show_n = a.limit if not ranked else min(2, a.limit)
                for _, dp in d_ranked[:show_n]:
                    did, nt, ns, dy, by, dy_yr, orig, is_monk, concise, works, alts_s = dp
                    life = f'{fmt_year(by)}–{fmt_year(dy_yr)}' if (by or dy_yr) else '生卒未详'
                    monk_tag = ' · 僧伽' if is_monk else ''
                    print(f'\n=== {nt}  [DILA 佛学人物 {did}]  {dy or "朝代未详"} · {life}{monk_tag} ===')
                    if orig:
                        print(f'  籍贯/出身: {orig}')
                    print(f'  DILA链接 : https://authority.dila.edu.tw/person/?fromInner={did}')
                    if alts_s:
                        print(f'  别名尊号 : {alts_s}')
                    if concise:
                        print(f'  小传     : {concise[:360]}' + ('…' if len(concise) > 360 else ''))
                    b_books = conn.execute(
                        'SELECT tier, canon_id, title, dzg_path, kr_id FROM buddhist_links WHERE dila_person_id = ?', (did,)
                    ).fetchall()
                    if b_books:
                        b_books.sort(key=lambda x: (tier_ord.get(x[0], 9), x[1] or 'Z', x[2]))
                        print(f'  佛藏译著 : 共 {len(b_books)} 部（可直接 guji.py show 阅读）')
                        for tier, cid, title, dzp, krp in b_books[:12]:
                            c_lbl = f'({cid}) ' if cid else ''
                            print(f'    [{tier}] {c_lbl}{title}\t{dzp or krp}')
                        if len(b_books) > 12:
                            print(f'    …其余 {len(b_books) - 12} 部省略')
                    elif works:
                        print(f'  大藏经录 : {works[:260]}')

                    if a.grep and not ranked:
                        terms = [nt]
                        for an in alts_s.split('；'):
                            an = an.strip()
                            if 2 <= len(an) <= 4 and re.fullmatch(r'[\u4e00-\u9fff]+', an) and norm_str(an) not in [norm_str(x) for x in terms]:
                                terms.append(an)
                            if len(terms) >= 5:
                                break
                        pat = '|'.join(build_variant_regex(t, mode='strict', allow_notes=False) for t in terms)
                        print(f'  --- 全别名语料联检（{" | ".join(terms)}，目录: {a.p}）---')
                        run_corpus_grep(pat, subpath=a.p, limit=a.n, regex=True)

        if not found_any:
            print(f'在 CBDB（64.9万）与 DILA 佛学人物（5.2万）库中均未检得「{q}」。')
    finally:
        conn.close()


# ============================================================================
# 9. office (CBDB 3.4 万历代职官辞典含 Hucker 英译 + 历任名臣)
# ============================================================================

def cmd_office(a):
    dh_path = pathlib.Path(a.dh_db) if a.dh_db else DEFAULT_DH_DB
    if not dh_path.exists():
        sys.exit('未构建本地 dh.db，请先运行 python tools/guji.py sync 解锁 CBDB 3.4 万历代职官辞典。')
    q = a.q.strip()
    q_norm = norm_str(q)
    dy_filter = norm_str(a.dynasty) if a.dynasty else ''

    conn = sqlite3.connect(str(dh_path))
    try:
        if not _has_table(conn, 'office_codes'):
            sys.exit('本地 dh.db 缺少 office_codes 表，请运行 python tools/guji.py sync --compile-only 升级索引。')
        rows = conn.execute(
            'SELECT office_id, dynasty, office_trad, office_simp, pinyin, alt_names, trans_eng '
            'FROM office_codes WHERE office_simp = ? OR office_trad = ? OR office_simp LIKE ? '
            'ORDER BY (office_simp = ?) DESC, (trans_eng != "") DESC, office_id ASC LIMIT 40',
            (q_norm, q, f'%{q_norm}%', q_norm)
        ).fetchall()
        if dy_filter:
            rows = [r for r in rows if dy_filter in norm_str(r[1] or '')]
        if not rows:
            print(f'CBDB 历代职官库中未检得「{q}」。')
            return

        print(f'=== 历代职官「{q}」（CBDB / Hucker 命中 {len(rows)} 条，显示前 {min(a.limit, len(rows))} 条）===')
        for oid, dy, ot, os_, py, alts, trans in rows[:a.limit]:
            print(f'\n  [#{oid}] {dy or "-"} · {ot} ({py or "-"})')
            if trans:
                print(f'    英译(Hucker): {trans}')
            if alts:
                print(f'    别称简称    : {alts}')
            # 查 CBDB 中担任过此官职且在古籍库有传世著述或高记录的代表人物
            holders = conn.execute(
                'SELECT DISTINCT p.person_id, p.name_trad, p.dynasty, p.birth_year, p.death_year, o.first_year '
                'FROM offices o JOIN persons p ON o.person_id = p.person_id '
                'WHERE o.office_trad = ? AND (? = "" OR p.dynasty = ?) '
                'ORDER BY (SELECT COUNT(*) FROM corpus_links c WHERE c.cbdb_id = p.person_id) DESC, p.person_id ASC LIMIT 8',
                (ot, dy or '', dy or '')
            ).fetchall()
            if holders:
                h_str = '；'.join(f'{h[1]}(#{h[0]}, {fmt_year(h[5]) if h[5] else fmt_year(h[3]) + "–" + fmt_year(h[4])})' for h in holders[:6])
                print(f'    历任代表人物: {h_str}')

        if a.grep:
            print(f'\n--- 语料史料检索：{q}（自动异体扩展，目录: {a.p}）---')
            run_corpus_grep(q, subpath=a.p, limit=a.n, variants='strict')
    finally:
        conn.close()


# ============================================================================
# 10. place (三库融合：CHGIS TGAZ 8.2万 + DILA 圣地古寺 5.9万 + CBDB 3万 + 方志)
# ============================================================================

def cmd_place(a):
    q = a.q.strip()
    q_norm = norm_str(q)
    dh_path = pathlib.Path(a.dh_db) if a.dh_db else DEFAULT_DH_DB

    if dh_path.exists():
        conn = sqlite3.connect(str(dh_path))
        try:
            any_hit = False
            # 1. CHGIS TGAZ 8.2 万历史政区（最全时空切片 + 今地对应 + 沿革注记）
            if _has_table(conn, 'tgaz_places') and not q.isdigit():
                trows = conn.execute(
                    'SELECT sys_id, name_trad, transcription, beg_yr, end_yr, ftype, parent_name, present_loc, lon, lat, data_src, note '
                    'FROM tgaz_places WHERE name_simp = ? OR name_trad = ? OR name_simp LIKE ? '
                    'ORDER BY (name_simp = ?) DESC, beg_yr ASC LIMIT 40',
                    (q_norm, q, q_norm + '%', q_norm)
                ).fetchall()
                if a.year is not None:
                    trows = [r for r in trows if (r[3] is None or r[3] <= a.year) and (r[4] is None or r[4] >= a.year)]
                if trows:
                    any_hit = True
                    print(f'=== CHGIS TGAZ 历史政区「{q}」（命中 {len(trows)} 条，显示前 {min(a.limit, len(trows))} 条）===')
                    for sid, nt, tr, by, ey, ft, par, ploc, lon, lat, dsrc, note in trows[:a.limit]:
                        span = f'{fmt_year(by)}..{fmt_year(ey)}'
                        coord = f'{lon:.4f}E, {lat:.4f}N' if (lon is not None and lat is not None and (lon != 0 or lat != 0)) else '无坐标'
                        par_s = f' 隶属:{par}' if par else ''
                        pl_s = f' 今地:{ploc}' if ploc else ''
                        print(f'  [{sid}] {nt} ({ft or "-"}) {span}{par_s}{pl_s} [{coord}]')
                        if note:
                            print(f'      沿革注: {note[:140]}' + ('…' if len(note) > 140 else ''))

            # 2. DILA 佛学圣地 / 寺院 / 名山 / 西域古国（5.9 万条）
            if _has_table(conn, 'dila_places') and not q.isdigit():
                drows = conn.execute(
                    'SELECT place_id, name_trad, category, district, lon, lat, alt_names, note '
                    'FROM dila_places WHERE name_simp = ? OR name_trad = ? OR place_id = ? '
                    'UNION '
                    'SELECT p.place_id, p.name_trad, p.category, p.district, p.lon, p.lat, p.alt_names, p.note '
                    'FROM dila_places p JOIN dila_place_alts a ON p.place_id = a.place_id WHERE a.alt_simp = ? OR a.alt_trad = ? '
                    'LIMIT 15',
                    (q_norm, q, q.upper(), q_norm, q)
                ).fetchall()
                if drows:
                    any_hit = True
                    print(f'\n=== DILA 佛学圣地/寺院/历史地名「{q}」（命中 {len(drows)} 条）===')
                    for plid, nt, cat, dist, lon, lat, alts, note in drows[:min(6, a.limit)]:
                        coord = f'{lon:.4f}E, {lat:.4f}N' if (lon is not None and lat is not None) else '无坐标'
                        print(f'  [{plid}] {nt} ({cat or "-"})  {dist or "-"}  [{coord}]')
                        if alts:
                            print(f'      别名: {alts[:120]}')
                        if note:
                            print(f'      考证: {note[:160]}' + ('…' if len(note) > 160 else ''))

            # 3. CBDB ADDR_CODES（若前两者未命中或按数字 ID 查）
            if q.isdigit() or not any_hit:
                if q.isdigit():
                    rows = conn.execute(
                        'SELECT addr_id, name_trad, name_simp, admin_type, first_year, last_year, parent_name, lon, lat, alt_names '
                        'FROM places WHERE addr_id = ?', (int(q),)
                    ).fetchall()
                else:
                    rows = conn.execute(
                        'SELECT addr_id, name_trad, name_simp, admin_type, first_year, last_year, parent_name, lon, lat, alt_names '
                        'FROM places WHERE name_simp = ? OR name_trad = ? OR name_simp LIKE ? ORDER BY (name_simp = ?) DESC, addr_id ASC LIMIT 20',
                        (q_norm, q, q_norm + '%', q_norm)
                    ).fetchall()
                if a.year is not None:
                    rows = [r for r in rows if (r[4] is None or r[4] <= a.year) and (r[5] is None or r[5] >= a.year)]
                if rows:
                    any_hit = True
                    print(f'\n=== CBDB 历史地名「{q}」（命中 {len(rows)} 条）===')
                    for aid, nt, ns, atype, fy, ly, par, lon, lat, alts in rows[:a.limit]:
                        span = f'{fmt_year(fy)}..{fmt_year(ly)}' if (fy is not None or ly is not None) else '年代未详'
                        coord = f'{lon:.4f}E, {lat:.4f}N' if (lon is not None and lat is not None) else '无坐标'
                        par_s = f' 隶属:{par}' if par else ''
                        print(f'  [#{aid}] {nt} ({atype or "-"}) {span}{par_s} [{coord}]')

            if not any_hit:
                print(f'CHGIS TGAZ / DILA / CBDB 地名库中均未检得「{q}」。')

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
        print('[离线轻量模式；运行 python tools/guji.py sync 可解锁 8.2 万 CHGIS TGAZ + 5.9 万 DILA + 3 万 CBDB 历史地名]')
        if not hits:
            print(f'内置方志索引中未检得「{q}」。')
        else:
            for r in hits[:a.limit]:
                print(f"  [{r['质量等级']}] {r['书名']}\t{r['地名']}({r['政区级别']}, {r['上级政区']}, {r['经度']},{r['纬度']})\t{r['路径']}")

    if a.grep:
        print(f'\n--- 语料史料检索：{q}（自动异体扩展，目录: {a.p}）---')
        run_corpus_grep(q, subpath=a.p, limit=a.n, variants='strict')


# ============================================================================
# 11. unit (中国历代度量衡换算引擎：先秦至清 12 朝 ↔ 现代公制)
# ============================================================================

def _fmt_metric(val: float, unit: str) -> str:
    if unit == 'cm' and val >= 100:
        return f'{val:,.2f} cm（= {val/100:,.3f} m）'
    if unit == 'm' and val >= 1000:
        return f'{val:,.1f} m（= {val/1000:,.3f} km）'
    if unit == 'mL' and val >= 1000:
        return f'{val:,.1f} mL（= {val/1000:,.3f} L）'
    if unit == 'g' and val >= 1000:
        return f'{val:,.1f} g（= {val/1000:,.3f} kg）'
    if unit == '㎡' and val >= 10000:
        return f'{val:,.1f} ㎡（= {val/10000:,.3f} 公顷 / {val/666.667:,.2f} 今市亩）'
    if unit == '㎡':
        return f'{val:,.1f} ㎡（= {val/666.667:,.3f} 今市亩）'
    return f'{val:,.3f} {unit}'


def cmd_unit(a):
    p = DATA_DIR / 'units.tsv'
    if not p.exists():
        sys.exit(f'未找到历代度量衡表：{p}')
    rows = list(csv.DictReader(open(p, encoding='utf-8', newline=''), delimiter='\t'))
    raw = ' '.join(a.terms).strip()

    # 解析可选数值 + 可选朝代 + 可选单位（支持 "10 汉尺"、"100唐里"、"宋石"、"尺"、"唐"）
    num = None
    m_num = re.match(r'^(\d+(?:\.\d+)?)\s*(.*)$', raw)
    if m_num:
        num = float(m_num.group(1))
        rest = m_num.group(2).strip()
    else:
        rest = raw

    rest_norm = norm_str(rest).replace(' ', '')
    eras = sorted({r['era'] for r in rows}, key=len, reverse=True)
    units = sorted({r['unit'] for r in rows}, key=len, reverse=True)

    sel_era = ''
    sel_unit = ''
    for e in eras:
        if e in rest_norm:
            sel_era = e
            rest_norm = rest_norm.replace(e, '', 1)
            break
    if not sel_era:
        # 处理常见别名：西汉/东汉->汉，北宋/南宋->宋，周/战国->先秦，三国/晋->魏晋
        alias_era = [('西汉', '汉'), ('东汉', '汉'), ('北宋', '宋'), ('南宋', '宋'), ('战国', '先秦'), ('周', '先秦'), ('三国', '魏晋'), ('晋', '魏晋'), ('汉代', '汉'), ('唐代', '唐'), ('宋代', '宋'), ('明代', '明'), ('清代', '清')]
        for al, target in alias_era:
            if al in rest_norm:
                sel_era = target
                rest_norm = rest_norm.replace(al, '', 1)
                break

    for u in units:
        if u in rest_norm:
            sel_unit = u
            break

    hits = [r for r in rows if (not sel_era or r['era'] == sel_era) and (not sel_unit or r['unit'] == sel_unit)]
    if not hits:
        print(f'未检得度量衡项「{raw}」（支持朝代：先秦/秦/汉/魏晋/南北朝/隋/唐/宋/元/明/清；单位：寸/尺/丈/步/里/合/升/斗/斛/石/铢/两/钱/斤/钧/亩/顷）')
        return

    val_mult = num if num is not None else 1.0
    title_num = f'{val_mult:g} ' if num is not None else '1 '
    print(f'=== 中国历代度量衡换算（{raw} · 基准依据《中国历代度量衡考》）===')
    for r in hits:
        res_val = float(r['metric_val']) * val_mult
        note_s = f'  |  {r["notes"]}' if r['notes'] else ''
        print(f"  {r['era']:4s}({r['category']})  {title_num}{r['unit']} ≈ {_fmt_metric(res_val, r['metric_unit'])}  [{r['relation']}]{note_s}")


# ============================================================================
# 12. dict (多源古今词典检索：CC-CEDICT + CBDB职官 + 说文/广韵 + DILA)
# ============================================================================

def cmd_dict(a):
    q = a.q.strip()
    q_norm = norm_str(q)
    dh_path = pathlib.Path(a.dh_db) if a.dh_db else DEFAULT_DH_DB
    shown_any = False

    if dh_path.exists():
        conn = sqlite3.connect(str(dh_path))
        try:
            if _has_table(conn, 'cedict'):
                rows = conn.execute(
                    'SELECT trad, simp, pinyin, defs FROM cedict WHERE simp = ? OR trad = ? OR simp LIKE ? '
                    'ORDER BY (simp = ?) DESC, length(simp) ASC LIMIT 12',
                    (q_norm, q, q_norm + '%', q_norm)
                ).fetchall()
                if rows:
                    shown_any = True
                    print(f'=== CC-CEDICT 汉英词典「{q}」（命中 {len(rows)} 条）===')
                    for tr, sm, py, df in rows[:8]:
                        hd = f'{sm}（{tr}）' if tr != sm else sm
                        print(f'  {hd} [{py}] : {df}')

            if _has_table(conn, 'office_codes'):
                orows = conn.execute(
                    'SELECT dynasty, office_trad, pinyin, trans_eng FROM office_codes WHERE office_simp = ? OR office_trad = ? LIMIT 5',
                    (q_norm, q)
                ).fetchall()
                if orows:
                    shown_any = True
                    print('\n=== CBDB 历代职官辞典 ===')
                    for dy, ot, py, tr in orows:
                        print(f'  [{dy or "-"}] {ot} ({py}) : {tr or "(详见 guji.py office)"}')

            if _has_table(conn, 'dila_persons'):
                dprows = conn.execute(
                    'SELECT dila_id, name_trad, dynasty, concise FROM dila_persons WHERE name_simp = ? OR name_trad = ? LIMIT 3',
                    (q_norm, q)
                ).fetchall()
                if dprows:
                    shown_any = True
                    print('\n=== DILA 佛学人物规范 ===')
                    for did, nt, dy, conc in dprows:
                        print(f'  [{did}] {nt} ({dy or "-"}) : {(conc or "")[:180]}')
        finally:
            conn.close()

    if len(q) == 1:
        sw = _lookup_shuowen(set(get_char_variants(q, 'strict')))
        gy = _lookup_guangyun(set(get_char_variants(q, 'strict')))
        if sw.get(q) or gy.get(q):
            shown_any = True
            print('\n=== 《说文》与《广韵》古训 ===')
            for r in sw.get(q, [])[:2]:
                print(f'  《说文》{r["char"]}({r["radical"]}): {r["gloss"]} [{r["fanqie"]}]')
            for r in gy.get(q, [])[:2]:
                print(f'  《广韵》{r["char"]}[{r["pos"]} · {r["fanqie"]}切]: {r["gloss"][:120]}')

    if not shown_any:
        print(f'未检得词条「{q}」（提示：运行 python tools/guji.py sync 解锁 12.5 万 CC-CEDICT + CBDB + DILA 词典全库）。')

    if a.grep:
        print(f'\n--- 语料用例检索：{q}（自动异体扩展，目录: {a.p}）---')
        run_corpus_grep(q, subpath=a.p, limit=a.n, variants='strict')


# ============================================================================
# 13. index
# ============================================================================

def _iter_dedup_md_files():
    """方案 C 零重复满血迭代：殆知阁全库 + Kanripo 仅此库/殆知阁本为部分/同题异本（精准避开 8,454 部重复书）。"""
    dzg_files = list(iter_md_files('殆知阁'))
    kr_files = []
    kr_books_ok = 0
    for r in read_csv_rows('Kanripo.csv'):
        if r.get('对照状态') not in KANRIPO_INC_STATES:
            continue
        p = r.get('路径', '').strip()
        if not p:
            continue
        target = R / (p[:-len('README.md')] if p.endswith('/README.md') else p)
        if not target.exists():
            continue
        sub = list(iter_md_files(target))
        if sub:
            kr_books_ok += 1
            kr_files.extend(sub)
    return dzg_files + kr_files, len(dzg_files), len(kr_files), kr_books_ok


def cmd_index(a):
    t0 = time.time()
    db_path = pathlib.Path(a.db) if a.db else DEFAULT_DB
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = db_path.with_suffix('.part')
    if tmp_db.exists():
        tmp_db.unlink()

    if a.dedup:
        files, dzg_fcnt, kr_fcnt, kr_bcnt = _iter_dedup_md_files()
        mode_desc = f'dedup (殆知阁全库 {dzg_fcnt:,} 文件 + Kanripo 增量 {kr_bcnt:,} 部/{kr_fcnt:,} 文件)'
        print(f'[INDEX] 启动方案 C 去重全量索引：{mode_desc}', flush=True)
    else:
        files = list(iter_md_files(a.p))
        dzg_fcnt, kr_fcnt, kr_bcnt = len(files), 0, 0
        mode_desc = f'prefix:{a.p}'
        print(f'[INDEX] 启动目录索引：{a.p}（{len(files):,} 文件）', flush=True)

    conn = sqlite3.connect(str(tmp_db))
    conn.execute('PRAGMA synchronous = OFF')
    conn.execute('PRAGMA journal_mode = OFF')
    conn.execute('PRAGMA temp_store = MEMORY')
    conn.execute('PRAGMA cache_size = -256000')
    conn.execute('CREATE TABLE fts_meta (key TEXT PRIMARY KEY, value TEXT)')
    conn.execute('CREATE VIRTUAL TABLE docs USING fts5(path UNINDEXED, line_no UNINDEXED, raw_text UNINDEXED, body, tokenize=trigram)')

    batch = []
    file_cnt = 0
    row_cnt = 0
    char_cnt = 0
    total_files = len(files)

    for f in files:
        rel = f.relative_to(R).as_posix()
        txt = f.read_text(encoding='utf-8', errors='replace')
        body, fm_lines = strip_frontmatter(txt)
        file_cnt += 1
        for idx, line in enumerate(body.splitlines(), start=fm_lines + 1):
            s = line.strip()
            if not s:
                continue
            clean = NOTE_RE.sub('', PAGE_COMMENT_RE.sub('', s))
            if not clean:
                continue
            batch.append((rel, idx, s, clean))
            row_cnt += 1
            char_cnt += len(clean)
            if len(batch) >= 50000:
                conn.executemany('INSERT INTO docs(path, line_no, raw_text, body) VALUES (?,?,?,?)', batch)
                batch.clear()
        if file_cnt % 2000 == 0 or file_cnt == total_files:
            dt = time.time() - t0
            print(f'  ... {file_cnt:,}/{total_files:,} 文件 ({file_cnt*100.0/max(1,total_files):.1f}%) | 行数={row_cnt:,} | 字数={char_cnt:,} | {dt:.1f}s', flush=True)

    if batch:
        conn.executemany('INSERT INTO docs(path, line_no, raw_text, body) VALUES (?,?,?,?)', batch)

    meta_rows = [
        ('mode', 'dedup' if a.dedup else f'prefix:{a.p}'),
        ('mode_desc', mode_desc),
        ('files', str(file_cnt)),
        ('dzg_files', str(dzg_fcnt)),
        ('kr_inc_books', str(kr_bcnt)),
        ('kr_inc_files', str(kr_fcnt)),
        ('lines', str(row_cnt)),
        ('chars', str(char_cnt)),
        ('built_at', time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())),
    ]
    conn.executemany('INSERT OR REPLACE INTO fts_meta VALUES (?,?)', meta_rows)
    conn.commit()
    conn.close()

    tmp_db.replace(db_path)
    dt = time.time() - t0
    mb = db_path.stat().st_size / (1024 * 1024)
    print(f'[INDEX OK] mode={mode_desc} | files={file_cnt:,} | lines={row_cnt:,} | chars={char_cnt:,} | db={db_path} ({mb:.1f} MB) | {dt:.1f}s')


# ============================================================================
# 14. export (支持 --enrich 注入 CBDB + DILA 富元数据 & --normalize-variants)
# ============================================================================

def cmd_export(a):
    t0 = time.time()
    tier_map = load_tier_map()
    cat_map = {r['路径']: (r['书名'], r['分类'], r.get('Kanripo主对应', '')) for r in read_csv_rows('殆知阁.csv')}
    cbdb_dzg, cbdb_kr = load_link_maps() if a.enrich else ({}, {})
    bud_dzg, bud_kr = load_buddhist_link_maps() if a.enrich else ({}, {})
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
                clink = cbdb_dzg.get(brel) or (cbdb_kr.get(kr_id) if kr_id else None)
                blink = bud_dzg.get(brel) or (bud_kr.get(kr_id) if kr_id else None)
                if kr_id:
                    extra_meta['kanripo_id'] = kr_id
                if clink:
                    extra_meta['dynasty'] = clink['朝代']
                    extra_meta['author'] = clink['CBDB规范名']
                    extra_meta['cbdb_person_id'] = int(clink['CBDB_ID'])
                    if clink['生年']:
                        extra_meta['birth_year'] = int(clink['生年'])
                    if clink['卒年']:
                        extra_meta['death_year'] = int(clink['卒年'])
                    if clink['籍贯']:
                        extra_meta['native_place'] = clink['籍贯']
                if blink:
                    if 'dynasty' not in extra_meta and blink['朝代']:
                        extra_meta['dynasty'] = blink['朝代']
                    if 'author' not in extra_meta and blink['DILA规范名']:
                        extra_meta['author'] = blink['DILA规范名']
                    if blink['DILA人物ID']:
                        extra_meta['dila_person_id'] = blink['DILA人物ID']
                    if blink['大藏经编号']:
                        extra_meta['canon_id'] = blink['大藏经编号']
                if 'author' not in extra_meta and kr_id and kr_id in kr_meta:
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
# 15. sync & stats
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
    print('[1] 古籍全文语料库')
    print(f'    殆知阁（简体精校） : {len(dzg):>7,} 部  |  {dzg_chars:>13,} 汉字  |  残留 PUA: {tier_pua:,}')
    print(f'    Kanripo（繁體底本）: {len(kr):>7,} 部  |  {kr_chars:>13,} 汉字')
    if tier_cnt:
        t_str = '  '.join(f'{k}:{tier_cnt[k]:,}' for k in ('S', 'A', 'B', 'C', 'D') if k in tier_cnt)
        print(f'    质量分级分布       : {t_str}')

    print('\n[2] 仓库内置轻量权威知识表（零下载即用）')
    v = load_variants()
    vm = v.get('meta', {})
    print(f'    Unihan 异体关系网  : {vm.get("strict_chars", 0):,} 字 (strict) | 繁简映射 {vm.get("t2s_chars", 0):,} 字')
    for lbl, fname in (
        ('Unihan+IDS 字典    ', 'char_dict.tsv.gz'),
        ('《说文解字》全本   ', 'shuowen.tsv.gz'),
        ('《大宋重修广韵》CC0', 'guangyun.tsv.gz'),
        ('《四库全书总目提要》', 'siku_tiyao.tsv.gz'),
        ('DILA+CBDB 历代年号 ', 'reigns.tsv'),
        ('历代度量衡换算表   ', 'units.tsv'),
    ):
        fp = DATA_DIR / fname
        if fp.exists():
            sz = f'{fp.stat().st_size / (1024 * 1024):.2f} MB' if fp.stat().st_size >= 512 * 1024 else f'{fp.stat().st_size / 1024:.0f} KB'
            print(f'    {lbl}: {sz} ({fp.relative_to(R).as_posix()})')

    links = read_csv_rows('人物书目关联.csv')
    if links:
        print(f'    CBDB 世俗书目关联  : {len(links):,} 部书目 ↔ {len({r["CBDB_ID"] for r in links}):,} 位历史人物')
    blinks = read_csv_rows('佛典书目关联.csv')
    if blinks:
        print(f'    DILA 佛典书目关联  : {len(blinks):,} 部佛典 ↔ {len({r["DILA人物ID"] for r in blinks if r["DILA人物ID"]}):,} 位高僧/译师')
    gaz = read_csv_rows('地名方志索引.csv')
    if gaz:
        print(f'    CHGIS 地名方志索引 : {len(gaz):,} 部方志/地理典籍')

    print('\n[3] 本地全量数字人文与全文索引缓存 (.guji_cache/)')
    if DEFAULT_DH_DB.exists():
        conn = sqlite3.connect(str(DEFAULT_DH_DB))
        meta = dict(conn.execute('SELECT key, value FROM meta').fetchall())
        conn.close()
        mb = DEFAULT_DH_DB.stat().st_size / (1024 * 1024)
        print(f'    dh.db (全量融合库) : 已就绪 ({mb:.1f} MB, CBDB {meta.get("cbdb_release", "")})')
        print(f'      · Harvard CBDB   : 人物 {int(meta.get("persons_count", 0)):,} | 字号 {int(meta.get("altnames_count", 0)):,} | 职官 {int(meta.get("office_codes_count", 0)):,} | 科举 {int(meta.get("entries_count", 0)):,} | 亲属 {int(meta.get("kinship_count", 0)):,} | 交游 {int(meta.get("assoc_count", 0)):,}')
        if 'dila_persons_count' in meta:
            print(f'      · DILA 佛学三库  : 佛学人物 {int(meta.get("dila_persons_count", 0)):,} | 圣地寺庙 {int(meta.get("dila_places_count", 0)):,} | 大藏经录 {int(meta.get("dila_catalog_count", 0)):,}')
        if 'tgaz_places_count' in meta:
            print(f'      · CHGIS TGAZ     : 历史政区 {int(meta.get("tgaz_places_count", 0)):,} (763 BCE–1911 CE) | 多语别名 {int(meta.get("tgaz_spellings_count", 0)):,}')
        if 'cedict_count' in meta:
            print(f'      · CC-CEDICT      : 汉英双语词条 {int(meta.get("cedict_count", 0)):,}')
    else:
        print('    dh.db (全量融合库) : 未构建（运行 python tools/guji.py sync 一键拉取全套 10 大权威库）')
    if DEFAULT_DB.exists():
        mb = DEFAULT_DB.stat().st_size / (1024 * 1024)
        extra = ''
        try:
            fconn = sqlite3.connect(str(DEFAULT_DB))
            if _has_table(fconn, 'fts_meta'):
                fm = dict(fconn.execute('SELECT key, value FROM fts_meta').fetchall())
                extra = f' | {fm.get("mode_desc", fm.get("mode", ""))} | {int(fm.get("chars", 0)):,} 字'
            fconn.close()
        except Exception:
            pass
        print(f'    fts5.db (全文索引) : 已就绪 ({mb / 1024:.2f} GB{extra})' if mb >= 1024 else f'    fts5.db (全文索引) : 已就绪 ({mb:.1f} MB{extra})')
    else:
        print('    fts5.db (全文索引) : 未构建（运行 python tools/guji.py index --dedup 构建去重满血毫秒索引）')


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

    p_book = sub.add_parser('book', help='查典籍全景卡片（馆藏分级 + CBDB/DILA著者 + 《四库全书总目提要》）')
    p_book.add_argument('q', help='书名关键词')
    p_book.add_argument('--full', action='store_true', help='输出《四库提要》全文（默认节录前 550 字）')
    p_book.add_argument('-n', '--limit', type=int, default=5, help='最多显示条数')
    p_book.set_defaults(f=cmd_book)

    p_grep = sub.add_parser('grep', help='跨平台全文检索（支持 FTS5 与 --variants Unihan 简繁/异体扩展）')
    p_grep.add_argument('q')
    p_grep.add_argument('-p', default='', help='检索目录前缀（留空=搜全量索引库；无索引时默认 殆知阁）')
    p_grep.add_argument('-n', type=int, default=30, help='最多返回条数')
    p_grep.add_argument('--db', default='', help='自定义 FTS5 索引数据库路径')
    p_grep.add_argument('--variants', nargs='?', const='strict', choices=('strict', 'broad'), default='',
                        help='启用 Unihan 简繁/异体自动扩展检索')
    p_grep.add_argument('--no-index', action='store_true', help='跳过 FTS5 索引，直接扫描文件')
    p_grep.add_argument('--pure-python', action='store_true', help='强制使用纯 Python 扫描')
    p_grep.add_argument('--regex', action='store_true', help='将查询词作为正则表达式')
    p_grep.set_defaults(f=cmd_grep)

    p_show = sub.add_parser('show', help='输出整部书正文（自动拼接分卷）')
    p_show.add_argument('path')
    p_show.add_argument('--raw', action='store_true', help='保留 YAML frontmatter')
    p_show.set_defaults(f=cmd_show)

    p_char = sub.add_parser('char', help='五维古籍字书字典（Unihan + IDS + 《说文》 + 《广韵》 + 语料用例）')
    p_char.add_argument('chars', nargs='+', help='一个或多个汉字或 U+XXXX 码位')
    p_char.add_argument('--corpus', action='store_true', help='同时在语料库中抽检该字用例')
    p_char.add_argument('-p', default='殆知阁', help='语料抽检目录前缀（默认 殆知阁）')
    p_char.add_argument('-n', type=int, default=10, help='语料抽检最多显示条数')
    p_char.set_defaults(f=cmd_char)

    p_rhyme = sub.add_parser('rhyme', help='查《大宋重修广韵》中古音韵地位、反切、小韵同音字与同韵目字')
    p_rhyme.add_argument('q', help='单个汉字（如 东、疏）或韵部/音韵地位（如 東平、魚）')
    p_rhyme.add_argument('--same-rhyme', action='store_true', help='查单字时同时展示同韵目字例')
    p_rhyme.add_argument('--limit', type=int, default=20, help='按韵部查询时最多显示小韵数')
    p_rhyme.set_defaults(f=cmd_rhyme)

    p_era = sub.add_parser('era', help='中国历代年号 ↔ 公元纪年/干支双向换算（支持 --grep 联动查史料）')
    p_era.add_argument('q', help='年号（如 嘉祐三年、乾隆）或公元年（如 1058、公元前140年）')
    p_era.add_argument('--dynasty', default='', help='按朝代筛选（如 宋、唐、清）')
    p_era.add_argument('--grep', action='store_true', help='自动在古籍库中检索该纪年史料')
    p_era.add_argument('-p', default='', help='检索目录前缀（留空=全量索引；无索引默认 殆知阁）')
    p_era.add_argument('-n', type=int, default=20, help='检索最多显示条数')
    p_era.set_defaults(f=cmd_era)

    p_person = sub.add_parser('person', help='双库查哈佛 CBDB（64.9万）+ DILA 佛学人物（5.2万），支持全别名联检')
    p_person.add_argument('q', help='人名、字号、别称、CBDB 数字 ID 或 DILA ID(A00xxxx)')
    p_person.add_argument('--dynasty', default='', help='按朝代筛选')
    p_person.add_argument('--network', action='store_true', help='显示 CBDB 亲属关系与社会交游网络')
    p_person.add_argument('--grep', action='store_true', help='用规范名 + 字号别称联合检索全库语料')
    p_person.add_argument('-p', default='', help='语料联检目录前缀（留空=全量索引；无索引默认 殆知阁）')
    p_person.add_argument('-n', type=int, default=20, help='语料联检最多显示条数')
    p_person.add_argument('--limit', type=int, default=5, help='同名人物最多显示位数（默认 5）')
    p_person.add_argument('--dh-db', default='', help='自定义 dh.db 路径')
    p_person.set_defaults(f=cmd_person)

    p_off = sub.add_parser('office', help='查 CBDB 3.4 万历代职官辞典（含 Hucker 英译）与历任名臣')
    p_off.add_argument('q', help='官职名称（如 翰林学士、提举、节度使）')
    p_off.add_argument('--dynasty', default='', help='按朝代筛选')
    p_off.add_argument('--grep', action='store_true', help='自动在古籍库中检索该官职用例')
    p_off.add_argument('-p', default='', help='检索目录前缀（留空=全量索引；无索引默认 殆知阁）')
    p_off.add_argument('-n', type=int, default=20, help='检索最多显示条数')
    p_off.add_argument('--limit', type=int, default=8, help='最多显示职官条数')
    p_off.add_argument('--dh-db', default='', help='自定义 dh.db 路径')
    p_off.set_defaults(f=cmd_office)

    p_place = sub.add_parser('place', help='三库查 CHGIS TGAZ（8.2万）+ DILA 圣地古寺（5.9万）+ CBDB + 方志')
    p_place.add_argument('q', help='古地名、古寺名山或政区 ID')
    p_place.add_argument('--year', type=int, default=None, help='筛选特定公元年存续的政区（如 1200、-200）')
    p_place.add_argument('--grep', action='store_true', help='自动在语料库中检索该古地名')
    p_place.add_argument('-p', default='', help='检索目录前缀（留空=全量索引；无索引默认 殆知阁）')
    p_place.add_argument('-n', type=int, default=20, help='检索最多显示条数')
    p_place.add_argument('--limit', type=int, default=10, help='每库最多显示条数')
    p_place.add_argument('--dh-db', default='', help='自定义 dh.db 路径')
    p_place.set_defaults(f=cmd_place)

    p_unit = sub.add_parser('unit', help='中国历代度量衡（先秦至清 12 朝）↔ 现代公制换算')
    p_unit.add_argument('terms', nargs='+', help='如：10 汉尺、100 唐里、宋石、尺、唐')
    p_unit.set_defaults(f=cmd_unit)

    p_dict = sub.add_parser('dict', help='多源古今词典检索（CC-CEDICT + CBDB职官 + 说文/广韵 + DILA）')
    p_dict.add_argument('q', help='词语或单字')
    p_dict.add_argument('--grep', action='store_true', help='自动在古籍库中检索用例')
    p_dict.add_argument('-p', default='', help='检索目录前缀（留空=全量索引；无索引默认 殆知阁）')
    p_dict.add_argument('-n', type=int, default=15, help='检索最多显示条数')
    p_dict.add_argument('--dh-db', default='', help='自定义 dh.db 路径')
    p_dict.set_defaults(f=cmd_dict)

    p_idx = sub.add_parser('index', help='构建本地 SQLite FTS5 trigram 毫秒级全文索引')
    p_idx.add_argument('-p', default='殆知阁', help='要索引的目录（默认 殆知阁；传 --dedup 时自动覆盖全库+去重增量）')
    p_idx.add_argument('--dedup', action='store_true', help='方案 C 零重复满血模式：殆知阁全库 + Kanripo 832 部独占/更全增量书目')
    p_idx.add_argument('--db', default='', help='输出 SQLite 文件路径（默认 .guji_cache/fts5.db）')
    p_idx.set_defaults(f=cmd_index)

    p_exp = sub.add_parser('export', help='导出 AI 训练 / RAG 就绪的 JSONL 语料（支持 --enrich 注入 CBDB/DILA 元数据）')
    p_exp.add_argument('-o', '--out', required=True, help='输出 JSONL 文件路径')
    p_exp.add_argument('-p', default='殆知阁', help='导出目录（默认 殆知阁）')
    p_exp.add_argument('--tier', default='', help='按质量等级筛选，如 S,A')
    p_exp.add_argument('--enrich', action='store_true', help='注入朝代/作者/CBDB_ID/DILA_ID/大藏经号/生卒年/籍贯等元数据')
    p_exp.add_argument('--normalize-variants', action='store_true', help='安全归一非专名繁体/异体字')
    p_exp.add_argument('--mask-pua', action='store_true', help='将残留私用区字符替换为 〓')
    p_exp.add_argument('--strip-notes', action='store_true', help='去除正文中 [1]/（1） 注号')
    p_exp.add_argument('--max-chars', type=int, default=0, help='按最大字数自动切分 RAG 块（0=整卷不切）')
    p_exp.set_defaults(f=cmd_export)

    p_sync = sub.add_parser('sync', help='一键同步十大外部开源数据库构建本地 .guji_cache/dh.db')
    p_sync.add_argument('--sources', default='unihan,ids,dila,cbdb,qieyun,tgaz,cedict', help='数据源列表')
    p_sync.add_argument('--fetch-only', action='store_true', help='仅下载原始数据包')
    p_sync.add_argument('--compile-only', action='store_true', help='仅离线编译')
    p_sync.add_argument('--build-dist', action='store_true', help='同时重建仓库内置轻量表')
    p_sync.add_argument('--force', action='store_true', help='强制重新下载')
    p_sync.add_argument('--inspect', action='store_true', help='查看缓存状态')
    p_sync.set_defaults(f=cmd_sync)

    p_stats = sub.add_parser('stats', help='查看数字人文数据中心全景统计看板')
    p_stats.set_defaults(f=cmd_stats)

    p_srv = sub.add_parser('serve', help='启动本地满血科研网页端（浏览器直连 FTS5 毫秒全文索引与十大权威库）')
    p_srv.add_argument('--host', default='127.0.0.1', help='监听地址（默认 127.0.0.1）')
    p_srv.add_argument('--port', type=int, default=8765, help='监听端口（默认 8765）')
    p_srv.add_argument('--no-browser', action='store_true', help='启动时不自动打开浏览器')
    def _cmd_serve(sa):
        tdir = str(pathlib.Path(__file__).resolve().parent)
        if tdir not in sys.path:
            sys.path.insert(0, tdir)
        import web as _web
        _web.run_server(host=sa.host, port=sa.port, open_browser=not sa.no_browser)
    p_srv.set_defaults(f=_cmd_serve)

    args = parser.parse_args()
    try:
        args.f(args)
    except BrokenPipeError:
        sys.stderr.close()


if __name__ == '__main__':
    main()
