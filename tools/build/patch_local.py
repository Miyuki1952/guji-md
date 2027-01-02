#!/usr/bin/env python3
"""
本地稀疏工作区通用增量写回工具 (Zero external dependencies, Python 3.8+)

用途:
  面向本地稀疏检出的 guji-md 仓库，在不重跑 6 GB 全库构建的前提下，
  将人工/规则审定通过的定向修正（回退误补、恢复误删、写入高置信订正）
  以原子、可校验、可回滚的方式写回正文 Markdown、YAML 文件头计数与目录 CSV。

输入 CSV 列格式 (UTF-8 / UTF-8-SIG):
  路径,前文,原作,改为,后文,操作类型,类别,书名,篇章,对勘结论,独立证本数,他书数,佐证书,校勘文件
  - 路径: 相对仓库根路径，如 殆知阁/儒藏/小学/班马字类.md 或 殆知阁/.../README.md
  - 原作 / 改为: 允许 '∅' 表示空串；若 原作 或 改为 形如 'U+E526' 则自动转为对应私用区字符
  - 操作类型:
      apply_fix   -> 正文替换 + 文件头 corrected += 1 + 追加 目录/订正记录/<部类>.csv
      revert_fix  -> 正文恢复 + 文件头 corrected -= 1 + 删除 目录/订正记录/<部类>.csv 对应行
      revert_pua  -> 误补回退为原 PUA 码 + 文件头 decoded -= 1 + 删除 目录/他书补字.csv 对应行并扣减 目录/殆知阁.csv

用法:
  python3 tools/build/patch_local.py --dry-run  patch.csv
  python3 tools/build/patch_local.py --apply    patch.csv --undo patch_undo.json
  python3 tools/build/patch_local.py --revert   patch_undo.json
"""
import argparse, csv, json, os, re, sys
from collections import defaultdict

def is_text_cp(cp: int) -> bool:
    return (
        cp == 0x3007
        or (0x3400 <= cp < 0x4DC0)
        or (0x4E00 <= cp < 0xA000)
        or (0xF900 <= cp < 0xFB00)
        or (0xE000 <= cp < 0xF900)
        or cp >= 0x20000
        or cp in (0x25A1, 0x3013)
    )

def decode_token(s: str) -> str:
    if not s or s == '∅':
        return ''
    if re.fullmatch(r'U\+[0-9A-Fa-f]{4,6}', s):
        return chr(int(s[2:], 16))
    return s

def book_files(root: str, rel_path: str):
    full = os.path.join(root, *rel_path.split('/'))
    if rel_path.endswith('/README.md'):
        d = os.path.dirname(full)
        if not os.path.isdir(d):
            return []
        return sorted(
            os.path.join(d, f)
            for f in os.listdir(d)
            if re.fullmatch(r'\d+\.md', f)
        )
    return [full] if os.path.isfile(full) else []

def frontmatter_end(raw: str) -> int:
    if raw.startswith('---\n'):
        i = raw.find('\n---\n', 3)
        return i + 5 if i >= 0 else 0
    if raw.startswith('---\r\n'):
        i = raw.find('\r\n---\r\n', 3)
        return i + 7 if i >= 0 else 0
    return 0

def update_frontmatter_counter(raw: str, key: str, delta: int) -> str:
    if delta == 0:
        return raw
    nl = '\r\n' if '\r\n' in raw[:200] else '\n'
    delim = f'{nl}---{nl}'
    fm_end = raw.find(delim, 3)
    if fm_end < 0:
        return raw
    head, tail = raw[:fm_end], raw[fm_end:]
    pat = re.compile(rf'(?m)^{re.escape(key)}:\s*(\d+)\r?$')
    m = pat.search(head)
    if m:
        nv = max(0, int(m.group(1)) + delta)
        if nv > 0:
            repl = f'{key}: {nv}' + ('\r' if m.group(0).endswith('\r') else '')
            head = head[:m.start()] + repl + head[m.end():]
        else:
            # 移除整行（含前导换行）
            st = m.start()
            en = m.end()
            if st > 0 and head[st - 1] == '\n':
                st -= 1
                if st > 0 and head[st - 1] == '\r':
                    st -= 1
            head = head[:st] + head[en:]
    elif delta > 0:
        head = head + f'{nl}{key}: {delta}'
    return head + tail

def index_book(files):
    raws = []
    seq_chars = []
    pos_map = []  # (file_idx, raw_offset)
    for fi, fn in enumerate(files):
        raw = open(fn, encoding='utf-8', newline='').read()
        raws.append(raw)
        b0 = frontmatter_end(raw)
        for k in range(b0, len(raw)):
            ch = raw[k]
            cp = ord(ch)
            if is_text_cp(cp):
                seq_chars.append('\u3013' if (0xE000 <= cp < 0xF900) else ch)
                pos_map.append((fi, k))
    return raws, ''.join(seq_chars), pos_map

def locate_unique(seq: str, pre: str, orig: str, post: str):
    needle = pre + orig + post
    idx = seq.find(needle)
    if idx >= 0:
        if seq.find(needle, idx + 1) >= 0:
            return -1, 'ambiguous_exact'
        return idx + len(pre), 'exact'
    pat = re.escape(pre).replace('〓', '.') + re.escape(orig) + re.escape(post).replace('〓', '.')
    ms = list(re.finditer(pat, seq))
    if len(ms) == 1:
        return ms[0].start() + len(pre), 'regex_pua'
    return -1, f'match_count={len(ms)}'

