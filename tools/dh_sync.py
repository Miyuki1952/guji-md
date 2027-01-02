#!/usr/bin/env python3
"""数字人文外部开源权威数据源同步与编译引擎（仅 Python 标准库）。

支持一键拉取并本地整合以下 100% 开源合规权威数据库：
  1. Unicode Unihan (Unicode License v3)        — 汉字繁简/异体关系网、康熙/汉语大字典索引、中古/官话/粤语读音与释义
  2. CHISE / CJKVI IDS + OpenCC                 — 8.7 万+ 汉字表意文字描述序列 (IDS) 与标准简繁映射
  3. Harvard CBDB SQLite (CC BY-NC-SA 4.0)      — 哈佛中国历代人物传记资料库（64.9 万+ 历史人物、字号别称、官职、亲属交游、著述及 CHGIS 历史地理）
  4. DILA Authority Databases (CC BY-SA 3.0)    — 法鼓文理学院中华历代帝王年号与时间规范数据库

用法示例:
  python tools/dh_sync.py                       同步全部核心数据源并构建 .guji_cache/dh.db
  python tools/dh_sync.py --fetch-only          仅下载原始开源数据包至 .guji_cache/raw/
  python tools/dh_sync.py --compile-only        基于本地已下载数据包离线编译 .guji_cache/dh.db
  python tools/dh_sync.py --build-dist          同时重新生成仓库内置轻量权威表（tools/data/ 与 目录/）
  python tools/dh_sync.py --inspect             检查已下载数据源的表结构与字段详情
"""

import argparse
import collections
import csv
import gzip
import hashlib
import json
import pathlib
import re
import shutil
import sqlite3
import sys
import time
import urllib.request
import zipfile

R = pathlib.Path(__file__).resolve().parent.parent
CACHE_DIR = R / '.guji_cache'
RAW_DIR = CACHE_DIR / 'raw'
DH_DB = CACHE_DIR / 'dh.db'
DATA_DIR = R / 'tools' / 'data'
CAT_DIR = R / '目录'

URLS = {
    'unihan': 'https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip',
    'cbdb_meta': 'https://raw.githubusercontent.com/cbdb-project/cbdb_sqlite/master/latest.json',
    'cbdb_meta_fallback': 'https://huggingface.co/datasets/cbdb/cbdb-sqlite/resolve/main/latest.json',
    'cbdb_zip_fallback': 'https://huggingface.co/datasets/cbdb/cbdb-sqlite/resolve/main/latest.zip',
    'dila_time': 'https://raw.githubusercontent.com/DILA-edu/Authority-Databases/master/authority_time/SQL/authority_time_chinese.sql',
    'ids': 'https://raw.githubusercontent.com/cjkvi/cjkvi-ids/master/ids.txt',
    'opencc_st': 'https://raw.githubusercontent.com/BYVoid/OpenCC/master/data/dictionary/STCharacters.txt',
}

LOCAL_FALLBACKS = {
    'ids.txt': R / '精度提升专项' / 'aces' / 'ids.txt',
    'STCharacters.txt': R / '精度提升专项' / 'aces' / 'STCharacters.txt',
}

# Kanripo 朝代名 -> 兼容的 CBDB DYNASTIES.c_dy 集合
KANRIPO_DYNASTY_TO_CBDB = {
    '周': {1}, '先秦': {1}, '春秋': {1}, '戰國': {1}, '战国': {1},
    '秦': {1, 2, 61},
    '漢': {2, 83, 29, 46, 25}, '汉': {2, 83, 29, 46, 25},
    '西漢': {2, 83, 29}, '前漢': {2, 83, 29}, '西汉': {2, 83, 29},
    '新': {2, 83, 46},
    '東漢': {2, 83, 25}, '後漢': {2, 83, 25}, '东汉': {2, 83, 25}, '后汉': {2, 83, 25},
    '三國': {3, 26, 53, 42}, '三国': {3, 26, 53, 42},
    '魏': {3, 26, 30, 41, 40}, '曹魏': {3, 26},
    '蜀': {3, 53}, '蜀漢': {3, 53},
    '吳': {3, 42, 9, 36}, '吴': {3, 42, 9, 36}, '孫吳': {3, 42},
    '晉': {82, 23, 27}, '晋': {82, 23, 27},
    '西晉': {82, 23}, '西晋': {82, 23},
    '東晉': {82, 27}, '东晋': {82, 27},
    '六朝': {3, 26, 53, 42, 82, 23, 27, 4, 28, 32, 44, 37, 24, 30, 41, 40, 35, 31},
    '南北朝': {4, 28, 32, 44, 37, 24, 30, 41, 40, 35, 31, 68},
    '劉宋': {4, 28}, '刘宋': {4, 28}, '南朝宋': {4, 28},
    '南齊': {4, 32}, '蕭齊': {4, 32}, '南齐': {4, 32}, '齐': {4, 32, 35}, '齊': {4, 32, 35},
    '梁': {4, 44, 37, 68}, '南梁': {4, 44}, '蕭梁': {4, 44}, '西梁': {4, 37},
    '陳': {4, 24}, '陈': {4, 24}, '南陳': {4, 24},
    '北魏': {4, 30}, '元魏': {4, 30}, '後魏': {4, 30}, '后魏': {4, 30}, '拓跋魏': {4, 30},
    '東魏': {4, 41}, '西魏': {4, 40}, '北齊': {4, 35}, '北齐': {4, 35}, '北周': {4, 31},
    '前趙': {69}, '成漢': {70}, '前涼': {51}, '後趙': {64}, '前燕': {39},
    '前秦': {65}, '符秦': {65}, '苻秦': {65}, '後秦': {45}, '姚秦': {45}, '后秦': {45},
    '西燕': {76}, '後燕': {63}, '西秦': {72}, '乞伏秦': {72}, '後涼': {73},
    '南涼': {74}, '南燕': {50}, '西涼': {56}, '北涼': {62}, '北燕': {60}, '夏': {71},
    '隋': {5},
    '唐': {6, 77}, '唐初期': {6}, '唐中期': {6}, '唐後期': {6}, '盛唐': {6}, '晚唐': {6},
    '五代': {7, 34, 47, 48, 52, 49, 36, 75, 9, 8, 11, 38, 12, 13, 55, 10, 66},
    '後梁': {7, 34}, '後唐': {7, 47}, '後晉': {7, 48}, '後周': {7, 49},
    '前蜀': {7, 75}, '後蜀': {7, 8}, '南唐': {7, 10}, '吳越': {7, 11}, '南漢': {7, 13}, '北漢': {7, 66}, '閩': {7, 12},
    '宋': {15}, '北宋': {15}, '南宋': {15},
    '遼': {16}, '辽': {16}, '西夏': {78}, '金': {17}, '西遼': {59},
    '元': {18, 79}, '元初期': {18}, '元後期': {18},
    '明': {19, 80}, '明初期': {19}, '明後期': {19}, '南明': {19, 80},
    '清': {20}, '淸': {20}, '清初期': {20}, '清後期': {20},
    '民國': {21, 20}, '民国': {21, 20}, '近代': {20, 21},
    '高麗': {14}, '朝鮮': {84}, '新羅': {67},
}

# 跳过匿名/集体官修作者名
SKIP_AUTHORS = {
    '闕名', '缺名', '佚名', '不著撰人', '不詳', '未詳', '無名氏', '无名氏', '失名',
    '官修', '敕撰', '勅撰', '欽定', '钦定', '御製', '御制', '御定', '御纂',
    '眾家', '諸家', '群賢', '各家', '集體', '未知', '不著撰者',
}

# 作者名清洗正则
ROLE_SUFFIX_RE = re.compile(
    r'(?:等)?(?:奉敕|奉勅|奉旨|欽定|御定|御纂|重|增|續|補|輯|校|訂|評|點|箋|集|合|參)?'
    r'(?:撰|著|注|註|疏|纂|編|编|輯|辑|集|譯|译|校|訂|订|評|评|述|錄|录|修|纂修|重修|箋|釋|释|解|傳|传|輯注|集解|集注|正義|音義|補注|疏證|考證)$'
)
AUTHOR_PREFIX_RE = re.compile(r'^(?:釋|释|僧|沙門|沙门|比丘|道士|羽士|居士|清|明|元|宋|唐|隋|晉|漢|周|魏|吳|蜀|梁|陳|齊|遼|金|南宋|北宋|東晉|西晉|東漢|西漢|後漢|前漢)\s*')
PARENS_RE = re.compile(r'[\(（\[【][^\)）\]】]*[\)）\]】]')

# 通用书名（不能仅凭书名唯一匹配 CBDB）
GENERIC_TITLES = {
    '诗集', '文集', '诗文集', '全集', '遗集', '别集', '外集', '续集', '后集', '补遗',
    '奏议', '奏疏', '语录', '笔记', '随笔', '杂记', '年谱', '日记', '尺牍', '书札',
    '通志', '府志', '县志', '州志', '方志', '诗话', '词话', '易传', '易解', '易说',
    '诗传', '书传', '礼记', '论语', '孟子', '大学', '中庸', '春秋', '周易', '尚书',
    '诗经', '尔雅', '孝经', '老子', '庄子', '列子', '史记', '汉书', '后汉书', '三国志',
}


