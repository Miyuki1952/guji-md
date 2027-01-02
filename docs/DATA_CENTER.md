# 中文古籍数字人文数据中心指南（Unihan × Harvard CBDB × DILA × CHGIS）

`guji-md` 在 15 亿字精校古籍全文库（殆知阁 15,694 部 × 京大 Kanripo 9,332 部）基础上，通过纯 Python 标准库架构全面整合了全球最权威的开源汉学与数字人文实体数据库，将本仓库升级为**开箱即用、可离线运行、零第三方依赖的中文古典文献数字人文数据中心**。

---

## 一、双层架构设计（零下载即用 + 一键全量同步）

为兼顾 Git 仓库轻量化与完整学术实体深度，本数据中心采用双层架构：

### 第一层：仓库内置轻量权威知识表（总计仅 ~3 MB，克隆即用）
| 文件 | 规模 | 说明 |
|---|---|---|
| [`tools/data/variants.json.gz`](../tools/data/variants.json.gz) | 178 KB | 合并 Unicode Unihan (`kTraditionalVariant`/`kSimplifiedVariant`/`kZVariant`/`kSemanticVariant`/`kCompatibilityVariant`) + OpenCC + 本库 `目录/异体归一表.csv`（严守 `nofold.json` 专名保护），覆盖 **18,921** 精准异体等价字，提供 1-hop 异体检索邻域（避免传递闭包污染） |
| [`tools/data/char_dict.tsv.gz`](../tools/data/char_dict.tsv.gz) | 2.26 MB | 覆盖 **103,004** Unicode 汉字（BMP 及扩展 A–I 区），整合康熙部首/总笔画、普通话/粤语/**中古唐音/传统反切**、《康熙字典》《汉语大字典》《宋本广韵》页码索引、Unihan 英文释义、异体网与 **88,480** 条 CHISE/CJKVI 字形结构拆解（IDS） |
| [`tools/data/reigns.tsv`](../tools/data/reigns.tsv) | 52 KB | 合并法鼓文理学院 DILA Time Authority 与哈佛 CBDB `NIAN_HAO`，收录 **965** 条中华历代政权帝王年号（西汉建元至清末），支持与公元纪年、干支双向换算 |
| [`目录/人物书目关联.csv`](../目录/人物书目关联.csv) | 1.0 MB | 经 CBDB `TEXT_CODES` 书目互证 + 朝代唯一消歧 + 字号别称对齐，将本库 **4,374 部**馆藏古籍高精度关联至 **2,270 位**哈佛 CBDB 规范历史人物（附生卒年、籍贯、字号、质量等级与 CBDB 链接） |
| [`目录/地名方志索引.csv`](../目录/地名方志索引.csv) | 21 KB | 将馆藏 **151 部**地方志与地理典籍精准关联至 CBDB/CHGIS `ADDR_CODES`（附政区级别、存续年代、上级政区与 WGS-84 经纬度） |

### 第二层：本地高速全量数字人文库（`.guji_cache/dh.db`，已列入 `.gitignore`）
执行单条命令即可从官方源拉取最新开源全量数据包（含 SHA256 校验），并在本地 1 分钟内编译为带全量简繁双索引的 SQLite 数据库（~173 MB）：

```bash
python tools/guji.py sync
```

同步完成后解锁：
- **649,532 位**中国历代历史人物传记（Harvard CBDB `BIOG_MAIN`）
- **205,109 条**字、号、谥号、室名、法号、道号别称（`ALTNAME_DATA`）
- **593,000+ 条**历代官职任官记录（`POSTED_TO_OFFICE_DATA` + `OFFICE_CODES`）
- **547,836 条**亲属关系网络边（`KIN_DATA`）与 **186,490 条**社会交游/师友/党派关系边（`ASSOC_DATA`）
- **30,156 条** CHGIS/CBDB 历史地理政区、隶属层级与经纬度坐标（`ADDR_CODES` + `ADDR_BELONGS_DATA`）

---

## 二、核心命令速查手册

全部命令仅需 **Python 3.8+ 标准库**（无需 `pip install`），支持 Windows / macOS / Linux：

### 1. 全景统计看板 (`stats`)
```bash
python tools/guji.py stats
```

### 2. Unihan + CHISE 古籍字典与异体检索 (`char` / `grep --variants`)
```bash
# 查字形拆解、部首笔画、广韵反切、中古唐音、康熙/汉语大字典/宋本广韵索引、异体关系网
python tools/guji.py char 疏 襜 U+23A81

# 同时抽检该字在古籍库中的实证用例
python tools/guji.py char 𣪁 --corpus -p 殆知阁/史藏/正史 -n 5

# 全文检索自动展开 Unihan 简繁/异体（查“疏称”同步命中“䟽称/疎称/疏稱”，查“苏轼”同步命中“蘇軾”）
python tools/guji.py grep 疏称 --variants -p 殆知阁/史藏/正史
python tools/guji.py grep 乾隆 --variants broad -p 殆知阁/史藏
```

### 3. 历代帝王年号 ↔ 公元纪年/干支换算 (`era`)
```bash
# 年号转公元 + 干支，并直接联动检索《正史》中的同年史料
python tools/guji.py era 嘉祐三年 --grep -p 殆知阁/史藏/正史 -n 10

# 公元年反查所有并发政权年号（自动处理无公元 0 年规则）
python tools/guji.py era 1058
python tools/guji.py era 公元前140年

# 查询某年号历代沿革
python tools/guji.py era 乾隆
python tools/guji.py era 建元
```

### 4. 哈佛 CBDB 人物传记、关系网与全别名语料联检 (`person`)
```bash
# 查传记、生卒年、籍贯经纬度、字号、历官、本库馆藏著述，以及亲属/交游社会网络
python tools/guji.py person 苏轼 --network

# 支持通过字号/别称（含前缀如“东坡”->“東坡居士”）或 CBDB 数字 ID 检索
python tools/guji.py person 东坡 --dynasty 宋
python tools/guji.py person 3767

# 全别名语料联检：自动组合规范名+字+别号（蘇軾|子瞻|東坡居士|東坡）跨简繁异体一次搜全库！
python tools/guji.py person 苏轼 --grep -p 殆知阁/史藏/正史 -n 20
```

### 5. CHGIS 历史政区、方志关联与语料检索 (`place`)
```bash
# 查古地名历代沿革、隶属政区、WGS-84 经纬度及本库馆藏方志，可按 --year 过滤历史切片
python tools/guji.py place 临安 --year 1200 --grep -p 殆知阁/史藏/地理 -n 10
```

### 6. 查书与 AI/RAG 富元数据语料导出 (`find` / `export --enrich`)
```bash
# 按书名/CBDB规范作者/朝代/质量等级查书
python tools/guji.py find 苏轼 --dynasty 宋 --tier S,A

# 导出 AI 预训练 / RAG 知识图谱就绪 JSONL（自动注入朝代、CBDB_ID、作者、生卒年、籍贯、质量等级！）
python tools/guji.py export -o corpus_sa.jsonl --tier S,A --enrich --mask-pua --strip-notes --max-chars 2000
```

---

## 三、外部数据源授权与学术引用（100% 开源合规）

本数据中心严格仅整合公开发布的开源/学术权威数据集，引用或再分发衍生数据时请遵守各上游协议：

1. **Unicode Unihan Database** — [Unicode License v3](https://www.unicode.org/license.txt)  
   来源：`https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip`
2. **China Biographical Database (CBDB)** — [CC BY-NC-SA 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/) 及 [CBDB Data Licensing Terms](https://cbdb.hsites.harvard.edu/cbdb-data-licensing-terms)  
   来源：`https://cbdb.hsites.harvard.edu/`（SQLite 镜像：`cbdb-project/cbdb_sqlite` & Hugging Face `cbdb/cbdb-sqlite`，本库 `tools/dh_sync.py` 默认拉取符合 CC BY-NC-SA 4.0 单机版体量范围的 `latest.zip`，当前编译版本 `cbdb_20261226.sqlite3`）。  
   *引用格式*：China Biographical Database Project (CBDB), Fairbank Center for Chinese Studies, Harvard University, `https://cbdb.hsites.harvard.edu/`.
3. **DILA Authority Databases (Time Authority)** — [CC BY-SA 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/)  
   来源：法鼓文理学院（Dharma Drum Institute of Liberal Arts），`https://github.com/DILA-edu/Authority-Databases`
4. **CHISE / CJKVI IDS** — GNU GPL / CC BY-SA 开源表意文字描述序列  
   来源：`https://github.com/cjkvi/cjkvi-ids`
5. **OpenCC** — Apache License 2.0  
   来源：`https://github.com/BYVoid/OpenCC`
