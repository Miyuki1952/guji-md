#!/usr/bin/env python3
"""中文古籍数字人文数据中心本地满血 Web 服务（仅 Python 标准库）。

直连本地 25.5 GB FTS5 毫秒全文索引（17.45 亿字符）与 370.7 MB 十大权威数据库（.guji_cache/dh.db），
并与 GitHub Pages 静态公开门户共享同一套古典美学前端（docs/index.html）。

用法:
  python tools/web.py [--host 127.0.0.1] [--port 8765] [--no-browser]
  python tools/guji.py serve [--port 8765]
"""

import argparse
import collections
import csv
import gzip
import itertools
import json
import mimetypes
import pathlib
import re
import sqlite3
import sys
import threading
import time
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import guji  # noqa: E402

R = guji.R
DOCS_DIR = R / 'docs'
DATA_DIR = guji.DATA_DIR

# 进程内轻量只读缓存（线程安全初始化，启动后毫秒级响应）
_CACHE_LOCK = threading.Lock()
_MEM = {}


def _get_cached(key, loader):
    val = _MEM.get(key)
    if val is not None:
        return val
    with _CACHE_LOCK:
        val = _MEM.get(key)
        if val is None:
            val = loader()
            _MEM[key] = val
    return val


def _dzg_rows():
    return _get_cached('dzg_rows', lambda: guji.read_csv_rows('殆知阁.csv'))


def _kr_rows():
    return _get_cached('kr_rows', lambda: guji.read_csv_rows('Kanripo.csv'))


def _tier_map():
    return _get_cached('tier_map', guji.load_tier_map)


def _cbdb_maps():
    return _get_cached('cbdb_maps', guji.load_link_maps)


def _bud_maps():
    return _get_cached('bud_maps', guji.load_buddhist_link_maps)


def _gaz_rows():
    return _get_cached('gaz_rows', lambda: guji.read_csv_rows('地名方志索引.csv'))


def _reigns():
    return _get_cached('reigns', guji.load_reigns)


def _units():
    def _load():
        p = DATA_DIR / 'units.tsv'
        if not p.exists():
            return []
        with open(p, encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f, delimiter='\t'))
    return _get_cached('units', _load)


def _dzg_by_path():
    return _get_cached('dzg_by_path', lambda: {r['路径']: r for r in _dzg_rows()})


def _shuowen_map():
    def _load():
        m = collections.defaultdict(list)
        p = DATA_DIR / 'shuowen.tsv.gz'
        if not p.exists():
            return m
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split('\t')
            for line in f:
                cols = line.rstrip('\n').split('\t')
                if len(cols) >= 7:
                    rec = dict(zip(hdr, cols))
                    m[cols[0]].append(rec)
                    if cols[1] != cols[0]:
                        m[cols[1]].append(rec)
        return m
    return _get_cached('shuowen_map', _load)


def _guangyun_data():
    def _load():
        rows = []
        by_char = collections.defaultdict(list)
        by_xy = collections.defaultdict(list)
        by_ym = collections.defaultdict(list)
        p = DATA_DIR / 'guangyun.tsv.gz'
        if not p.exists():
            return rows, by_char, by_xy, by_ym
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            f.readline()
            for line in f:
                cols = line.rstrip('\n').split('\t')
                if len(cols) >= 7:
                    rows.append(cols)
                    by_char[cols[0]].append(cols)
                    if cols[1] != cols[0]:
                        by_char[cols[1]].append(cols)
                    by_xy[cols[2]].append(cols[0])
                    by_ym[cols[3]].append(cols[0])
        return rows, by_char, by_xy, by_ym
    return _get_cached('guangyun_data', _load)


def _char_dict_map():
    def _load():
        m = {}
        p = DATA_DIR / 'char_dict.tsv.gz'
        if not p.exists():
            return m
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split('\t')
            for line in f:
                cols = line.rstrip('\n').split('\t')
                if len(cols) >= len(hdr):
                    m[cols[0]] = dict(zip(hdr, cols))
        return m
    return _get_cached('char_dict_map', _load)


def _siku_rows():
    def _load():
        rows = []
        p = DATA_DIR / 'siku_tiyao.tsv.gz'
        if not p.exists():
            return rows
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split('\t')
            for line in f:
                cols = line.rstrip('\n').split('\t')
                if len(cols) >= 7:
                    rows.append(dict(zip(hdr, cols)))
        return rows
    return _get_cached('siku_rows', _load)


def _open_dh():
    if not guji.DEFAULT_DH_DB.exists():
        return None
    conn = sqlite3.connect(f'file:{guji.DEFAULT_DH_DB}?mode=ro', uri=True, check_same_thread=False)
    return conn


def _open_fts():
    if not guji.DEFAULT_DB.exists():
        return None
    conn = sqlite3.connect(f'file:{guji.DEFAULT_DB}?mode=ro', uri=True, check_same_thread=False)
    return conn


# ============================================================================
# API 业务处理函数（全部返回纯 JSON 字典）
# ============================================================================