def setup_stdio():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: pathlib.Path, force: bool = False, label: str = '') -> pathlib.Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        mb = dest.stat().st_size / (1024 * 1024)
        print(f'[SKIP] {label or dest.name} 已存在 ({mb:.2f} MB): {dest}')
        return dest

    tmp = dest.with_suffix(dest.suffix + '.part')
    print(f'[FETCH] {label or dest.name} <- {url}')
    t0 = time.time()
    req = urllib.request.Request(url, headers={'User-Agent': 'guji-md-dh-sync/1.0'})
    with urllib.request.urlopen(req, timeout=180) as resp:
        total = resp.headers.get('Content-Length')
        total_int = int(total) if total and total.isdigit() else 0
        done = 0
        last_log = t0
        with open(tmp, 'wb') as out:
            while True:
                buf = resp.read(256 * 1024)
                if not buf:
                    break
                out.write(buf)
                done += len(buf)
                now = time.time()
                if now - last_log >= 3.0:
                    if total_int:
                        pct = done * 100.0 / total_int
                        print(f'  ... {done / (1024 * 1024):.1f} / {total_int / (1024 * 1024):.1f} MB ({pct:.1f}%)', flush=True)
                    else:
                        print(f'  ... {done / (1024 * 1024):.1f} MB', flush=True)
                    last_log = now
    tmp.replace(dest)
    dt = time.time() - t0
    mb = dest.stat().st_size / (1024 * 1024)
    print(f'[OK] {label or dest.name}: {mb:.2f} MB ({dt:.1f}s)')
    return dest


