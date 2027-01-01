#!/usr/bin/env python3
"""古籍库跨平台检索、全文索引与语料导出工具（仅 Python 标准库，支持 Windows / macOS / Linux）。

用法示例:
  python tools/guji.py find 论语                         按书名/作者/编号查书（自动简繁/异体归一，附质量分级）
  python tools/guji.py grep 学而时习之 [-p 殆知阁/儒藏]  跨平台全文检索（优先 FTS5 毫秒索引，回退 rg / 纯 Python）
  python tools/guji.py show 殆知阁/儒藏/四书/论语.md     输出整部书正文（CRLF 兼容，自动拼接分卷并剥离 YAML 头）
  python tools/guji.py index [-p 殆知阁]                 构建本地 SQLite FTS5 trigram 毫秒级全文索引
  python tools/guji.py export -o out.jsonl [--tier S,A]  导出 AI 训练 / RAG 就绪的洁净 JSONL 语料
"""

import argparse
import csv
import json
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import time

R = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_DB = R / '.guji_cache' / 'fts5.db'

FM_RE = re.compile(r'\A---\r?\n.*?\r?\n---\r?\n', re.DOTALL)
NOTE_RE = re.compile(r'\[\d{1,3}\]|（\d{1,3}）')
PUA_RE = re.compile(r'[\uE000-\uF8FF]')
DIGIT_MD_RE = re.compile(r'^\d+\.md$')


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


def cmd_find(a):
    fold = {r['字']: r['归一为'] for r in read_csv_rows('异体归一表.csv')}
    norm = lambda s: ''.join(fold.get(c, c) for c in s)
    q = norm(a.q)
    allow_tiers = set(t.strip().upper() for t in a.tier.split(',') if t.strip()) if a.tier else None
    tier_map = load_tier_map()
    ids = set()
    shown = 0

    for r in read_csv_rows('殆知阁.csv'):
        if q not in norm(r['书名']):
            continue
        tinfo = tier_map.get(r['路径'])
        tier = tinfo['等级'] if tinfo else '-'
        if allow_tiers and tier not in allow_tiers:
            continue
        if r.get('Kanripo主对应'):
            ids.add(r['Kanripo主对应'])
        print('殆知阁', f'[{tier}]', r['书名'], r['字数'] + '字', r['对照状态'], r['Kanripo主对应'], r['路径'], sep='\t')
        shown += 1
        if a.limit and shown >= a.limit:
            return

    if not allow_tiers:
        for r in read_csv_rows('Kanripo.csv'):
            if r['编号'] in ids or any(q in norm(r[k]) for k in ('书名', '作者', '编号')):
                print('Kanripo', r['编号'], r['书名'], r['朝代'], r['作者'], r['底本'], r['字数'] + '字', r['路径'], sep='\t')
                shown += 1
                if a.limit and shown >= a.limit:
                    return


def _grep_fts5(a, db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        q_clean = NOTE_RE.sub('', a.q)
        fts_q = '"' + q_clean.replace('"', '""') + '"'
        prefix = a.p.replace('\\', '/').rstrip('/')
        if prefix in ('', '.'):
            sql = 'SELECT path, line_no, raw_text FROM docs WHERE docs MATCH ? LIMIT ?'
            params = (fts_q, a.n * 5)
        else:
            sql = 'SELECT path, line_no, raw_text FROM docs WHERE docs MATCH ? AND (path = ? OR path LIKE ?) LIMIT ?'
            params = (fts_q, prefix, prefix + '/%', a.n * 5)

        note_pat = r'(?:\[\d{1,3}\]|（\d{1,3}）)?'.join(map(re.escape, q_clean))
        rx = re.compile('.{0,30}' + note_pat + '.{0,40}')
        k = 0
        for path, line_no, raw_text in conn.execute(sql, params):
            for m in rx.finditer(raw_text):
                if k >= a.n:
                    print(f'…只显示前 {a.n} 条（-n 调整，FTS5 索引命中）')
                    return True
                k += 1
                print(f'{path}:{line_no}:{m.group(0)}')
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()


def _grep_rg(a, pat, rx):
    rg = shutil.which('rg')
    if not rg:
        return False
    target = R / a.p
    if not target.exists():
        print(f'路径不存在或未稀疏检出：{a.p}', file=sys.stderr)
        return True
    cmd = [rg, '--no-heading', '--line-number', '--color', 'never', '-g', '*.md', '-g', '!README.md', '-e', pat, a.p]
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
                if k >= a.n:
                    p.kill()
                    print(f'…只显示前 {a.n} 条（-n 调整）')
                    return True
                k += 1
                print(f'{f}:{n}:{m.group(0)}')
    finally:
        p.wait()
    return True


def _grep_python(a, rx):
    k = 0
    for f in iter_md_files(a.p):
        rel = f.relative_to(R).as_posix()
        try:
            text = f.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        body, fm_lines = strip_frontmatter(text)
        for idx, line in enumerate(body.splitlines(), start=fm_lines + 1):
            for m in rx.finditer(line):
                if k >= a.n:
                    print(f'…只显示前 {a.n} 条（-n 调整）')
                    return
                k += 1
                print(f'{rel}:{idx}:{m.group(0)}')


def cmd_grep(a):
    db_path = pathlib.Path(a.db) if a.db else DEFAULT_DB
    if not a.no_index and not a.regex and len(a.q) >= 3 and db_path.exists():
        if _grep_fts5(a, db_path):
            return

    if a.regex:
        pat = a.q
    else:
        pat = r'(?:\[\d{1,3}\]|（\d{1,3}）)?'.join(map(re.escape, a.q))
    rx = re.compile('.{0,30}' + pat + '.{0,40}')

    if not a.pure_python and _grep_rg(a, pat, rx):
        return
    _grep_python(a, rx)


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


def cmd_export(a):
    t0 = time.time()
    tier_map = load_tier_map()
    cat_map = {r['路径']: (r['书名'], r['分类']) for r in read_csv_rows('殆知阁.csv')}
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
            book, cat = cat_map.get(brel, (f.stem, ''))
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
                    'text': ch,
                }
                out.write(json.dumps(rec, ensure_ascii=False) + '\n')
                rec_cnt += 1
                char_cnt += len(ch)

    dt = time.time() - t0
    mb = out_path.stat().st_size / (1024 * 1024)
    print(f'[EXPORT OK] records={rec_cnt:,} | chars={char_cnt:,} | out={out_path} ({mb:.1f} MB) | {dt:.1f}s')