def api_stats(_qs):
    dzg = _dzg_rows()
    kr = _kr_rows()
    tiers = _tier_map()
    tier_cnt = collections.Counter(r['等级'] for r in tiers.values())
    dzg_chars = sum(int(r['字数']) for r in dzg if r.get('字数', '').isdigit())
    kr_chars = sum(int(r['字数']) for r in kr if r.get('字数', '').isdigit())
    pua_rem = sum(int(r['PUA残码数']) for r in tiers.values() if r.get('PUA残码数', '').isdigit())
    cbdb_dzg, _ = _cbdb_maps()
    bud_dzg, _ = _bud_maps()

    dh_meta = {}
    if guji.DEFAULT_DH_DB.exists():
        conn = _open_dh()
        try:
            dh_meta = dict(conn.execute('SELECT key, value FROM meta').fetchall())
            dh_meta['size_mb'] = round(guji.DEFAULT_DH_DB.stat().st_size / (1024 * 1024), 1)
        finally:
            conn.close()

    fts_meta = {}
    if guji.DEFAULT_DB.exists():
        conn = _open_fts()
        try:
            if guji._has_table(conn, 'fts_meta'):
                fts_meta = dict(conn.execute('SELECT key, value FROM fts_meta').fetchall())
            fts_meta['size_gb'] = round(guji.DEFAULT_DB.stat().st_size / (1024 * 1024 * 1024), 2)
        finally:
            conn.close()

    return {
        'mode': 'local_full',
        'corpus': {
            'dzg_books': len(dzg),
            'dzg_chars': dzg_chars,
            'kr_books': len(kr),
            'kr_chars': kr_chars,
            'pua_remaining': pua_rem,
            'approved_corrections': 526103,
            'tiers': {k: tier_cnt.get(k, 0) for k in ('S', 'A', 'B', 'C', 'D')},
        },
        'builtin': {
            'unihan_chars': 103004,
            'ids_chars': 88480,
            'strict_variants': guji.load_variants().get('meta', {}).get('strict_chars', 18921),
            'shuowen_entries': 9825,
            'guangyun_entries': 25335,
            'siku_entries': 9838,
            'reigns_count': len(_reigns()),
            'units_count': len(_units()),
            'cbdb_links': len(cbdb_dzg),
            'dila_buddhist_links': len(bud_dzg),
            'gazetteers': len(_gaz_rows()),
        },
        'dh_db': dh_meta,
        'fts5_db': fts_meta,
    }