def fetch_sources(sources: set, force: bool = False):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {}
    manifest_path = RAW_DIR / 'manifest.json'
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        except Exception:
            manifest = {}

    if 'unihan' in sources:
        dest = RAW_DIR / 'Unihan.zip'
        download_file(URLS['unihan'], dest, force=force, label='Unicode Unihan.zip')
        manifest['unihan'] = {'file': dest.name, 'size': dest.stat().st_size, 'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}

    if 'ids' in sources:
        for fname, key in (('ids.txt', 'ids'), ('STCharacters.txt', 'opencc_st')):
            dest = RAW_DIR / fname
            local_src = LOCAL_FALLBACKS.get(fname)
            if not dest.exists() and local_src and local_src.exists() and not force:
                shutil.copy2(local_src, dest)
                print(f'[LOCAL] 复制本地已有 {fname} ({dest.stat().st_size / 1024:.1f} KB)')
            else:
                download_file(URLS[key], dest, force=force, label=fname)
        manifest['ids'] = {'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}

    if 'dila' in sources:
        dest = RAW_DIR / 'authority_time_chinese.sql'
        download_file(URLS['dila_time'], dest, force=force, label='DILA authority_time_chinese.sql')
        manifest['dila_time'] = {'file': dest.name, 'size': dest.stat().st_size, 'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}

    if 'cbdb' in sources:
        meta_path = RAW_DIR / 'cbdb_latest.json'
        try:
            download_file(URLS['cbdb_meta'], meta_path, force=force, label='CBDB latest.json')
        except Exception:
            download_file(URLS['cbdb_meta_fallback'], meta_path, force=force, label='CBDB latest.json (HF)')
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        zip_url = meta.get('huggingface_url') or URLS['cbdb_zip_fallback']
        zip_dest = RAW_DIR / 'cbdb_latest.zip'
        download_file(zip_url, zip_dest, force=force, label=f"Harvard CBDB ({meta.get('sqlite_filename', 'latest.zip')})")

        db_dest = RAW_DIR / 'cbdb.sqlite3'
        expected_sha = meta.get('sha256', '')
        need_extract = force or not db_dest.exists()
        if not need_extract and expected_sha:
            actual_sha = sha256_file(db_dest)
            if actual_sha.lower() != expected_sha.lower():
                print('[WARN] 本地 cbdb.sqlite3 SHA256 不匹配，重新解压')
                need_extract = True
        if need_extract:
            print(f'[EXTRACT] 正在解压 {zip_dest.name} -> {db_dest.name} ...', flush=True)
            with zipfile.ZipFile(zip_dest, 'r') as zf:
                db_members = [n for n in zf.namelist() if n.lower().endswith(('.sqlite3', '.sqlite', '.db'))]
                if not db_members:
                    raise RuntimeError(f'CBDB 压缩包内未找到 SQLite 文件: {zf.namelist()}')
                member = db_members[0]
                tmp_db = db_dest.with_suffix('.part')
                with zf.open(member) as src, open(tmp_db, 'wb') as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
                tmp_db.replace(db_dest)
            actual_sha = sha256_file(db_dest)
            if expected_sha and actual_sha.lower() != expected_sha.lower():
                print(f'[WARN] SHA256 校验差异: expected={expected_sha[:16]}... actual={actual_sha[:16]}...')
            else:
                print(f'[VERIFY OK] CBDB SQLite SHA256 校验通过 ({db_dest.stat().st_size / (1024 * 1024):.1f} MB)')
        manifest['cbdb'] = {
            'sqlite_filename': meta.get('sqlite_filename', ''),
            'generated_at_utc': meta.get('generated_at_utc', ''),
            'sha256': expected_sha,
            'fetched_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        }

    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'[FETCH DONE] 清单已更新: {manifest_path}')


# ============================================================================
# 1. Unihan + CHISE IDS + OpenCC + 异体归一表 编译
# ============================================================================

def _parse_u_list(val: str) -> list:
    out = []
    for tok in val.split():
        code = tok.split('<', 1)[0]
        if code.startswith('U+'):
            try:
                out.append(chr(int(code[2:], 16)))
            except ValueError:
                pass
    return out


def compile_unihan_and_variants(build_dist: bool = False):
    t0 = time.time()
    unihan_zip = RAW_DIR / 'Unihan.zip'
    if not unihan_zip.exists():
        raise FileNotFoundError(f'缺少 {unihan_zip}，请先运行 python tools/dh_sync.py --fetch-only')

    chars = {}  # ch -> dict

    def get_rec(ch):
        rec = chars.get(ch)
        if rec is None:
            rec = {}
            chars[ch] = rec
        return rec

    wanted_files = {
        'Unihan_Variants.txt',
        'Unihan_Readings.txt',
        'Unihan_IRGSources.txt',
        'Unihan_DictionaryIndices.txt',
    }
    wanted_fields = {
        'kTraditionalVariant', 'kSimplifiedVariant', 'kZVariant',
        'kSemanticVariant', 'kSpecializedSemanticVariant', 'kCompatibilityVariant',
        'kMandarin', 'kHanyuPinyin', 'kCantonese', 'kTang', 'kFanqie', 'kDefinition',
        'kRSUnicode', 'kTotalStrokes', 'kKangXi', 'kHanYu', 'kSBGY',
    }

    with zipfile.ZipFile(unihan_zip, 'r') as zf:
        for fname in sorted(wanted_files):
            if fname not in zf.namelist():
                continue
            with zf.open(fname) as f:
                for raw in f:
                    if not raw or raw.startswith(b'#'):
                        continue
                    line = raw.decode('utf-8', errors='replace').rstrip('\r\n')
                    if not line:
                        continue
                    parts = line.split('\t')
                    if len(parts) < 3:
                        continue
                    cp_str, field, val = parts[0], parts[1], parts[2]
                    if field not in wanted_fields or not cp_str.startswith('U+'):
                        continue
                    try:
                        ch = chr(int(cp_str[2:], 16))
                    except ValueError:
                        continue
                    get_rec(ch)[field] = val

    # 加载 CHISE / CJKVI IDS
    ids_path = RAW_DIR / 'ids.txt'
    if not ids_path.exists() and LOCAL_FALLBACKS['ids.txt'].exists():
        ids_path = LOCAL_FALLBACKS['ids.txt']
    ids_count = 0
    if ids_path.exists():
        with open(ids_path, encoding='utf-8', errors='replace') as f:
            for line in f:
                if not line or line.startswith('#'):
                    continue
                parts = line.rstrip('\r\n').split('\t')
                if len(parts) < 3:
                    continue
                ch = parts[1]
                if len(ch) != 1:
                    continue
                # 优先取无地区后缀或含 G/T 的第一个拆解式
                best = None
                for cand in parts[2:]:
                    cand = cand.strip()
                    if not cand or cand.startswith('*'):
                        continue
                    cleaned = re.sub(r'\[[A-Z]+\]$', '', cand).strip()
                    if not cleaned:
                        continue
                    if best is None:
                        best = cleaned
                    if '[G' in cand or '[' not in cand:
                        best = cleaned
                        break
                if best and best != ch:
                    get_rec(ch)['ids'] = best
                    ids_count += 1

    # 加载 OpenCC STCharacters.txt
    st_path = RAW_DIR / 'STCharacters.txt'
    if not st_path.exists() and LOCAL_FALLBACKS['STCharacters.txt'].exists():
        st_path = LOCAL_FALLBACKS['STCharacters.txt']
    opencc_s2t = {}
    opencc_t2s = {}
    if st_path.exists():
        with open(st_path, encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                parts = line.split('\t')
                if len(parts) < 2 or len(parts[0]) != 1:
                    continue
                s = parts[0]
                ts = [x for x in parts[1].split() if len(x) == 1]
                if ts:
                    opencc_s2t[s] = ts
                    for t in ts:
                        opencc_t2s.setdefault(t, []).append(s)

    # 加载仓库 异体归一表.csv 与 nofold.json
    nofold = set()
    nf_path = R / 'tools' / 'build' / 'nofold.json'
    if nf_path.exists():
        nofold = set(json.loads(nf_path.read_text(encoding='utf-8')))

    repo_fold = {}
    rf_path = CAT_DIR / '异体归一表.csv'
    if rf_path.exists():
        with open(rf_path, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                a, b = r.get('字', ''), r.get('归一为', '')
                if len(a) == 1 and len(b) == 1 and a != b:
                    repo_fold[a] = b

    # 构建精准 1-hop 异体/简繁邻域图（避免传递闭包雪球污染！）
    strict_adj = collections.defaultdict(set)
    broad_adj = collections.defaultdict(set)
    t2s_map = {}

    def add_edge(adj, a, b):
        if a != b and len(a) == 1 and len(b) == 1:
            adj[a].add(b)
            adj[b].add(a)

    for ch, rec in chars.items():
        # kSimplifiedVariant: ch(繁) -> s(简)
        s_vars = _parse_u_list(rec.get('kSimplifiedVariant', ''))
        t_vars = _parse_u_list(rec.get('kTraditionalVariant', ''))
        z_vars = _parse_u_list(rec.get('kZVariant', ''))
        c_vars = _parse_u_list(rec.get('kCompatibilityVariant', ''))
        sem_vars = _parse_u_list(rec.get('kSemanticVariant', '')) + _parse_u_list(rec.get('kSpecializedSemanticVariant', ''))

        if s_vars:
            t2s_map[ch] = s_vars[0]
        for v in s_vars:
            add_edge(strict_adj, ch, v)
            add_edge(broad_adj, ch, v)
        for v in t_vars:
            if v not in t2s_map:
                t2s_map[v] = ch
            add_edge(strict_adj, ch, v)
            add_edge(broad_adj, ch, v)
        for v in z_vars:
            add_edge(strict_adj, ch, v)
            add_edge(broad_adj, ch, v)
        for v in c_vars:
            add_edge(strict_adj, ch, v)
            add_edge(broad_adj, ch, v)
        for v in sem_vars:
            add_edge(broad_adj, ch, v)

    # 合并 OpenCC STCharacters（优先保证标准繁->简映射精准）
    for t, ss in opencc_t2s.items():
        t2s_map[t] = ss[0]
        for s in ss:
            add_edge(strict_adj, t, s)
            add_edge(broad_adj, t, s)

    # 保护古籍专名/年号高频字不被一简对多繁误折（如 乾隆 不折成 干隆）
    for keep_ch in ('乾', '鍾', '覆', '藉', '夥'):
        t2s_map.pop(keep_ch, None)

    # 合并 仓库异体归一表（strict 排除 nofold 敏感专名用字，broad 全收）
    for a, b in repo_fold.items():
        if a not in t2s_map and a not in nofold:
            t2s_map[a] = b
        add_edge(broad_adj, a, b)
        if a not in nofold and b not in nofold:
            add_edge(strict_adj, a, b)

    # 专门用于人名/书名/地名匹配的 Z-variant 规范映射（如 愼->慎、淸->清、爲->为、眞->真、巖->岩）
    z_norm_map = dict(t2s_map)
    for ch, rec in chars.items():
        if ch in z_norm_map:
            continue
        for zv in _parse_u_list(rec.get('kZVariant', '')) + _parse_u_list(rec.get('kCompatibilityVariant', '')):
            target = t2s_map.get(zv, zv)
            # 优先映射到编码更小/更常用的 BMP 汉字
            if ord(target) < ord(ch) and 0x4E00 <= ord(target) <= 0x9FFF:
                z_norm_map[ch] = target
                break
    for k, v in (('愼', '慎'), ('淸', '清'), ('爲', '为'), ('眞', '真'), ('羣', '群'), ('巖', '岩'), ('衞', '卫'), ('說', '说'), ('畧', '略'), ('峯', '峰'), ('邨', '村'), ('牀', '床'), ('敍', '叙'), ('啓', '启'), ('藴', '蕴')):
        z_norm_map[k] = v

    # 序列化紧凑字典
    strict_out = {k: ''.join(sorted(v)) for k, v in strict_adj.items() if v}
    broad_extra = {}
    for k, v in broad_adj.items():
        extra = v - strict_adj.get(k, set())
        if extra:
            broad_extra[k] = ''.join(sorted(extra))

    variants_payload = {
        'meta': {
            'sources': ['Unicode Unihan', 'OpenCC STCharacters', 'guji-md 异体归一表'],
            'strict_chars': len(strict_out),
            'broad_extra_chars': len(broad_extra),
            't2s_chars': len(t2s_map),
            'nofold_chars': len(nofold),
            'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        },
        't2s': t2s_map,
        'strict': strict_out,
        'broad_extra': broad_extra,
    }

    if build_dist:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        var_path = DATA_DIR / 'variants.json.gz'
        with gzip.open(var_path, 'wt', encoding='utf-8', compresslevel=9) as f:
            json.dump(variants_payload, f, ensure_ascii=False, separators=(',', ':'))

        dict_path = DATA_DIR / 'char_dict.tsv.gz'
        written = 0
        with gzip.open(dict_path, 'wt', encoding='utf-8', compresslevel=9, newline='') as f:
            f.write('char\tcp\trs\tstrokes\tmandarin\tcantonese\ttang\tfanqie\tkangxi\thanyu\tsbgy\tids\tvariants\tdefinition\n')
            for ch in sorted(chars.keys(), key=ord):
                rec = chars[ch]
                cp = f'U+{ord(ch):04X}'
                rs = rec.get('kRSUnicode', '').split()[0] if rec.get('kRSUnicode') else ''
                strokes = rec.get('kTotalStrokes', '').split()[0] if rec.get('kTotalStrokes') else ''
                mandarin = rec.get('kMandarin', '')
                if not mandarin and rec.get('kHanyuPinyin'):
                    # 格式 10001.010:yī -> 取去重读音
                    pys = []
                    for blk in rec['kHanyuPinyin'].split():
                        if ':' in blk:
                            for py in blk.split(':', 1)[1].split(','):
                                if py and py not in pys:
                                    pys.append(py)
                    mandarin = ' '.join(pys[:4])
                cantonese = rec.get('kCantonese', '')
                tang = rec.get('kTang', '')
                fanqie = rec.get('kFanqie', '')
                kangxi = rec.get('kKangXi', '').split()[0] if rec.get('kKangXi') else ''
                hanyu = rec.get('kHanYu', '').split()[0] if rec.get('kHanYu') else ''
                sbgy = rec.get('kSBGY', '').split()[0] if rec.get('kSBGY') else ''
                ids_str = rec.get('ids', '')

                vtags = []
                for prefix, fld in (('T', 'kTraditionalVariant'), ('S', 'kSimplifiedVariant'), ('Z', 'kZVariant'), ('Sem', 'kSemanticVariant')):
                    vs = _parse_u_list(rec.get(fld, ''))
                    if vs:
                        vtags.append(prefix + ':' + ''.join(dict.fromkeys(vs)))
                var_str = '|'.join(vtags)
                defn = rec.get('kDefinition', '').replace('\t', ' ').replace('\n', ' ').replace('\r', ' ')
                row = [ch, cp, rs, strokes, mandarin, cantonese, tang, fanqie, kangxi, hanyu, sbgy, ids_str, var_str, defn]
                f.write('\t'.join(row) + '\n')
                written += 1

        v_kb = var_path.stat().st_size / 1024
        d_mb = dict_path.stat().st_size / (1024 * 1024)
        print(f'[UNIHAN OK] chars={written:,} | ids={ids_count:,} | strict_variants={len(strict_out):,} | t2s={len(t2s_map):,} | {var_path.name}={v_kb:.0f} KB | {dict_path.name}={d_mb:.2f} MB | {time.time()-t0:.1f}s')

    return variants_payload, chars, z_norm_map


def make_t2s_func(t2s_map: dict):
    trans = str.maketrans(t2s_map)
    return lambda s: s.translate(trans) if s else ''


# ============================================================================
# 2. DILA Time Authority + CBDB NIAN_HAO 历代年号编译
# ============================================================================

def _jdn_to_year(jdn: int) -> int:
    """将儒略日数 (JDN) 转为历史纪年（无公元 0 年：-140 表示公元前 140 年，1056 表示公元 1056 年）。"""
    # 1582-10-15 对应 JDN 2299161；之前用儒略历，之后用格里高利历
    if jdn < 2299161:
        b = 0
        c = jdn + 32082
    else:
        a = jdn + 32044
        b = (4 * a + 3) // 146097
        c = a - (146097 * b) // 4
    d = (4 * c + 3) // 1461
    e = c - (1461 * d) // 4
    m = (5 * e + 2) // 153
    astro_year = 100 * b + d - 4800 + (m // 10)
    # 转换天文年（含 0）到历史纪年（公元前 1 年 = -1）
    return astro_year if astro_year > 0 else astro_year - 1


def _parse_mysql_inserts(sql_text: str, table_name: str):
    """纯标准库 MySQL INSERT INTO `table` VALUES (...),(...); 状态机解析器。"""
    prefix = f'INSERT INTO `{table_name}` VALUES '
    rows = []
    for line in sql_text.splitlines():
        if not line.startswith(prefix):
            continue
        s = line[len(prefix):].rstrip()
        if s.endswith(';'):
            s = s[:-1]
        i = 0
        n = len(s)
        while i < n:
            if s[i] == '(':
                i += 1
                row = []
                while i < n:
                    while i < n and s[i] == ' ':
                        i += 1
                    if i < n and s[i] == "'":
                        i += 1
                        buf = []
                        while i < n:
                            ch = s[i]
                            if ch == '\\' and i + 1 < n:
                                nxt = s[i + 1]
                                if nxt == 'n':
                                    buf.append('\n')
                                elif nxt == 'r':
                                    buf.append('\r')
                                elif nxt == 't':
                                    buf.append('\t')
                                else:
                                    buf.append(nxt)
                                i += 2
                            elif ch == "'":
                                i += 1
                                break
                            else:
                                buf.append(ch)
                                i += 1
                        row.append(''.join(buf))
                    else:
                        j = i
                        while j < n and s[j] not in ',)':
                            j += 1
                        tok = s[i:j].strip()
                        if tok.upper() == 'NULL':
                            row.append(None)
                        else:
                            try:
                                row.append(int(tok))
                            except ValueError:
                                row.append(tok)
                        i = j
                    if i < n and s[i] == ',':
                        i += 1
                    elif i < n and s[i] == ')':
                        i += 1
                        break
                rows.append(row)
            else:
                i += 1
    return rows


def compile_reigns(t2s, build_dist: bool = False):
    t0 = time.time()
    dila_sql = RAW_DIR / 'authority_time_chinese.sql'
    cbdb_db = RAW_DIR / 'cbdb.sqlite3'

    dila_records = []
    if dila_sql.exists():
        sql_text = dila_sql.read_text(encoding='utf-8', errors='replace')
        # 1. 朝代名 (language_id == 1 正體中文, ranking 最小优先)
        dy_names = {}
        for dy_id, name, rank, lang in _parse_mysql_inserts(sql_text, 't_dynasty_names'):
            if lang == 1 and (dy_id not in dy_names or rank < dy_names[dy_id][0]):
                dy_names[dy_id] = (rank, name)

        # 2. 帝王 -> 朝代 & 帝王名
        emp_dy = {emp_id: dy_id for emp_id, dy_id in _parse_mysql_inserts(sql_text, 't_emperor')}
        emp_names = {}
        for emp_id, name, rank, lang in _parse_mysql_inserts(sql_text, 't_emperor_names'):
            if lang == 1 and (emp_id not in emp_names or rank < emp_names[emp_id][0]):
                emp_names[emp_id] = (rank, name)

        # 3. 年号 -> 帝王 & 年号名
        era_emp = {era_id: emp_id for era_id, emp_id in _parse_mysql_inserts(sql_text, 't_era')}
        era_names = {}
        for era_id, name, rank, lang in _parse_mysql_inserts(sql_text, 't_era_names'):
            if lang == 1 and (era_id not in era_names or rank < era_names[era_id][0]):
                era_names[era_id] = (rank, name)

        # 4. 聚合 t_month 得到每个年号的起止西元年份与最大年号年数
        # t_month: id, year, month, month_name, leap_month, era_id, first, last, ganzhi, start_from, status, eclipse
        era_stats = {}
        for r in _parse_mysql_inserts(sql_text, 't_month'):
            if len(r) < 8:
                continue
            yr_num, era_id, first_jd, last_jd = r[1], r[5], r[6], r[7]
            if era_id is None or first_jd is None:
                continue
            st = era_stats.get(era_id)
            if st is None:
                era_stats[era_id] = [first_jd, last_jd or first_jd, yr_num or 1, yr_num or 1]
            else:
                if first_jd < st[0]:
                    st[0] = first_jd
                if (last_jd or first_jd) > st[1]:
                    st[1] = last_jd or first_jd
                if yr_num is not None:
                    if yr_num < st[2]:
                        st[2] = yr_num
                    if yr_num > st[3]:
                        st[3] = yr_num

        for era_id, (min_jd, max_jd, min_yr, max_yr) in era_stats.items():
            era_trad = era_names.get(era_id, (99, ''))[1].strip()
            if not era_trad or era_trad in ('無年號', '无年号', '未詳'):
                continue
            emp_id = era_emp.get(era_id)
            emp_name = emp_names.get(emp_id, (99, ''))[1].strip() if emp_id else ''
            dy_id = emp_dy.get(emp_id) if emp_id else None
            dy_name = dy_names.get(dy_id, (99, ''))[1].strip() if dy_id else ''
            # 取年号元年正月的典型公元年：避免农历岁末跨入次年1月造成 end_year +1 虚高
            # 简单校验：start_year 按首个首月后 45 天（大约在农历二三月，必落于该农历年主体公元年）
            start_yr = _jdn_to_year(min_jd + 40)
            end_yr = _jdn_to_year(max_jd - 40) if max_jd - min_jd > 80 else _jdn_to_year((min_jd + max_jd) // 2)
            if end_yr < start_yr:
                end_yr = start_yr
            # 若 max_yr - min_yr + 1 与西元年跨度吻合，以 start_yr + (max_yr - min_yr) 校准
            span = max_yr - min_yr
            if 0 <= span <= 70:
                calc_end = start_yr + span
                if start_yr < 0 and calc_end >= 0:
                    calc_end += 1  # 跳过无公元 0 年
                if abs(calc_end - end_yr) <= 1:
                    end_yr = calc_end
            dila_records.append({
                'dynasty': dy_name,
                'emperor': emp_name,
                'era_trad': era_trad,
                'era_simp': t2s(era_trad),
                'start_year': start_yr,
                'end_year': end_yr,
                'max_reign_year': max_yr,
                'source': 'DILA',
                'cbdb_id': '',
                'dila_id': str(era_id),
            })

    # 合并 CBDB NIAN_HAO
    cbdb_rows = []
    if cbdb_db.exists():
        conn = sqlite3.connect(str(cbdb_db))
        for nh_id, c_dy, dy_chn, nh_chn, nh_pin, fy, ly in conn.execute(
            'SELECT c_nianhao_id, c_dy, c_dynasty_chn, c_nianhao_chn, c_nianhao_pin, c_firstyear, c_lastyear FROM NIAN_HAO WHERE c_nianhao_id > 0'
        ):
            if not nh_chn or nh_chn in ('未詳', '無年號') or fy is None:
                continue
            cbdb_rows.append({
                'cbdb_id': str(nh_id),
                'dynasty': (dy_chn or '').strip(),
                'era_trad': nh_chn.strip(),
                'era_simp': t2s(nh_chn.strip()),
                'start_year': int(fy),
                'end_year': int(ly) if ly is not None else int(fy),
            })
        conn.close()

    # 交叉归并：DILA 有精确帝王名 + 覆盖更全，用 CBDB 补充 ID 与任何遗漏项
    merged = list(dila_records)
    idx_by_era = collections.defaultdict(list)
    for rec in merged:
        idx_by_era[rec['era_simp']].append(rec)

    cbdb_matched = 0
    cbdb_added = 0
    for cr in cbdb_rows:
        hit = None
        for cand in idx_by_era.get(cr['era_simp'], []):
            if abs(cand['start_year'] - cr['start_year']) <= 2:
                hit = cand
                break
        if hit is not None:
            hit['cbdb_id'] = cr['cbdb_id']
            hit['source'] = 'CBDB+DILA'
            # CBDB 的起止年是人工精校的，优先作为基准（除明显异常外）
            if abs(hit['start_year'] - cr['start_year']) <= 1:
                hit['start_year'] = cr['start_year']
            if abs(hit['end_year'] - cr['end_year']) <= 1:
                hit['end_year'] = cr['end_year']
            cbdb_matched += 1
        else:
            span = cr['end_year'] - cr['start_year'] + 1
            if cr['start_year'] < 0 < cr['end_year']:
                span -= 1
            rec = {
                'dynasty': cr['dynasty'],
                'emperor': '',
                'era_trad': cr['era_trad'],
                'era_simp': cr['era_simp'],
                'start_year': cr['start_year'],
                'end_year': cr['end_year'],
                'max_reign_year': max(1, span),
                'source': 'CBDB',
                'cbdb_id': cr['cbdb_id'],
                'dila_id': '',
            }
            merged.append(rec)
            idx_by_era[rec['era_simp']].append(rec)
            cbdb_added += 1

    merged.sort(key=lambda r: (r['start_year'], r['end_year'], r['dynasty'], r['era_trad']))

    if build_dist:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        out_tsv = DATA_DIR / 'reigns.tsv'
        cols = ['dynasty', 'emperor', 'era_trad', 'era_simp', 'start_year', 'end_year', 'max_reign_year', 'source', 'cbdb_id', 'dila_id']
        with open(out_tsv, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols, delimiter='\t', lineterminator='\n')
            w.writeheader()
            w.writerows(merged)
        print(f'[REIGNS OK] total={len(merged):,} (DILA={len(dila_records):,}, CBDB_merged={cbdb_matched:,}, CBDB_added={cbdb_added:,}) -> {out_tsv.name} ({out_tsv.stat().st_size/1024:.1f} KB) | {time.time()-t0:.1f}s')

    return merged


# ============================================================================
# 3. CBDB 人物书目关联 + CHGIS 历史地理方志索引 + 统一 dh.db 构建
# ============================================================================

def _norm_title(title: str, t2s) -> str:
    s = t2s(title or '')
    s = PARENS_RE.sub('', s)
    s = re.sub(r'[\s·・\-—_：:《》「」『』、，。\.]+', '', s)
    return s


def _clean_author_candidates(raw_author: str, t2s) -> list:
    if not raw_author:
        return []
    s = raw_author.strip()
    s = PARENS_RE.sub('', s).strip()
    if not s:
        return []
    # 拆分多作者
    parts = re.split(r'[、，,;；/|]+', s)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        # 反复剥离末尾撰/注/疏/编/译等词
        for _ in range(3):
            np = ROLE_SUFFIX_RE.sub('', p).strip()
            if np == p:
                break
            p = np
        # 处理空格分隔（如 "宋 蘇軾" 或 "蘇軾 撰"）
        sub = [x for x in p.split() if x]
        if len(sub) == 2 and sub[0] in KANRIPO_DYNASTY_TO_CBDB:
            p = sub[1]
        elif len(sub) > 1:
            for item in sub:
                item = ROLE_SUFFIX_RE.sub('', item).strip()
                if 2 <= len(item) <= 5 and item not in SKIP_AUTHORS:
                    out.append(item)
            continue
        if p in SKIP_AUTHORS or t2s(p) in SKIP_AUTHORS:
            continue
        # 处理清/明帝王庙号+名（如 高宗弘曆 -> 弘曆 / 愛新覺羅弘曆）
        emp_m = re.match(r'^(?:太祖|太宗|世祖|聖祖|圣祖|世宗|高宗|仁宗|宣宗|文宗|穆宗|德宗|成祖|英宗|憲宗|宪宗|孝宗|武宗|神宗|光宗|熹宗|思宗)([\u4e00-\u9fff]{2,3})$', p)
        if emp_m:
            out.append(emp_m.group(1))
            out.append('愛新覺羅' + emp_m.group(1))
        # 尝试保留原名与去朝代/释僧前缀名
        if 2 <= len(p) <= 6:
            out.append(p)
        stripped = AUTHOR_PREFIX_RE.sub('', p).strip()
        if stripped and stripped != p and 2 <= len(stripped) <= 6 and stripped not in SKIP_AUTHORS:
            out.append(stripped)
        if p.startswith('納喇') and len(p) >= 4:
            out.append('納蘭' + p[2:])
    return list(dict.fromkeys(out))


def compile_cbdb_and_dh_db(t2s, reigns: list, build_dist: bool = False):
    t0 = time.time()
    cbdb_db = RAW_DIR / 'cbdb.sqlite3'
    if not cbdb_db.exists():
        raise FileNotFoundError(f'缺少 {cbdb_db}，请先运行 python tools/dh_sync.py --fetch-only')

    src = sqlite3.connect(str(cbdb_db))
    src.row_factory = None

    print('[CBDB] 读取核心编码表与 64.9 万+ 人物传记...', flush=True)
    dy_map = {}  # c_dy -> (chn, start, end)
    for c_dy, dy_chn, st, en in src.execute('SELECT c_dy, c_dynasty_chn, c_start, c_end FROM DYNASTIES'):
        dy_map[c_dy] = ((dy_chn or '').strip(), st, en)

    alt_type_map = {r[0]: (r[1] or '').strip() for r in src.execute('SELECT c_name_type_code, c_name_type_desc_chn FROM ALTNAME_CODES')}
    role_map = {r[0]: (r[1] or '').strip() for r in src.execute('SELECT c_role_id, c_role_desc_chn FROM TEXT_ROLE_CODES')}
    office_code_map = {r[0]: (r[1] or '').strip() for r in src.execute('SELECT c_office_id, c_office_chn FROM OFFICE_CODES')}
    kin_code_map = {r[0]: (r[1] or '').strip() for r in src.execute('SELECT c_kincode, c_kinrel_chn FROM KINSHIP_CODES')}
    assoc_code_map = {r[0]: (r[1] or '').strip() for r in src.execute('SELECT c_assoc_code, c_assoc_desc_chn FROM ASSOC_CODES')}

    # 读取历史地名 ADDR_CODES & ADDR_BELONGS_DATA
    addr_info = {}  # c_addr_id -> tuple
    for r in src.execute(
        'SELECT c_addr_id, c_name_chn, c_admin_type, c_firstyear, c_lastyear, x_coord, y_coord, c_alt_names '
        'FROM ADDR_CODES WHERE c_addr_id > 0'
    ):
        aid, n_chn, atype, fy, ly, x, y, alts = r
        n_chn = (n_chn or '').strip()
        if not n_chn or n_chn.startswith('['):
            continue
        addr_info[aid] = (n_chn, t2s(n_chn), (atype or '').strip(), fy, ly, x, y, (alts or '').strip())

    # 取每个地名最近/最核心的上级辖区
    addr_parent = {}
    for aid, pid, fy, ly in src.execute('SELECT c_addr_id, c_belongs_to, c_firstyear, c_lastyear FROM ADDR_BELONGS_DATA WHERE c_addr_id > 0 AND c_belongs_to > 0'):
        if aid not in addr_parent and pid in addr_info:
            addr_parent[aid] = (pid, addr_info[pid][0])

    # 读取人物主表 BIOG_MAIN
    persons = {}  # pid -> dict
    name_to_pids = collections.defaultdict(list)  # simp_name -> [pid...]
    for r in src.execute(
        'SELECT c_personid, c_name_chn, c_name, c_dy, c_birthyear, c_deathyear, c_index_year, c_female, c_index_addr_id, c_notes '
        'FROM BIOG_MAIN WHERE c_personid > 0'
    ):
        pid, name_trad, pinyin, c_dy, by, dy_yr, idx_yr, fem, addr_id, notes = r
        name_trad = (name_trad or '').strip()
        if not name_trad or name_trad in ('未詳', '[未詳]'):
            continue
        name_simp = t2s(name_trad)
        dy_chn, dy_st, dy_en = dy_map.get(c_dy, ('', None, None))
        a = addr_info.get(addr_id)
        native_place = a[0] if a else ''
        lon = a[5] if a else None
        lat = a[6] if a else None
        persons[pid] = {
            'pid': pid,
            'name_trad': name_trad,
            'name_simp': name_simp,
            'pinyin': (pinyin or '').strip(),
            'c_dy': c_dy,
            'dynasty': dy_chn,
            'dy_start': dy_st,
            'dy_end': dy_en,
            'birth_year': by if by and by != 0 else None,
            'death_year': dy_yr if dy_yr and dy_yr != 0 else None,
            'index_year': idx_yr if idx_yr and idx_yr != 0 else None,
            'female': 1 if fem else 0,
            'native_place': native_place,
            'native_addr_id': addr_id if a else None,
            'lon': lon,
            'lat': lat,
            'notes': (notes or '').strip()[:300],
        }
        name_to_pids[name_simp].append(pid)

    # 读取字号别称 ALTNAME_DATA
    alt_to_pids = collections.defaultdict(list)
    pid_altnames = collections.defaultdict(list)  # pid -> [(alt_trad, alt_type)]
    altnames_rows = []
    for pid, alt_chn, type_code in src.execute(
        'SELECT c_personid, c_alt_name_chn, c_alt_name_type_code FROM ALTNAME_DATA WHERE c_personid > 0'
    ):
        if pid not in persons or not alt_chn:
            continue
        alt_trad = alt_chn.strip()
        if not alt_trad or alt_trad.startswith('(') and '+' in alt_trad:
            continue
        alt_simp = t2s(alt_trad)
        atype = alt_type_map.get(type_code, '')
        altnames_rows.append((pid, alt_trad, alt_simp, atype))
        if len(pid_altnames[pid]) < 12 and alt_trad not in [x[0] for x in pid_altnames[pid]]:
            pid_altnames[pid].append((alt_trad, atype))
        # 字(4)/号(5)/别名(3)/谥号(6)/法号(19)/道号(20) 用于关联
        if type_code in (3, 4, 5, 6, 11, 19, 20) and 2 <= len(alt_simp) <= 5:
            alt_to_pids[alt_simp].append(pid)

    # 读取 CBDB 书目 TEXT_CODES & BIOG_TEXT_DATA
    text_info = {}  # text_id -> (title_trad, title_simp, title_norm, year)
    for tid, t_chn, t_yr in src.execute('SELECT c_textid, c_title_chn, c_text_year FROM TEXT_CODES WHERE c_textid > 0'):
        t_chn = (t_chn or '').strip()
        if not t_chn or t_chn in ('未知', '未詳'):
            continue
        text_info[tid] = (t_chn, t2s(t_chn), _norm_title(t_chn, t2s), t_yr if t_yr and t_yr > 0 else None)

    pid_texts = collections.defaultdict(set)  # pid -> set(title_norm)
    title_to_author_pids = collections.defaultdict(set)  # title_norm -> set(pid)
    person_texts_rows = []
    for tid, pid, role_id, yr in src.execute(
        'SELECT c_textid, c_personid, c_role_id, c_year FROM BIOG_TEXT_DATA WHERE c_personid > 0 AND c_textid > 0'
    ):
        if pid not in persons or tid not in text_info:
            continue
        t_trad, t_simp, t_norm, t_yr = text_info[tid]
        r_chn = role_map.get(role_id, '')
        y = yr if yr and yr > 0 else t_yr
        person_texts_rows.append((pid, tid, t_trad, t_simp, r_chn, y))
        if t_norm:
            pid_texts[pid].add(t_norm)
            if role_id in (0, 1, 2, 3, 7, 8, 9):
                title_to_author_pids[t_norm].add(pid)

    # 计算每位人物在 CBDB 中的显著度（著述数 + 历官数 + 字号数，仅用于同朝同名消歧）
    office_cnt = collections.Counter()
    offices_rows = []
    for pid, oid, fy, ly, c_dy in src.execute(
        'SELECT c_personid, c_office_id, c_firstyear, c_lastyear, c_dy FROM POSTED_TO_OFFICE_DATA WHERE c_personid > 0 AND c_office_id > 0'
    ):
        if pid not in persons:
            continue
        oc = office_code_map.get(oid, '')
        if not oc or oc == '未詳':
            continue
        office_cnt[pid] += 1
        dy_chn = dy_map.get(c_dy, ('', None, None))[0]
        offices_rows.append((pid, oc, t2s(oc), fy if fy and fy != 0 else None, ly if ly and ly != 0 else None, dy_chn))

    def prominence(pid: int) -> int:
        return len(pid_texts.get(pid, ())) * 10 + office_cnt.get(pid, 0) * 2 + len(pid_altnames.get(pid, ()))

    # ========================================================================
    # A. 交叉关联古籍书目 -> Harvard CBDB (目录/人物书目关联.csv)
    # ========================================================================
    print('[LINK] 正在执行高精度书目作者 ↔ CBDB 实体消歧与交叉关联...', flush=True)
    tier_map = {}
    if (CAT_DIR / '质量分级清单.csv').exists():
        with open(CAT_DIR / '质量分级清单.csv', encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                tier_map[r['路径']] = r['等级']

    kr_rows = list(csv.DictReader(open(CAT_DIR / 'Kanripo.csv', encoding='utf-8-sig', newline='')))
    kr_by_id = {r['编号']: r for r in kr_rows}
    dzg_rows = list(csv.DictReader(open(CAT_DIR / '殆知阁.csv', encoding='utf-8-sig', newline='')))

    def title_matches_pid(book_norm: str, pid: int) -> bool:
        if not book_norm or len(book_norm) < 2:
            return False
        pt = pid_texts.get(pid)
        if not pt:
            return False
        if book_norm in pt:
            return True
        if len(book_norm) >= 3:
            for t in pt:
                if len(t) >= 3 and (book_norm in t or t in book_norm):
                    return True
        return False

    def match_author_to_cbdb(book_title: str, dynasty_str: str, raw_author: str):
        book_norm = _norm_title(book_title, t2s)
        cands_names = _clean_author_candidates(raw_author, t2s)
        dy_clean = (dynasty_str or '').strip()
        allowed_dys = KANRIPO_DYNASTY_TO_CBDB.get(dy_clean) or KANRIPO_DYNASTY_TO_CBDB.get(t2s(dy_clean))

        for cname in cands_names:
            csimp = t2s(cname)
            pids = name_to_pids.get(csimp, [])
            if pids:
                # 规则 1：书名 + 作者在 CBDB BIOG_TEXT_DATA 实锤互证（最高置信度！）
                text_hits = [p for p in pids if title_matches_pid(book_norm, p)]
                if allowed_dys and len(text_hits) > 1:
                    dy_th = [p for p in text_hits if persons[p]['c_dy'] in allowed_dys]
                    if dy_th:
                        text_hits = dy_th
                if len(text_hits) == 1:
                    return text_hits[0], 'text_exact'
                if len(text_hits) > 1:
                    text_hits.sort(key=lambda p: (prominence(p), -p), reverse=True)
                    return text_hits[0], 'text_exact'

                # 规则 2：规范名 + 朝代唯一匹配
                if allowed_dys:
                    dy_pids = [p for p in pids if persons[p]['c_dy'] in allowed_dys]
                    if len(dy_pids) == 1:
                        return dy_pids[0], 'name_dy_unique'
                    if len(dy_pids) > 1:
                        # 仅当唯一一人有著述记录，或最高显著度遥遥领先（>=5倍且有著述）时消歧
                        with_texts = [p for p in dy_pids if len(pid_texts.get(p, ())) > 0]
                        if len(with_texts) == 1:
                            return with_texts[0], 'name_dy_author_unique'
                        scored = sorted(((prominence(p), len(pid_texts.get(p, ())), p) for p in dy_pids), reverse=True)
                        if scored[0][1] >= 1 and scored[0][0] >= max(15, scored[1][0] * 4):
                            return scored[0][2], 'name_dy_dominant'
                elif len(pids) == 1 and len(csimp) >= 3:
                    # 无朝代信息时，仅 3 字以上全库唯一且有著述者放行
                    if len(pid_texts.get(pids[0], ())) >= 1:
                        return pids[0], 'name_global_unique_author'

            # 规则 3：目录作者写的是字号/别号/法号，在 ALTNAME_DATA 中匹配
            apids = list(dict.fromkeys(alt_to_pids.get(csimp, [])))
            if apids:
                text_hits = [p for p in apids if title_matches_pid(book_norm, p)]
                if allowed_dys and len(text_hits) > 1:
                    dy_th = [p for p in text_hits if persons[p]['c_dy'] in allowed_dys]
                    if dy_th:
                        text_hits = dy_th
                if len(text_hits) == 1:
                    return text_hits[0], 'altname_text_exact'
                if allowed_dys:
                    dy_apids = [p for p in apids if persons[p]['c_dy'] in allowed_dys]
                    if len(dy_apids) == 1 and len(csimp) >= 2:
                        return dy_apids[0], 'altname_dy_unique'

        # 规则 4：无匹配作者但书名 >= 4 字且在 CBDB TEXT_CODES 唯一对应某位作者（仅作低干扰补充）
        if not cands_names and len(book_norm) >= 4 and book_norm not in GENERIC_TITLES:
            tpids = title_to_author_pids.get(book_norm)
            if tpids and len(tpids) == 1:
                only_pid = next(iter(tpids))
                if not allowed_dys or persons[only_pid]['c_dy'] in allowed_dys:
                    return only_pid, 'title_unique_cbdb'
        return None, ''

    linked_rows = []
    match_stats = collections.Counter()
    seen_kr = set()

    def build_link_row(dzg_path, kr_id, title, dy_cat, author_cat, pid, reason, tier):
        p = persons[pid]
        alts_fmt = '；'.join(f'{a}({t})' if t else a for a, t in pid_altnames.get(pid, [])[:6])
        return {
            '殆知阁路径': dzg_path,
            'Kanripo编号': kr_id,
            '书名': title,
            '朝代': p['dynasty'] or dy_cat,
            '目录作者': author_cat,
            'CBDB_ID': str(pid),
            'CBDB规范名': p['name_trad'],
            '匹配依据': reason,
            '生年': '' if p['birth_year'] is None else str(p['birth_year']),
            '卒年': '' if p['death_year'] is None else str(p['death_year']),
            '籍贯': p['native_place'],
            '别称字号': alts_fmt,
            '质量等级': tier,
            'CBDB链接': f'https://cbdb.fas.harvard.edu/cbdbapi/person.php?id={pid}',
        }

    # 先跑全部 15,694 部殆知阁书目（借 Kanripo 对应或书名内嵌 -朝代-作者 或 CBDB 唯一书名）
    for r in dzg_rows:
        dzg_path = r['路径']
        kr_id = r.get('Kanripo主对应', '').strip()
        title = r['书名']
        tier = tier_map.get(dzg_path, '-')
        dy_cat, auth_cat = '', ''
        if kr_id and kr_id in kr_by_id:
            kr = kr_by_id[kr_id]
            dy_cat = kr['朝代'].strip()
            auth_cat = kr['作者'].strip()
            seen_kr.add(kr_id)
        else:
            m = re.search(r'-([^-]{1,4})-([^-]{2,8})$', title)
            if m and (m.group(1) in KANRIPO_DYNASTY_TO_CBDB or t2s(m.group(1)) in KANRIPO_DYNASTY_TO_CBDB):
                dy_cat, auth_cat = m.group(1), m.group(2)

        pid, reason = match_author_to_cbdb(title, dy_cat, auth_cat)
        if pid is not None:
            match_stats[reason] += 1
            linked_rows.append(build_link_row(dzg_path, kr_id, title, dy_cat, auth_cat, pid, reason, tier))

    # 再补充仅在 Kanripo 中（尚未被殆知阁主对应覆盖）的书目
    for kr in kr_rows:
        kr_id = kr['编号']
        if kr_id in seen_kr:
            continue
        dy_cat = kr['朝代'].strip()
        auth_cat = kr['作者'].strip()
        pid, reason = match_author_to_cbdb(kr['书名'], dy_cat, auth_cat)
        if pid is not None:
            match_stats[reason] += 1
            linked_rows.append(build_link_row('', kr_id, kr['书名'], dy_cat, auth_cat, pid, reason, '-'))

    unique_pids = len({r['CBDB_ID'] for r in linked_rows})
    print(f'[LINK OK] 关联书目={len(linked_rows):,} 部 | 覆盖独立历史人物={unique_pids:,} 位 | 分布={dict(match_stats)}')

    # ========================================================================
    # B. 历史地理与方志索引 (目录/地名方志索引.csv)
    # ========================================================================
    print('[PLACE] 正在构建 CHGIS/CBDB 历史地名 ↔ 馆藏方志索引...', flush=True)
    # 建立地名规范索引（优先有经纬度和较早年代的政区）
    place_by_simp = collections.defaultdict(list)
    for aid, info in addr_info.items():
        n_trad, n_simp, atype, fy, ly, x, y, alts = info
        place_by_simp[n_simp].append((aid, info))
        # 去掉末尾 府/州/县/郡/路/省 后也建立辅助检索键（仅长度>=2）
        if len(n_simp) >= 3 and n_simp[-1] in '府州县郡路省厅卫':
            place_by_simp[n_simp[:-1]].append((aid, info))

    def best_addr_match(place_name: str):
        p_simp = t2s(place_name)
        cands = place_by_simp.get(p_simp, [])
        if not cands:
            return None
        # 精确全名 > 有经纬度 > 行政级别高 > addr_id 小
        def rank_key(item):
            aid, info = item
            exact = 1 if info[1] == p_simp else 0
            has_xy = 1 if (info[5] is not None and info[6] is not None) else 0
            return (exact, has_xy, -aid)
        cands_sorted = sorted(cands, key=rank_key, reverse=True)
        return cands_sorted[0]

    gaz_rows = []
    # 从 史藏/地理、史藏/志存记录 及明确以 府志/县志/州志/通志/郡志/乡土志 结尾的书目提取地名
    reign_prefix_re = re.compile(
        r'^(?:重修|续修|增修|新修|纂修|乾隆|康熙|雍正|嘉庆|道光|咸丰|同治|光绪|宣统|民国|顺治|'
        r'万历|嘉靖|崇祯|天启|隆庆|弘治|正德|成化|景泰|正统|宣德|永乐|洪武|至正|至顺|至大|延祐|延佑|大德|至元|泰定|皇庆|'
        r'咸淳|景定|宝祐|宝佑|淳祐|淳佑|嘉熙|端平|绍定|宝庆|嘉定|开禧|嘉泰|庆元|绍熙|淳熙|乾道|'
        r'绍兴|政和|大观|崇宁|元丰|熙宁|治平|嘉祐|嘉佑|皇祐|皇佑|庆历|景祐|景佑|天圣|祥符|淳化|太平|钦定|大清|大明|大元)+'
    )
    edition_suffix_re = re.compile(r'(?:康熙|雍正|乾隆|嘉庆|道光|咸丰|同治|光绪|宣统|民国|重修|续修|增修)?本$')
    place_extract_re = re.compile(
        r'([\u4e00-\u9fff]{2,8}?)(?:通志|府志|县志|州志|厅志|郡志|卫志|直隶州志|直隶厅志|乡土志|'
        r'志略|图经|图志|志稿|志余|新志|旧志|续志|备志|小志|名胜志|山水志|略志|管内采访册|采访册|志)$'
    )
    geo_stopwords = {
        '天下', '中国', '皇朝', '一统', '大清', '大明', '舆地', '古今', '四海', '五岳', '九州', '山海', '水经', '历代',
        '方舆', '江城', '舆图', '名胜', '水利', '海语', '河源', '行记', '游记', '名迹', '郡国', '职方', '寰宇', '行部',
        '北户', '南越', '西域', '塞北', '边防', '海防', '河防', '盐法', '漕运', '关津', '物产', '风土', '地理', '疆域',
    }

    for r in dzg_rows:
        cat = r['分类']
        title = r['书名']
        is_geo = cat in ('史藏/地理', '史藏/志存记录') or bool(re.search(r'(?:通志|府志|县志|州志|厅志|郡志|卫志|乡土志)$', title))
        if not is_geo:
            continue
        t_clean = PARENS_RE.sub('', title).strip()
        t_clean = edition_suffix_re.sub('', t_clean).strip()
        t_clean = reign_prefix_re.sub('', t_clean).strip()
        m = place_extract_re.search(t_clean)
        cand_names = []
        if m:
            base = m.group(1)
            # 处理 温宿县分防柯坪乡土志 -> 优先取前置县/厅名
            m_pre = re.match(r'^([\u4e00-\u9fff]{2,3})(?:府|州|县|厅|卫)', base)
            if m_pre and len(base) > len(m_pre.group(0)):
                cand_names.append(m_pre.group(0))
                cand_names.append(m_pre.group(1))
            suffix_m = re.search(r'(府|州|县|厅|郡|卫)(?:乡土)?志', t_clean)
            if suffix_m and not base.endswith(suffix_m.group(1)):
                cand_names.append(base + suffix_m.group(1))
            cand_names.append(base)
        else:
            if cat == '史藏/地理' and len(t_clean) >= 3:
                for k in (3, 2):
                    sub = t_clean[:k]
                    if sub not in geo_stopwords and sub in place_by_simp and any(info[1] == sub for _, info in place_by_simp[sub]):
                        cand_names.append(sub)
                        break

        hit = None
        for cn in cand_names:
            cn_clean = cn.rstrip('县府州厅郡卫') if len(cn) > 3 and cn.endswith(('县乡', '府乡')) else cn
            if len(cn_clean) < 2 or cn_clean in geo_stopwords or t2s(cn_clean) in geo_stopwords:
                continue
            hit = best_addr_match(cn_clean)
            if hit:
                break
        if hit:
            aid, info = hit
            n_trad, n_simp, atype, fy, ly, x, y, _ = info
            par_name = addr_parent.get(aid, (None, ''))[1]
            gaz_rows.append({
                '地名': n_trad,
                '简体地名': n_simp,
                'CBDB_ADDR_ID': str(aid),
                '政区级别': atype,
                '起止年代': f'{fy or ""}..{ly or ""}' if (fy or ly) else '',
                '上级政区': par_name,
                '经度': '' if x is None else f'{x:.4f}',
                '纬度': '' if y is None else f'{y:.4f}',
                '书名': title,
                '分类': cat,
                '质量等级': tier_map.get(r['路径'], '-'),
                '路径': r['路径'],
            })

    print(f'[PLACE OK] 关联方志/地理典籍={len(gaz_rows):,} 部')

    if build_dist:
        link_csv = CAT_DIR / '人物书目关联.csv'
        link_cols = ['殆知阁路径', 'Kanripo编号', '书名', '朝代', '目录作者', 'CBDB_ID', 'CBDB规范名', '匹配依据', '生年', '卒年', '籍贯', '别称字号', '质量等级', 'CBDB链接']
        with open(link_csv, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=link_cols)
            w.writeheader()
            w.writerows(linked_rows)

        gaz_csv = CAT_DIR / '地名方志索引.csv'
        gaz_cols = ['地名', '简体地名', 'CBDB_ADDR_ID', '政区级别', '起止年代', '上级政区', '经度', '纬度', '书名', '分类', '质量等级', '路径']
        with open(gaz_csv, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=gaz_cols)
            w.writeheader()
            w.writerows(gaz_rows)

        print(f'[DIST OK] {link_csv.name}={link_csv.stat().st_size/1024:.0f} KB | {gaz_csv.name}={gaz_csv.stat().st_size/1024:.0f} KB')

    # ========================================================================
    # C. 编译本地高速综合 SQLite 数据库 (.guji_cache/dh.db)
    # ========================================================================
    print(f'[DB] 正在编译统一数字人文数据库 {DH_DB} ...', flush=True)
    DH_DB.parent.mkdir(parents=True, exist_ok=True)
    tmp_dh = DH_DB.with_suffix('.part')
    if tmp_dh.exists():
        tmp_dh.unlink()

    dst = sqlite3.connect(str(tmp_dh))
    dst.execute('PRAGMA synchronous = OFF')
    dst.execute('PRAGMA journal_mode = OFF')
    dst.execute('PRAGMA temp_store = MEMORY')

    dst.executescript('''
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE persons (
            person_id INTEGER PRIMARY KEY,
            name_trad TEXT,
            name_simp TEXT,
            pinyin TEXT,
            dynasty TEXT,
            dy_start INTEGER,
            dy_end INTEGER,
            birth_year INTEGER,
            death_year INTEGER,
            index_year INTEGER,
            female INTEGER,
            native_place TEXT,
            native_addr_id INTEGER,
            lon REAL,
            lat REAL,
            notes TEXT
        );
        CREATE TABLE altnames (
            person_id INTEGER,
            alt_trad TEXT,
            alt_simp TEXT,
            alt_type TEXT
        );
        CREATE TABLE offices (
            person_id INTEGER,
            office_trad TEXT,
            office_simp TEXT,
            first_year INTEGER,
            last_year INTEGER,
            dynasty TEXT
        );
        CREATE TABLE person_texts (
            person_id INTEGER,
            text_id INTEGER,
            title_trad TEXT,
            title_simp TEXT,
            role TEXT,
            year INTEGER
        );
        CREATE TABLE kinship (
            person_id INTEGER,
            kin_id INTEGER,
            kin_name TEXT,
            rel_chn TEXT
        );
        CREATE TABLE assoc (
            person_id INTEGER,
            assoc_id INTEGER,
            assoc_name TEXT,
            assoc_desc TEXT,
            year INTEGER
        );
        CREATE TABLE places (
            addr_id INTEGER PRIMARY KEY,
            name_trad TEXT,
            name_simp TEXT,
            admin_type TEXT,
            first_year INTEGER,
            last_year INTEGER,
            parent_id INTEGER,
            parent_name TEXT,
            lon REAL,
            lat REAL,
            alt_names TEXT
        );
        CREATE TABLE reigns (
            dynasty TEXT,
            emperor TEXT,
            era_trad TEXT,
            era_simp TEXT,
            start_year INTEGER,
            end_year INTEGER,
            max_reign_year INTEGER,
            source TEXT,
            cbdb_id TEXT,
            dila_id TEXT
        );
        CREATE TABLE corpus_links (
            dzg_path TEXT,
            kr_id TEXT,
            title TEXT,
            dynasty TEXT,
            author_cat TEXT,
            cbdb_id INTEGER,
            cbdb_name TEXT,
            reason TEXT,
            tier TEXT
        );
        CREATE TABLE gazetteers (
            place_trad TEXT,
            place_simp TEXT,
            addr_id INTEGER,
            title TEXT,
            category TEXT,
            tier TEXT,
            path TEXT
        );
    ''')

    dst.executemany(
        'INSERT INTO persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        [(p['pid'], p['name_trad'], p['name_simp'], p['pinyin'], p['dynasty'], p['dy_start'], p['dy_end'],
          p['birth_year'], p['death_year'], p['index_year'], p['female'], p['native_place'], p['native_addr_id'],
          p['lon'], p['lat'], p['notes']) for p in persons.values()]
    )
    dst.executemany('INSERT INTO altnames VALUES (?,?,?,?)', altnames_rows)
    dst.executemany('INSERT INTO offices VALUES (?,?,?,?,?,?)', offices_rows)
    dst.executemany('INSERT INTO person_texts VALUES (?,?,?,?,?,?)', person_texts_rows)

    # 写入亲属与社会关系
    kin_batch = []
    kin_cnt = 0
    for pid, kid, kcode in src.execute('SELECT c_personid, c_kin_id, c_kin_code FROM KIN_DATA WHERE c_personid > 0 AND c_kin_id > 0 AND c_kin_code > 0'):
        if pid in persons and kid in persons:
            rel = kin_code_map.get(kcode, '')
            if rel and rel not in ('非可用', '[missing data]'):
                kin_batch.append((pid, kid, persons[kid]['name_trad'], rel))
                kin_cnt += 1
                if len(kin_batch) >= 50000:
                    dst.executemany('INSERT INTO kinship VALUES (?,?,?,?)', kin_batch)
                    kin_batch.clear()
    if kin_batch:
        dst.executemany('INSERT INTO kinship VALUES (?,?,?,?)', kin_batch)

    assoc_batch = []
    assoc_cnt = 0
    for pid, aid, acode, yr in src.execute('SELECT c_personid, c_assoc_id, c_assoc_code, c_assoc_first_year FROM ASSOC_DATA WHERE c_personid > 0 AND c_assoc_id > 0 AND c_assoc_code > 0'):
        if pid in persons and aid in persons:
            desc = assoc_code_map.get(acode, '')
            if desc and desc not in ('未詳', '[缺乏信息]'):
                assoc_batch.append((pid, aid, persons[aid]['name_trad'], desc, yr if yr and yr != 0 else None))
                assoc_cnt += 1
                if len(assoc_batch) >= 50000:
                    dst.executemany('INSERT INTO assoc VALUES (?,?,?,?,?)', assoc_batch)
                    assoc_batch.clear()
    if assoc_batch:
        dst.executemany('INSERT INTO assoc VALUES (?,?,?,?,?)', assoc_batch)

    dst.executemany(
        'INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?)',
        [(aid, info[0], info[1], info[2], info[3], info[4],
          addr_parent.get(aid, (None, ''))[0], addr_parent.get(aid, (None, ''))[1],
          info[5], info[6], info[7]) for aid, info in addr_info.items()]
    )

    dst.executemany(
        'INSERT INTO reigns VALUES (?,?,?,?,?,?,?,?,?,?)',
        [(r['dynasty'], r['emperor'], r['era_trad'], r['era_simp'], r['start_year'], r['end_year'],
          r['max_reign_year'], r['source'], r['cbdb_id'], r['dila_id']) for r in reigns]
    )

    dst.executemany(
        'INSERT INTO corpus_links VALUES (?,?,?,?,?,?,?,?,?)',
        [(r['殆知阁路径'], r['Kanripo编号'], r['书名'], r['朝代'], r['目录作者'], int(r['CBDB_ID']),
          r['CBDB规范名'], r['匹配依据'], r['质量等级']) for r in linked_rows]
    )

    dst.executemany(
        'INSERT INTO gazetteers VALUES (?,?,?,?,?,?,?)',
        [(r['地名'], r['简体地名'], int(r['CBDB_ADDR_ID']), r['书名'], r['分类'], r['质量等级'], r['路径']) for r in gaz_rows]
    )

    # 创建全部高速 B-Tree 索引
    print('[DB] 正在构建 B-Tree 索引...', flush=True)
    dst.executescript('''
        CREATE INDEX idx_persons_name_simp ON persons(name_simp);
        CREATE INDEX idx_persons_name_trad ON persons(name_trad);
        CREATE INDEX idx_persons_dynasty ON persons(dynasty);
        CREATE INDEX idx_altnames_pid ON altnames(person_id);
        CREATE INDEX idx_altnames_simp ON altnames(alt_simp);
        CREATE INDEX idx_altnames_trad ON altnames(alt_trad);
        CREATE INDEX idx_offices_pid ON offices(person_id);
        CREATE INDEX idx_person_texts_pid ON person_texts(person_id);
        CREATE INDEX idx_kinship_pid ON kinship(person_id);
        CREATE INDEX idx_assoc_pid ON assoc(person_id);
        CREATE INDEX idx_places_simp ON places(name_simp);
        CREATE INDEX idx_places_trad ON places(name_trad);
        CREATE INDEX idx_reigns_simp ON reigns(era_simp);
        CREATE INDEX idx_reigns_year ON reigns(start_year, end_year);
        CREATE INDEX idx_corpus_links_cbdb ON corpus_links(cbdb_id);
        CREATE INDEX idx_corpus_links_dzg ON corpus_links(dzg_path);
        CREATE INDEX idx_corpus_links_kr ON corpus_links(kr_id);
        CREATE INDEX idx_gazetteers_addr ON gazetteers(addr_id);
        CREATE INDEX idx_gazetteers_place ON gazetteers(place_simp);
    ''')

    meta_info = {
        'built_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'persons_count': str(len(persons)),
        'altnames_count': str(len(altnames_rows)),
        'offices_count': str(len(offices_rows)),
        'person_texts_count': str(len(person_texts_rows)),
        'kinship_count': str(kin_cnt),
        'assoc_count': str(assoc_cnt),
        'places_count': str(len(addr_info)),
        'reigns_count': str(len(reigns)),
        'corpus_links_count': str(len(linked_rows)),
        'gazetteers_count': str(len(gaz_rows)),
    }
    manifest_path = RAW_DIR / 'manifest.json'
    if manifest_path.exists():
        try:
            m = json.loads(manifest_path.read_text(encoding='utf-8'))
            if 'cbdb' in m:
                meta_info['cbdb_release'] = m['cbdb'].get('sqlite_filename', '')
                meta_info['cbdb_generated_at'] = m['cbdb'].get('generated_at_utc', '')
        except Exception:
            pass
    dst.executemany('INSERT INTO meta VALUES (?,?)', list(meta_info.items()))
    dst.commit()
    dst.close()
    src.close()

    tmp_dh.replace(DH_DB)
    mb = DH_DB.stat().st_size / (1024 * 1024)
    print(f'[DB OK] {DH_DB} ({mb:.1f} MB) | persons={len(persons):,} | altnames={len(altnames_rows):,} | places={len(addr_info):,} | kin={kin_cnt:,} | assoc={assoc_cnt:,} | {time.time()-t0:.1f}s')


def inspect_raw():
    print('=== RAW FILES ===')
    if RAW_DIR.exists():
        for p in sorted(RAW_DIR.iterdir()):
            print(f'  {p.name:35s} {p.stat().st_size / (1024 * 1024):8.2f} MB')
    if DH_DB.exists():
        conn = sqlite3.connect(str(DH_DB))
        print('\n=== COMPILED DH.DB META ===')
        for k, v in conn.execute('SELECT key, value FROM meta ORDER BY key'):
            print(f'  {k:24s}: {v}')
        conn.close()


def main():
    setup_stdio()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sources', default='unihan,ids,dila,cbdb', help='逗号分隔的数据源：unihan,ids,dila,cbdb')
    parser.add_argument('--fetch-only', action='store_true', help='仅下载原始数据包')
    parser.add_argument('--compile-only', action='store_true', help='仅离线编译本地数据库与表')
    parser.add_argument('--build-dist', action='store_true', help='同时生成提交到仓库的轻量权威表（tools/data/ 与 目录/）')
    parser.add_argument('--inspect', action='store_true', help='检查已下载原始数据与 dh.db 状态')
    parser.add_argument('--force', action='store_true', help='强制重新下载与解压')
    args = parser.parse_args()

    sources = {s.strip().lower() for s in args.sources.split(',') if s.strip()}
    if args.inspect:
        inspect_raw()
        return

    if not args.compile_only:
        fetch_sources(sources, force=args.force)

    if not args.fetch_only:
        var_payload, _, z_norm_map = compile_unihan_and_variants(build_dist=args.build_dist)
        t2s = make_t2s_func(z_norm_map)
        reigns = []
        if 'dila' in sources or 'cbdb' in sources:
            reigns = compile_reigns(t2s, build_dist=args.build_dist)
        if 'cbdb' in sources:
            compile_cbdb_and_dh_db(t2s, reigns, build_dist=args.build_dist)


if __name__ == '__main__':
    main()