def main():
    setup_stdio()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)

    p_find = sub.add_parser('find', help='按书名/作者/编号查书（支持简繁与异体归一）')
    p_find.add_argument('q')
    p_find.add_argument('--tier', default='', help='按质量等级筛选，如 S,A')
    p_find.add_argument('-n', '--limit', type=int, default=0, help='最多返回条数')
    p_find.set_defaults(f=cmd_find)

    p_grep = sub.add_parser('grep', help='跨平台全文检索（优先 FTS5 索引，回退 rg / 纯 Python）')
    p_grep.add_argument('q')
    p_grep.add_argument('-p', default='殆知阁', help='检索目录前缀（默认 殆知阁）')
    p_grep.add_argument('-n', type=int, default=30, help='最多返回条数')
    p_grep.add_argument('--db', default='', help='自定义 FTS5 索引数据库路径')
    p_grep.add_argument('--no-index', action='store_true', help='跳过 FTS5 索引，直接扫描文件')
    p_grep.add_argument('--pure-python', action='store_true', help='强制使用纯 Python 扫描')
    p_grep.add_argument('--regex', action='store_true', help='将查询词作为正则表达式')
    p_grep.set_defaults(f=cmd_grep)

    p_show = sub.add_parser('show', help='输出整部书正文（自动拼接分卷）')
    p_show.add_argument('path')
    p_show.add_argument('--raw', action='store_true', help='保留 YAML frontmatter')
    p_show.set_defaults(f=cmd_show)

    p_idx = sub.add_parser('index', help='构建本地 SQLite FTS5 trigram 毫秒级全文索引')
    p_idx.add_argument('-p', default='殆知阁', help='要索引的目录（默认 殆知阁）')
    p_idx.add_argument('--db', default='', help='输出 SQLite 文件路径（默认 .guji_cache/fts5.db）')
    p_idx.set_defaults(f=cmd_index)

    p_exp = sub.add_parser('export', help='导出 AI 训练 / RAG 就绪的 JSONL 语料')
    p_exp.add_argument('-o', '--out', required=True, help='输出 JSONL 文件路径')
    p_exp.add_argument('-p', default='殆知阁', help='导出目录（默认 殆知阁）')
    p_exp.add_argument('--tier', default='', help='按质量等级筛选，如 S,A')
    p_exp.add_argument('--mask-pua', action='store_true', help='将残留私用区字符替换为 〓')
    p_exp.add_argument('--strip-notes', action='store_true', help='去除正文中 [1]/（1） 注号')
    p_exp.add_argument('--max-chars', type=int, default=0, help='按最大字数自动切分 RAG 块（0=整卷不切）')
    p_exp.set_defaults(f=cmd_export)

    args = parser.parse_args()
    try:
        args.f(args)
    except BrokenPipeError:
        sys.stderr.close()


if __name__ == '__main__':
    main()