def api_grep(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入检索词'}
    prefix = (qs.get('p', [''])[0] or '').strip().replace('\\', '/').rstrip('/')
    variants = (qs.get('variants', ['strict'])[0] or '').strip()
    if variants not in ('', 'strict', 'broad'):
        variants = 'strict'
    limit = max(1, min(200, int(qs.get('n', ['40'])[0] or '40')))
    regex_mode = qs.get('regex', ['0'])[0] in ('1', 'true', 'yes')

    q_clean = guji.NOTE_RE.sub('', q)
    if regex_mode:
        pat = q
        fts_queries = None
    elif variants:
        pat = guji.build_variant_regex(q_clean, mode=variants, allow_notes=True)
        fts_queries = None
        if len(q_clean) >= 3:
            char_sets = [guji.get_char_variants(c, mode=variants) for c in q_clean]
            prod = 1
            for cs in char_sets:
                prod *= len(cs)
                if prod > 24:
                    break
            if prod <= 24:
                fts_queries = [''.join(t) for t in itertools.product(*char_sets)]
    else:
        pat = r'(?:\[\d{1,3}\]|（\d{1,3}）)?'.join(map(re.escape, q_clean))
        fts_queries = [q_clean] if len(q_clean) >= 3 else None

    try:
        rx = re.compile(pat)
    except re.error as e:
        return {'error': f'正则表达式错误: {e}'}

    tier_m = _tier_map()
    dzg_m = _dzg_by_path()
    hits = []
    engine = 'none'

    def add_hit(path_str, line_no, text_line):
        clean_disp = guji.PAGE_COMMENT_RE.sub('', text_line)
        for m in rx.finditer(clean_disp):
            if len(hits) >= limit:
                return True
            s0 = max(0, m.start() - 36)
            e0 = min(len(clean_disp), m.end() + 48)
            brel = guji.book_rel_for(path_str)
            drec = dzg_m.get(brel)
            ti = tier_m.get(brel)
            hits.append({
                'path': path_str,
                'book_path': brel,
                'book': drec['书名'] if drec else pathlib.Path(path_str).stem,
                'category': drec['分类'] if drec else ('Kanripo' if path_str.startswith('Kanripo/') else ''),
                'tier': ti['等级'] if ti else ('KR' if path_str.startswith('Kanripo/') else '-'),
                'line': line_no,
                'before': clean_disp[s0:m.start()],
                'match': clean_disp[m.start():m.end()],
                'after': clean_disp[m.end():e0],
            })
        return len(hits) >= limit

    # 1. 优先走 25.5 GB FTS5 毫秒级索引
    if fts_queries and guji.DEFAULT_DB.exists():
        conn = _open_fts()
        try:
            fts_q = ' OR '.join('"' + s.replace('"', '""') + '"' for s in fts_queries)
            if prefix in ('', '.'):
                sql = 'SELECT path, line_no, raw_text FROM docs WHERE docs MATCH ? LIMIT ?'
                params = (fts_q, limit * 5)
            else:
                sql = 'SELECT path, line_no, raw_text FROM docs WHERE docs MATCH ? AND (path = ? OR path LIKE ?) LIMIT ?'
                params = (fts_q, prefix, prefix + '/%', limit * 5)
            engine = 'fts5'
            for path_str, line_no, raw_text in conn.execute(sql, params):
                if add_hit(path_str, line_no, raw_text):
                    break
        except sqlite3.OperationalError:
            engine = 'fallback'
        finally:
            conn.close()

    # 2. 短词 (<3字) 或正则回退 ripgrep（极速并行扫描）
    if engine in ('none', 'fallback'):
        import shutil
        import subprocess
        rg = shutil.which('rg')
        scan_p = prefix if prefix else '殆知阁'
        if rg and (R / scan_p).exists():
            engine = 'rg'
            cmd = [rg, '--no-heading', '--line-number', '--color', 'never', '-g', '*.md', '-g', '!README.md', '-e', pat, scan_p]
            proc = subprocess.Popen(cmd, cwd=R, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace')
            try:
                for line in proc.stdout:
                    parts = line.rstrip('\r\n').split(':', 2)
                    if len(parts) < 3:
                        continue
                    f_rel = parts[0].replace('\\', '/')
                    if add_hit(f_rel, int(parts[1]), parts[2]):
                        proc.kill()
                        break
            finally:
                proc.wait()
        else:
            engine = 'python'
            for f in guji.iter_md_files(scan_p):
                rel = f.relative_to(R).as_posix()
                try:
                    body, fm_n = guji.strip_frontmatter(f.read_text(encoding='utf-8', errors='replace'))
                except OSError:
                    continue
                done = False
                for idx, ln in enumerate(body.splitlines(), start=fm_n + 1):
                    if add_hit(rel, idx, ln):
                        done = True
                        break
                if done:
                    break

    return {'query': q, 'variants': variants, 'engine': engine, 'count': len(hits), 'hits': hits}


def api_find(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    qn = guji.norm_str(q)
    dy_f = guji.norm_str((qs.get('dynasty', [''])[0] or '').strip())
    cat_f = (qs.get('category', [''])[0] or '').strip()
    tier_s = (qs.get('tier', [''])[0] or '').strip()
    allow_tiers = {t.strip().upper() for t in tier_s.split(',') if t.strip()} if tier_s else None
    limit = max(1, min(200, int(qs.get('n', ['60'])[0] or '60')))

    tier_m = _tier_map()
    cbdb_dzg, _ = _cbdb_maps()
    bud_dzg, _ = _bud_maps()
    items = []

    for r in _dzg_rows():
        if cat_f and not r['分类'].startswith(cat_f):
            continue
        ti = tier_m.get(r['路径'], {})
        tier = ti.get('等级', '-')
        if allow_tiers and tier not in allow_tiers:
            continue
        cl = cbdb_dzg.get(r['路径'])
        bl = bud_dzg.get(r['路径'])
        dy = (cl['朝代'] if cl else '') or (bl['朝代'] if bl else '')
        if dy_f and dy_f not in guji.norm_str(dy):
            continue
        if qn:
            hit = (
                qn in guji.norm_str(r['书名'])
                or (cl and (qn in guji.norm_str(cl['CBDB规范名']) or qn in guji.norm_str(cl.get('目录作者', ''))))
                or (bl and (qn in guji.norm_str(bl['DILA规范名']) or qn in guji.norm_str(bl.get('大藏经编号', ''))))
            )
            if not hit:
                continue
        items.append({
            'source': '殆知阁',
            'tier': tier,
            'title': r['书名'],
            'category': r['分类'],
            'chars': int(r['字数']) if r['字数'].isdigit() else 0,
            'pua': int(ti['PUA残码数']) if ti.get('PUA残码数', '').isdigit() else 0,
            'status': r['对照状态'],
            'kr_id': r.get('Kanripo主对应', ''),
            'dynasty': dy,
            'author': (cl['CBDB规范名'] if cl else '') or (bl['DILA规范名'] if bl else ''),
            'cbdb_id': cl['CBDB_ID'] if cl else '',
            'dila_id': bl['DILA人物ID'] if bl else '',
            'canon_id': bl['大藏经编号'] if bl else '',
            'path': r['路径'],
        })
        if len(items) >= limit:
            break

    return {'query': q, 'count': len(items), 'items': items}


def api_book(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入书名'}
    qn = guji.norm_title(q)
    limit = max(1, min(20, int(qs.get('n', ['8'])[0] or '8')))
    tier_m = _tier_map()
    cbdb_dzg, cbdb_kr = _cbdb_maps()
    bud_dzg, bud_kr = _bud_maps()

    holdings = []
    for r in _dzg_rows():
        tn = guji.norm_title(r['书名'])
        if tn == qn or qn in tn:
            dp = r['路径']
            kr = r.get('Kanripo主对应', '')
            ti = tier_m.get(dp, {})
            cl = cbdb_dzg.get(dp) or (cbdb_kr.get(kr) if kr else None)
            bl = bud_dzg.get(dp) or (bud_kr.get(kr) if kr else None)
            holdings.append((0 if tn == qn else 1, len(tn), {
                'title': r['书名'],
                'category': r['分类'],
                'chars': int(r['字数']) if r['字数'].isdigit() else 0,
                'tier': ti.get('等级', '-'),
                'pua': ti.get('PUA残码数', '-'),
                'corrected': ti.get('审定订正数', '-'),
                'status': r['对照状态'],
                'kr_id': kr,
                'path': dp,
                'cbdb': cl,
                'dila': bl,
            }))
    holdings.sort(key=lambda x: (x[0], x[1]))

    siku = []
    for r in _siku_rows():
        tn = r['title_norm']
        if tn == qn or (len(qn) >= 2 and qn in tn):
            siku.append((0 if tn == qn else 1, len(tn), r))
    siku.sort(key=lambda x: (x[0], x[1]))

    return {
        'query': q,
        'holdings': [x[2] for x in holdings[:limit]],
        'siku': [x[2] for x in siku[:limit]],
    }


def api_show(qs):
    rel = (qs.get('path', [''])[0] or '').strip().lstrip('/')
    part_idx = int(qs.get('part', ['0'])[0] or '0')
    if not rel:
        return {'error': '缺少 path 参数'}
    target = (R / rel).resolve()
    try:
        target.relative_to(R.resolve())
    except ValueError:
        return {'error': '非法路径'}
    if not target.exists():
        return {'error': f'文件未检出或不存在：{rel}'}

    parts = []
    active_file = target
    toc_text = ''
    if target.name.lower() == 'readme.md':
        toc_text, _ = guji.strip_frontmatter(target.read_text(encoding='utf-8', errors='replace'))
        md_files = sorted(
            (x for x in target.parent.iterdir() if x.suffix.lower() == '.md' and x.name.lower() != 'readme.md'),
            key=lambda x: (0, int(x.stem)) if x.stem.isdigit() else (1, x.name),
        )
        parts = [x.relative_to(R).as_posix() for x in md_files]
        if md_files:
            part_idx = max(0, min(part_idx, len(md_files) - 1))
            active_file = md_files[part_idx]
    else:
        # 如果是分卷 001.md，顺便列出同目录全部卷次方便翻页
        if target.stem.isdigit() and (target.parent / 'README.md').exists():
            md_files = sorted(
                (x for x in target.parent.iterdir() if x.suffix.lower() == '.md' and x.name.lower() != 'readme.md'),
                key=lambda x: (0, int(x.stem)) if x.stem.isdigit() else (1, x.name),
            )
            parts = [x.relative_to(R).as_posix() for x in md_files]
            if rel in parts:
                part_idx = parts.index(rel)

    raw_txt = active_file.read_text(encoding='utf-8', errors='replace')
    body, _ = guji.strip_frontmatter(raw_txt)
    body = guji.PAGE_COMMENT_RE.sub('', body)
    brel = guji.book_rel_for(active_file.relative_to(R).as_posix())
    drec = _dzg_by_path().get(brel)
    ti = _tier_map().get(brel, {})
    return {
        'book': drec['书名'] if drec else active_file.stem,
        'category': drec['分类'] if drec else '',
        'tier': ti.get('等级', '-'),
        'path': active_file.relative_to(R).as_posix(),
        'book_path': brel,
        'part_index': part_idx,
        'parts': parts,
        'toc': toc_text[:4000],
        'content': body[:250000],
        'truncated': len(body) > 250000,
    }


def api_char(qs):
    raw = (qs.get('q', [''])[0] or '').strip()
    targets = guji._parse_char_args(raw.split())
    if not targets:
        return {'error': '请输入一个或多个汉字或 U+XXXX 码位'}
    cd = _char_dict_map()
    sw_m = _shuowen_map()
    _, gy_by_c, _, _ = _guangyun_data()

    results = []
    for ch in targets[:12]:
        cp = ord(ch)
        rec = cd.get(ch, {})
        rs = rec.get('rs', '')
        rs_fmt = ''
        if rs and '.' in rs:
            rad_part, rem_part = rs.split('.', 1)
            rnum = int(rad_part.rstrip("'")) if rad_part.rstrip("'").isdigit() else 0
            rgl = guji.KANGXI_RADICALS[rnum] if 1 <= rnum < len(guji.KANGXI_RADICALS) else ''
            rs_fmt = f'{rgl}部({rad_part})+{rem_part}画'
        sv = guji.get_char_variants(ch, 'strict')
        bv = guji.get_char_variants(ch, 'broad')

        sw_hits = list(sw_m.get(ch, []))
        if not sw_hits:
            for v in sv:
                if sw_m.get(v):
                    sw_hits = list(sw_m[v])
                    break
        gy_hits = list(gy_by_c.get(ch, []))
        if not gy_hits:
            for v in sv:
                if gy_by_c.get(v):
                    gy_hits = list(gy_by_c[v])
                    break
        results.append({
            'char': ch,
            'cp': f'U+{cp:04X}',
            'block': guji.unicode_block_name(cp),
            'rs_fmt': rs_fmt,
            'strokes': rec.get('strokes', ''),
            'ids': rec.get('ids', ''),
            'mandarin': rec.get('mandarin', ''),
            'cantonese': rec.get('cantonese', ''),
            'tang': rec.get('tang', ''),
            'fanqie': rec.get('fanqie', ''),
            'kangxi': rec.get('kangxi', ''),
            'hanyu': rec.get('hanyu', ''),
            'sbgy': rec.get('sbgy', ''),
            'definition': rec.get('definition', ''),
            'unihan_variants': rec.get('variants', ''),
            'strict_variants': sv,
            'broad_variants': bv,
            'shuowen': sw_hits[:3],
            'guangyun': [
                {'char': g[0], 'xiaoyun': g[2], 'yunmu': g[3], 'pos': g[4], 'fanqie': g[5], 'gloss': g[6]}
                for g in gy_hits[:6]
            ],
        })
    return {'query': raw, 'results': results}


def api_rhyme(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入单字或韵目/音韵地位（如 东、疏、東平、魚）'}
    rows, by_c, by_xy, by_ym = _guangyun_data()
    qn = guji.norm_str(q)

    if len(q) == 1:
        cands = set(guji.get_char_variants(q, 'strict'))
        hits = []
        seen = set()
        for c in list(cands) + [q]:
            for r in by_c.get(c, []):
                key = (r[0], r[2], r[4])
                if key not in seen:
                    seen.add(key)
                    hits.append(r)
        items = []
        for ch, _, xy, ym, pos, fq, gloss in hits:
            homos = ''.join(dict.fromkeys(by_xy[xy]))
            rm_chars = ''.join(dict.fromkeys(by_ym[ym]))
            items.append({
                'char': ch, 'xiaoyun': xy, 'yunmu': ym, 'pos': pos, 'fanqie': fq,
                'gloss': gloss, 'homophones': homos, 'rhyme_chars': rm_chars[:160], 'rhyme_total': len(rm_chars),
            })
        return {'mode': 'char', 'query': q, 'items': items}

    by_grp = collections.OrderedDict()
    for ch, _, xy, ym, pos, fq, _ in rows:
        if q in ym or q in pos or qn in guji.norm_str(ym) or qn in guji.norm_str(pos):
            by_grp.setdefault((xy, ym, pos, fq), []).append(ch)
    groups = [
        {'xiaoyun': xy, 'yunmu': ym, 'pos': pos, 'fanqie': fq, 'chars': ''.join(dict.fromkeys(chs))}
        for (xy, ym, pos, fq), chs in list(by_grp.items())[:50]
    ]
    return {'mode': 'group', 'query': q, 'total_groups': len(by_grp), 'groups': groups}


def api_person(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入人名、字号、CBDB ID 或 DILA ID'}
    dy_f = guji.norm_str((qs.get('dynasty', [''])[0] or '').strip())
    limit = max(1, min(20, int(qs.get('limit', ['6'])[0] or '6')))
    q_norm = guji.norm_str(q)
    tier_ord = {'S': 0, 'A': 1, 'B': 2, 'C': 3, 'D': 4, '-': 5}

    conn = _open_dh()
    if conn is None:
        return {'error': '本地 dh.db 未构建，请运行 python tools/guji.py sync'}

    cbdb_res = []
    dila_res = []
    try:
        is_dila_id = bool(re.fullmatch(r'A\d{5,7}', q, re.I))
        if not is_dila_id:
            pids = []
            if q.isdigit():
                row = conn.execute('SELECT person_id FROM persons WHERE person_id = ?', (int(q),)).fetchone()
                if row:
                    pids = [row[0]]
            else:
                for r in conn.execute('SELECT person_id FROM persons WHERE name_simp = ? OR name_trad = ?', (q_norm, q)):
                    pids.append(r[0])
                for r in conn.execute('SELECT DISTINCT person_id FROM altnames WHERE alt_simp = ? OR alt_trad = ?', (q_norm, q)):
                    if r[0] not in pids:
                        pids.append(r[0])
                if not pids and len(q_norm) >= 2:
                    for r in conn.execute('SELECT DISTINCT person_id FROM altnames WHERE alt_simp LIKE ? LIMIT 40', (q_norm + '%',)):
                        if r[0] not in pids:
                            pids.append(r[0])

            has_entries = guji._has_table(conn, 'entries')
            ranked = []
            for pid in pids[:80]:
                p = conn.execute(
                    'SELECT person_id, name_trad, name_simp, pinyin, dynasty, birth_year, death_year, index_year, native_place, lon, lat '
                    'FROM persons WHERE person_id = ?', (pid,)
                ).fetchone()
                if not p:
                    continue
                if dy_f and dy_f not in guji.norm_str(p[4] or ''):
                    continue
                c_cnt = conn.execute('SELECT COUNT(*) FROM corpus_links WHERE cbdb_id = ?', (pid,)).fetchone()[0]
                t_cnt = conn.execute('SELECT COUNT(*) FROM person_texts WHERE person_id = ?', (pid,)).fetchone()[0]
                o_cnt = conn.execute('SELECT COUNT(*) FROM offices WHERE person_id = ?', (pid,)).fetchone()[0]
                exact_n = 1 if (p[2] == q_norm or p[1] == q) else 0
                ranked.append(((c_cnt > 0, exact_n, c_cnt * 20 + t_cnt * 5 + o_cnt, -pid), p))
            ranked.sort(key=lambda x: x[0], reverse=True)

            for _, p in ranked[:limit]:
                pid, nt, ns, pin, dy, by, dy_yr, idx_yr, native, lon, lat = p
                alts = [{'name': r[0], 'type': r[1]} for r in conn.execute('SELECT DISTINCT alt_trad, alt_type FROM altnames WHERE person_id = ? LIMIT 18', (pid,))]
                entries = []
                if has_entries:
                    entries = [{'year': r[0], 'desc': r[1], 'rank': r[2]} for r in conn.execute('SELECT DISTINCT year, entry_chn, exam_rank FROM entries WHERE person_id = ? LIMIT 8', (pid,))]
                offs = [r[0] for r in conn.execute('SELECT DISTINCT office_trad FROM offices WHERE person_id = ? LIMIT 12', (pid,))]
                books = sorted(
                    [{'tier': r[0], 'title': r[1], 'path': r[2], 'kr_id': r[3]} for r in conn.execute('SELECT tier, title, dzg_path, kr_id FROM corpus_links WHERE cbdb_id = ?', (pid,))],
                    key=lambda x: (tier_ord.get(x['tier'], 9), x['title'])
                )
                cbdb_texts = [{'title': r[0], 'role': r[1]} for r in conn.execute('SELECT DISTINCT title_trad, role FROM person_texts WHERE person_id = ? LIMIT 12', (pid,))]
                kin = [{'rel': r[0], 'name': r[1], 'id': r[2]} for r in conn.execute('SELECT rel_chn, kin_name, kin_id FROM kinship WHERE person_id = ? LIMIT 16', (pid,))]
                assoc = [{'rel': r[0], 'name': r[1], 'id': r[2]} for r in conn.execute('SELECT assoc_desc, assoc_name, assoc_id FROM assoc WHERE person_id = ? LIMIT 16', (pid,))]
                cbdb_res.append({
                    'id': pid, 'name': nt, 'pinyin': pin, 'dynasty': dy,
                    'birth_year': by, 'death_year': dy_yr, 'index_year': idx_yr,
                    'native_place': native, 'lon': lon, 'lat': lat,
                    'url': f'https://cbdb.fas.harvard.edu/cbdbapi/person.php?id={pid}',
                    'altnames': alts, 'entries': entries, 'offices': offs,
                    'books': books, 'cbdb_texts': cbdb_texts, 'kinship': kin, 'assoc': assoc,
                })

        if not q.isdigit() and guji._has_table(conn, 'dila_persons'):
            dids = []
            if is_dila_id:
                row = conn.execute('SELECT dila_id FROM dila_persons WHERE dila_id = ?', (q.upper(),)).fetchone()
                if row:
                    dids = [row[0]]
            else:
                for r in conn.execute('SELECT dila_id FROM dila_persons WHERE name_simp = ? OR name_trad = ?', (q_norm, q)):
                    dids.append(r[0])
                for r in conn.execute('SELECT DISTINCT dila_id FROM dila_person_alts WHERE alt_simp = ? OR alt_trad = ?', (q_norm, q)):
                    if r[0] not in dids:
                        dids.append(r[0])
                if not dids and len(q_norm) >= 2:
                    for r in conn.execute('SELECT DISTINCT dila_id FROM dila_person_alts WHERE alt_simp LIKE ? LIMIT 25', (q_norm + '%',)):
                        if r[0] not in dids:
                            dids.append(r[0])

            d_ranked = []
            for did in dids[:50]:
                dp = conn.execute(
                    'SELECT dila_id, name_trad, name_simp, dynasty, birth_year, death_year, origin, is_monk, concise, works, altnames '
                    'FROM dila_persons WHERE dila_id = ?', (did,)
                ).fetchone()
                if not dp:
                    continue
                if dy_f and dy_f not in guji.norm_str(dp[3] or ''):
                    continue
                b_cnt = conn.execute('SELECT COUNT(*) FROM buddhist_links WHERE dila_person_id = ?', (did,)).fetchone()[0]
                exact_n = 1 if (dp[2] == q_norm or dp[1] == q) else 0
                d_ranked.append(((b_cnt > 0, exact_n, b_cnt * 10 + (3 if dp[8] else 0)), dp))
            d_ranked.sort(key=lambda x: x[0], reverse=True)

            for _, dp in d_ranked[:limit]:
                did, nt, ns, dy, by, dy_yr, orig, monk, concise, works, alts_s = dp
                b_books = sorted(
                    [{'tier': r[0], 'canon_id': r[1], 'title': r[2], 'path': r[3], 'kr_id': r[4]}
                     for r in conn.execute('SELECT tier, canon_id, title, dzg_path, kr_id FROM buddhist_links WHERE dila_person_id = ?', (did,))],
                    key=lambda x: (tier_ord.get(x['tier'], 9), x['canon_id'] or 'Z', x['title'])
                )
                dila_res.append({
                    'id': did, 'name': nt, 'dynasty': dy, 'birth_year': by, 'death_year': dy_yr,
                    'origin': orig, 'is_monk': bool(monk), 'concise': concise, 'works': works,
                    'altnames': alts_s, 'books': b_books,
                    'url': f'https://authority.dila.edu.tw/person/?fromInner={did}',
                })
    finally:
        conn.close()

    return {'query': q, 'cbdb': cbdb_res, 'dila': dila_res}


def api_office(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入官职名称'}
    qn = guji.norm_str(q)
    dy_f = guji.norm_str((qs.get('dynasty', [''])[0] or '').strip())
    conn = _open_dh()
    if conn is None or not guji._has_table(conn, 'office_codes'):
        return {'error': '本地 dh.db 缺少职官表'}
    items = []
    try:
        rows = conn.execute(
            'SELECT office_id, dynasty, office_trad, pinyin, alt_names, trans_eng FROM office_codes '
            'WHERE office_simp = ? OR office_trad = ? OR office_simp LIKE ? '
            'ORDER BY (office_simp = ?) DESC, (trans_eng != "") DESC, office_id ASC LIMIT 30',
            (qn, q, f'%{qn}%', qn)
        ).fetchall()
        if dy_f:
            rows = [r for r in rows if dy_f in guji.norm_str(r[1] or '')]
        for oid, dy, ot, py, alts, trans in rows[:12]:
            holders = [
                {'id': h[0], 'name': h[1], 'dynasty': h[2], 'birth': h[3], 'death': h[4], 'year': h[5]}
                for h in conn.execute(
                    'SELECT DISTINCT p.person_id, p.name_trad, p.dynasty, p.birth_year, p.death_year, o.first_year '
                    'FROM offices o JOIN persons p ON o.person_id = p.person_id '
                    'WHERE o.office_trad = ? AND (? = "" OR p.dynasty = ?) '
                    'ORDER BY (SELECT COUNT(*) FROM corpus_links c WHERE c.cbdb_id = p.person_id) DESC, p.person_id ASC LIMIT 8',
                    (ot, dy or '', dy or '')
                )
            ]
            items.append({'id': oid, 'dynasty': dy, 'name': ot, 'pinyin': py, 'altnames': alts, 'trans_eng': trans, 'holders': holders})
    finally:
        conn.close()
    return {'query': q, 'items': items}


def api_place(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入古地名、古寺或名山'}
    qn = guji.norm_str(q)
    yr_s = (qs.get('year', [''])[0] or '').strip()
    yr = int(yr_s) if re.fullmatch(r'-?\d{1,4}', yr_s) else None

    conn = _open_dh()
    if conn is None:
        return {'error': '本地 dh.db 未构建'}
    tgaz, dila, cbdb, gaz = [], [], [], []
    try:
        if guji._has_table(conn, 'tgaz_places'):
            rows = conn.execute(
                'SELECT sys_id, name_trad, transcription, beg_yr, end_yr, ftype, parent_name, present_loc, lon, lat, data_src, note '
                'FROM tgaz_places WHERE name_simp = ? OR name_trad = ? OR name_simp LIKE ? '
                'ORDER BY (name_simp = ?) DESC, beg_yr ASC LIMIT 40',
                (qn, q, qn + '%', qn)
            ).fetchall()
            if yr is not None:
                rows = [r for r in rows if (r[3] is None or r[3] <= yr) and (r[4] is None or r[4] >= yr)]
            for r in rows[:15]:
                tgaz.append({
                    'id': r[0], 'name': r[1], 'pinyin': r[2], 'beg_yr': r[3], 'end_yr': r[4],
                    'ftype': r[5], 'parent': r[6], 'present_loc': r[7], 'lon': r[8], 'lat': r[9],
                    'source': r[10], 'note': r[11],
                })
        if guji._has_table(conn, 'dila_places'):
            rows = conn.execute(
                'SELECT place_id, name_trad, category, district, lon, lat, alt_names, note '
                'FROM dila_places WHERE name_simp = ? OR name_trad = ? '
                'UNION '
                'SELECT p.place_id, p.name_trad, p.category, p.district, p.lon, p.lat, p.alt_names, p.note '
                'FROM dila_places p JOIN dila_place_alts a ON p.place_id = a.place_id WHERE a.alt_simp = ? OR a.alt_trad = ? '
                'LIMIT 12',
                (qn, q, qn, q)
            ).fetchall()
            for r in rows[:10]:
                dila.append({'id': r[0], 'name': r[1], 'category': r[2], 'district': r[3], 'lon': r[4], 'lat': r[5], 'altnames': r[6], 'note': r[7]})
        rows = conn.execute(
            'SELECT addr_id, name_trad, admin_type, first_year, last_year, parent_name, lon, lat, alt_names '
            'FROM places WHERE name_simp = ? OR name_trad = ? OR name_simp LIKE ? '
            'ORDER BY (name_simp = ?) DESC, addr_id ASC LIMIT 15',
            (qn, q, qn + '%', qn)
        ).fetchall()
        if yr is not None:
            rows = [r for r in rows if (r[3] is None or r[3] <= yr) and (r[4] is None or r[4] >= yr)]
        for r in rows[:10]:
            cbdb.append({'id': r[0], 'name': r[1], 'type': r[2], 'first_year': r[3], 'last_year': r[4], 'parent': r[5], 'lon': r[6], 'lat': r[7], 'altnames': r[8]})
        for r in conn.execute('SELECT tier, title, place_trad, category, path FROM gazetteers WHERE place_simp LIKE ? OR title LIKE ? LIMIT 20', (f'%{qn}%', f'%{qn}%')):
            gaz.append({'tier': r[0], 'title': r[1], 'place': r[2], 'category': r[3], 'path': r[4]})
    finally:
        conn.close()
    return {'query': q, 'year': yr, 'tgaz': tgaz, 'dila': dila, 'cbdb': cbdb, 'gazetteers': gaz}


def api_era(qs):
    raw_q = (qs.get('q', [''])[0] or '').strip()
    if not raw_q:
        return {'error': '请输入年号（如 嘉祐三年、乾隆）或公元年（如 1058、-140）'}
    dy_f = guji.norm_str((qs.get('dynasty', [''])[0] or '').strip())
    reigns = _reigns()

    m_yr = re.fullmatch(r'(?:公元)?(前|BC|BCE|-)?\s*(\d{1,4})\s*年?', raw_q, re.I)
    if m_yr:
        yr = int(m_yr.group(2))
        if m_yr.group(1):
            yr = -yr
        if yr == 0:
            return {'error': '历史纪年无公元 0 年（公元前 1 年即 -1）'}
        hits = []
        for r in reigns:
            sy, ey = int(r['start_year']), int(r['end_year'])
            if sy <= yr <= ey:
                if dy_f and dy_f not in guji.norm_str(r['dynasty']):
                    continue
                off = yr - sy + 1 - (1 if sy < 0 < yr else 0)
                hits.append({
                    'dynasty': r['dynasty'], 'emperor': r['emperor'], 'era': r['era_trad'],
                    'era_simp': r['era_simp'], 'offset': off, 'cn_year': guji.num_to_cn_reign_year(off),
                    'start_year': sy, 'end_year': ey, 'source': r['source'],
                })
        return {'mode': 'year', 'year': yr, 'ganzhi': guji.year_to_ganzhi(yr), 'hits': hits}

    q_clean = re.sub(r'\s+', '', raw_q)
    m_era = re.match(r'^([\u4e00-\u9fff]{2,4}?)(?:(元|[一二三四五六七八九十廿卅〇零\d]{1,3})年?)?$', q_clean)
    if not m_era:
        return {'error': f'无法解析纪年：{raw_q}'}
    era_part, yr_part = m_era.group(1), m_era.group(2)
    yr_num = guji.parse_cn_num(yr_part) if yr_part else None
    era_norm = guji.norm_str(era_part)
    era_rx = re.compile('^' + guji.build_variant_regex(era_part, mode='strict', allow_notes=False) + '$')
    hits = []
    for r in reigns:
        if r['era_simp'] == era_norm or r['era_trad'] == era_part or era_rx.match(r['era_trad']) or era_rx.match(r['era_simp']):
            if dy_f and dy_f not in guji.norm_str(r['dynasty']):
                continue
            sy, ey = int(r['start_year']), int(r['end_year'])
            item = {
                'dynasty': r['dynasty'], 'emperor': r['emperor'], 'era': r['era_trad'],
                'era_simp': r['era_simp'], 'start_year': sy, 'end_year': ey,
                'max_reign_year': int(r['max_reign_year']), 'source': r['source'],
                'start_gz': guji.year_to_ganzhi(sy), 'end_gz': guji.year_to_ganzhi(ey),
            }
            if yr_num is not None:
                cy = sy + yr_num - 1 + (1 if sy < 0 and sy + yr_num - 1 >= 0 else 0)
                item['calc_year'] = cy
                item['calc_gz'] = guji.year_to_ganzhi(cy)
                item['in_range'] = cy <= ey
                item['cn_year'] = guji.num_to_cn_reign_year(yr_num)
            hits.append(item)
    return {'mode': 'era', 'query': raw_q, 'yr_num': yr_num, 'hits': hits}


def api_unit(qs):
    raw = (qs.get('q', [''])[0] or '').strip()
    rows = _units()
    num = None
    m_num = re.match(r'^(\d+(?:\.\d+)?)\s*(.*)$', raw)
    if m_num:
        num = float(m_num.group(1))
        rest = m_num.group(2).strip()
    else:
        rest = raw
    rest_n = guji.norm_str(rest).replace(' ', '')
    eras = sorted({r['era'] for r in rows}, key=len, reverse=True)
    units = sorted({r['unit'] for r in rows}, key=len, reverse=True)
    sel_era, sel_unit = '', ''
    for e in eras:
        if e in rest_n:
            sel_era = e
            rest_n = rest_n.replace(e, '', 1)
            break
    if not sel_era:
        for al, tg in (('西汉', '汉'), ('东汉', '汉'), ('北宋', '宋'), ('南宋', '宋'), ('战国', '先秦'), ('周', '先秦'), ('三国', '魏晋'), ('晋', '魏晋')):
            if al in rest_n:
                sel_era = tg
                rest_n = rest_n.replace(al, '', 1)
                break
    for u in units:
        if u in rest_n:
            sel_unit = u
            break
    mult = num if num is not None else 1.0
    hits = []
    for r in rows:
        if (not sel_era or r['era'] == sel_era) and (not sel_unit or r['unit'] == sel_unit):
            val = float(r['metric_val']) * mult
            hits.append({
                **r, 'mult': mult, 'result_str': guji._fmt_metric(val, r['metric_unit']),
            })
    return {'query': raw, 'mult': mult, 'hits': hits}


def api_dict(qs):
    q = (qs.get('q', [''])[0] or '').strip()
    if not q:
        return {'error': '请输入词条'}
    qn = guji.norm_str(q)
    cedict, offices, dila = [], [], []
    conn = _open_dh()
    if conn is not None:
        try:
            if guji._has_table(conn, 'cedict'):
                for tr, sm, py, df in conn.execute(
                    'SELECT trad, simp, pinyin, defs FROM cedict WHERE simp = ? OR trad = ? OR simp LIKE ? '
                    'ORDER BY (simp = ?) DESC, length(simp) ASC LIMIT 12', (qn, q, qn + '%', qn)
                ):
                    cedict.append({'trad': tr, 'simp': sm, 'pinyin': py, 'defs': df})
            if guji._has_table(conn, 'office_codes'):
                for dy, ot, py, tr in conn.execute(
                    'SELECT dynasty, office_trad, pinyin, trans_eng FROM office_codes WHERE office_simp = ? OR office_trad = ? LIMIT 6', (qn, q)
                ):
                    offices.append({'dynasty': dy, 'name': ot, 'pinyin': py, 'trans_eng': tr})
            if guji._has_table(conn, 'dila_persons'):
                for did, nt, dy, conc in conn.execute(
                    'SELECT dila_id, name_trad, dynasty, concise FROM dila_persons WHERE name_simp = ? OR name_trad = ? LIMIT 4', (qn, q)
                ):
                    dila.append({'id': did, 'name': nt, 'dynasty': dy, 'concise': conc})
        finally:
            conn.close()
    return {'query': q, 'cedict': cedict, 'offices': offices, 'dila': dila}


API_ROUTES = {
    '/api/stats': api_stats,
    '/api/grep': api_grep,
    '/api/find': api_find,
    '/api/book': api_book,
    '/api/show': api_show,
    '/api/char': api_char,
    '/api/rhyme': api_rhyme,
    '/api/person': api_person,
    '/api/office': api_office,
    '/api/place': api_place,
    '/api/era': api_era,
    '/api/unit': api_unit,
    '/api/dict': api_dict,
}


class GujiWebHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # 简洁日志，不刷屏
        pass

    def _send_json(self, obj, status=HTTPStatus.OK):
        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: pathlib.Path):
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, 'Not Found')
            return
        ctype, _ = mimetypes.guess_type(str(path))
        if path.suffix == '.gz':
            ctype = 'application/gzip'
        elif path.suffix in ('.tsv', '.csv', '.md'):
            ctype = 'text/plain; charset=utf-8'
        elif path.suffix == '.js':
            ctype = 'application/javascript; charset=utf-8'
        elif path.suffix == '.css':
            ctype = 'text/css; charset=utf-8'
        elif path.suffix == '.html':
            ctype = 'text/html; charset=utf-8'
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header('Content-Type', ctype or 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        route = urllib.parse.unquote(parsed.path)
        qs = urllib.parse.parse_qs(parsed.query)

        if route in API_ROUTES:
            t0 = time.perf_counter()
            try:
                payload = API_ROUTES[route](qs)
                payload['elapsed_ms'] = round((time.perf_counter() - t0) * 1000.0, 2)
                self._send_json(payload)
            except Exception as e:
                self._send_json({'error': str(e)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if route in ('/', '/index.html'):
            self._send_file(DOCS_DIR / 'index.html')
            return

        # 允许前端读取 docs/ 下的静态资源，以及 tools/data/ 和 目录/ 下的轻量数据表
        rel = route.lstrip('/')
        for base, prefix in ((DOCS_DIR, ''), (R, '')):
            cand = (base / rel).resolve()
            try:
                cand.relative_to(base.resolve())
            except ValueError:
                continue
            if base == R and not (rel.startswith('tools/data/') or rel.startswith('目录/')):
                continue
            if cand.is_file():
                self._send_file(cand)
                return

        self.send_error(HTTPStatus.NOT_FOUND, 'Not Found')


def run_server(host='127.0.0.1', port=8765, open_browser=True):
    guji.setup_stdio()
    server = ThreadingHTTPServer((host, port), GujiWebHandler)
    url = f'http://{host}:{port}/'
    print('========================================================================')
    print(f'  中文古籍数字人文数据中心 Web 端已启动：{url}')
    print(f'  · 全文索引 (.guji_cache/fts5.db): {"已就绪 (毫秒级)" if guji.DEFAULT_DB.exists() else "未构建 (将回退 rg/Python)"}')
    print(f'  · 权威库   (.guji_cache/dh.db)  : {"已就绪 (十大开源库)" if guji.DEFAULT_DH_DB.exists() else "未构建 (请运行 guji.py sync)"}')
    print('  按 Ctrl+C 停止服务')
    print('========================================================================', flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n[STOP] 服务已安全停止。')
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--host', default='127.0.0.1', help='监听地址（默认 127.0.0.1）')
    parser.add_argument('--port', type=int, default=8765, help='监听端口（默认 8765）')
    parser.add_argument('--no-browser', action='store_true', help='启动时不自动打开浏览器')
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, open_browser=not args.no_browser)


if __name__ == '__main__':
    main()