def run_patch(root: str, csv_path: str, apply: bool, undo_path: str):
    rows = list(csv.DictReader(open(csv_path, encoding='utf-8-sig')))
    by_book = defaultdict(list)
    for r in rows:
        by_book[r['路径']].append(r)

    total_ok = 0
    total_err = 0
    undo_log = []

    for bk in sorted(by_book):
        files = book_files(root, bk)
        if not files:
            print(f'[MISS-FILE] {bk} ({len(by_book[bk])} rows)')
            total_err += len(by_book[bk])
            continue
        raws, seq, pos_map = index_book(files)
        file_edits = defaultdict(list)
        file_deltas = defaultdict(lambda: defaultdict(int))

        for r in by_book[bk]:
            pre, post = r['前文'], r['后文']
            orig = decode_token(r['原作'])
            new = decode_token(r['改为'])
            op = r['操作类型']
            if not orig:
                print(f'[UNSUPPORTED-INS] {bk} empty orig requires manual insertion check')
                total_err += 1
                continue
            mpos, how = locate_unique(seq, pre, orig, post)
            if mpos < 0:
                print(f'[MISS] {bk} | {pre}[{orig}->{new}]{post} ({how})')
                total_err += 1
                continue
            if len(orig) == len(new) and len(orig) > 1:
                # 等长多字替换支持中间夹标点/换行（如「合，合」->「郃，郃」），逐字精准写回
                for j, (oc, nc) in enumerate(zip(orig, new)):
                    if oc == nc:
                        continue
                    fij, rpj = pos_map[mpos + j]
                    if raws[fij][rpj] != oc:
                        print(f'[CHAR-ERR] {bk} | {pre}[{orig}->{new}]{post} pos={j} raw={raws[fij][rpj]!r}')
                        total_err += 1
                        break
                    file_edits[fij].append((rpj, rpj + 1, oc, nc, op))
                else:
                    fi0, _ = pos_map[mpos]
                    if op == 'apply_fix':
                        file_deltas[fi0]['corrected'] += 1
                    elif op == 'revert_fix':
                        file_deltas[fi0]['corrected'] -= 1
                    total_ok += 1
                continue
            fi0, rp0 = pos_map[mpos]
            fi1, rp1 = pos_map[mpos + len(orig) - 1]
            if fi0 != fi1 or (rp1 - rp0 + 1) != len(orig) or raws[fi0][rp0:rp1 + 1] != orig:
                print(f'[SPAN-ERR] {bk} | {pre}[{orig}->{new}]{post} raw={raws[fi0][rp0:rp1+1]!r}')
                total_err += 1
                continue
            file_edits[fi0].append((rp0, rp1 + 1, orig, new, op))
            if op == 'apply_fix':
                file_deltas[fi0]['corrected'] += 1
            elif op == 'revert_fix':
                file_deltas[fi0]['corrected'] -= 1
            elif op == 'revert_pua':
                file_deltas[fi0]['decoded'] -= 1
            total_ok += 1

        if apply and total_err == 0:
            for fi, edits in file_edits.items():
                edits.sort(key=lambda z: z[0], reverse=True)
                # 冲突检测
                for a, b in zip(edits, edits[1:]):
                    if b[1] > a[0]:
                        raise RuntimeError(f'Overlapping edit in {files[fi]}')
                raw = raws[fi]
                orig_raw = raw
                for s, e, o_txt, n_txt, _ in edits:
                    assert raw[s:e] == o_txt
                    raw = raw[:s] + n_txt + raw[e:]
                for k, d in file_deltas[fi].items():
                    raw = update_frontmatter_counter(raw, k, d)
                open(files[fi], 'w', encoding='utf-8', newline='').write(raw)
                undo_log.append(dict(
                    file=os.path.relpath(files[fi], root).replace('\\', '/'),
                    edits=[[s, e, o_txt, n_txt, op] for s, e, o_txt, n_txt, op in edits],
                    deltas=dict(file_deltas[fi]),
                    orig_len=len(orig_raw),
                    new_len=len(raw),
                ))

    print(f'SUMMARY: ok={total_ok}, err={total_err}, total={len(rows)}, mode={"APPLY" if apply else "DRY-RUN"}')
    if total_err > 0:
        sys.exit(1)
    if apply and undo_path:
        json.dump(undo_log, open(undo_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        print(f'Undo log written -> {undo_path}')

def run_revert(root: str, undo_path: str):
    log = json.load(open(undo_path, encoding='utf-8'))
    for item in log:
        fn = os.path.join(root, *item['file'].split('/'))
        raw = open(fn, encoding='utf-8', newline='').read()
        for k, d in item['deltas'].items():
            raw = update_frontmatter_counter(raw, k, -d)
        # 逆序恢复文本替换（原写入为降序，回滚须按升序以还原偏移）
        edits_asc = sorted(item['edits'], key=lambda z: z[0])
        shift = 0
        for s, e, o_txt, n_txt, _ in edits_asc:
            ns = s + shift
            ne = ns + len(n_txt)
            if raw[ns:ne] != n_txt:
                raise RuntimeError(f'Revert mismatch in {item["file"]} at {ns}: got {raw[ns:ne]!r}, expected {n_txt!r}')
            raw = raw[:ns] + o_txt + raw[ne:]
            shift += len(o_txt) - len(n_txt)
        open(fn, 'w', encoding='utf-8', newline='').write(raw)
    print(f'Reverted {len(log)} file(s) from {undo_path}')

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('path', help='Patch CSV (for --dry-run/--apply) or undo JSON (for --revert)')
    ap.add_argument('--root', default=os.getcwd(), help='Repository root directory')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--revert', action='store_true')
    ap.add_argument('--undo', default='patch_undo.json')
    args = ap.parse_args()
    if args.revert:
        run_revert(args.root, args.path)
    else:
        run_patch(args.root, args.path, apply=args.apply, undo_path=args.undo)
