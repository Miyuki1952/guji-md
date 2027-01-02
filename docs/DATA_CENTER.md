# 中文古籍数字人文数据中心指南（十大权威开源数据库全景整合）

`guji-md` 在 15 亿字精校古籍全文库（殆知阁 15,694 部 × 京大 Kanripo 9,332 部，审定订正 526,103 处）基础上，以**纯 Python 标准库、零第三方依赖、100% 开源合规**架构，深度融合全球最具代表性的**十大开源汉学与数字人文权威数据库**，打造可离线即用、可一键全量同步的中文古典文献数字人文数据中心。

---

## 一、双层架构设计（零下载即用 + 一键同步全量 10 大权威库）

### 第一层：仓库内置轻量权威知识表（总计仅 ~9.6 MB，克隆即用）
| 文件 | 规模 | 核心内容与来源 |
|---|---|---|
| [`tools/data/char_dict.tsv.gz`](../tools/data/char_dict.tsv.gz) | 2.26 MB | **103,004** 个 Unicode 汉字（BMP 及扩展 A–I 区），融合康熙部首/总笔画、普通话/粤语/**中古唐音/传统反切**、《康熙字典》《汉语大字典》《宋本广韵》页码索引、Unihan 释义、异体网与 **88,480** 条 CHISE/CJKVI 字形结构拆解（IDS） |
| [`tools/data/variants.json.gz`](../tools/data/variants.json.gz) | 178 KB | 合并 Unicode Unihan + OpenCC + 本库 `目录/异体归一表.csv`（严守 `nofold.json` 专名保护），覆盖 **18,921** 精准 1-hop 异体检索等价字（避免传递闭包污染） |
| [`tools/data/shuowen.tsv.gz`](../tools/data/shuowen.tsv.gz) | 299 KB | 东汉·许慎《说文解字》全本结构化解析（**9,825** 字头：部首、编号、本义说解、大徐反切；提取自本库公版精校正文） |
| [`tools/data/guangyun.tsv.gz`](../tools/data/guangyun.tsv.gz) | 530 KB | 《大宋重修广韵》全本切韵音系权威机读库（**25,335** 条目：小韵、韵目、音韵地位［母/呼/等/韵/调］、反切与原书古注；来源 `nk2028/tshet-uinh-data`，CC0-1.0） |
| [`tools/data/siku_tiyao.tsv.gz`](../tools/data/siku_tiyao.tsv.gz) | 4.09 MB | 清·纪昀《钦定四库全书总目提要》全本结构化解析（**9,838** 部官修解题提要，已交叉关联本库 **3,275 部**馆藏典籍；公版） |
| [`tools/data/reigns.tsv`](../tools/data/reigns.tsv) | 52 KB | 合并法鼓文理学院 DILA Time Authority 与哈佛 CBDB `NIAN_HAO`，收录 **965** 条中国历代政权帝王年号（西汉建元至清末） |
| [`tools/data/units.tsv`](../tools/data/units.tsv) | 8 KB | 中国历代度量衡换算标准表（先秦至清 12 朝 103 项长度/容量/重量/面积标准值，依据《中国历代度量衡考》） |
| [`目录/人物书目关联.csv`](../目录/人物书目关联.csv) | 1.0 MB | 哈佛 CBDB 世俗典籍作者高精度消歧关联：**4,379 部**书目 ↔ **2,274 位**历史人物（含生卒年、籍贯、字号、质量等级与 CBDB 链接） |
| [`目录/佛典书目关联.csv`](../目录/佛典书目关联.csv) | 1.15 MB | 法鼓 DILA 佛学权威库高精度关联：**5,095 部**馆藏佛典 ↔ **1,242 位**高僧/译师（含大正藏/卍续藏/嘉兴藏编号 `T/X/J`、生卒年与 DILA 链接） |
| [`目录/地名方志索引.csv`](../目录/地名方志索引.csv) | 21 KB | 馆藏 **151 部**地方志与地理典籍 ↔ CHGIS/CBDB 历史政区、存续年代与 WGS-84 经纬度 |

### 第二层：本地全量融合数字人文库（`.guji_cache/dh.db`，~370 MB，已入 `.gitignore`）
执行单条命令即可从官方源拉取全部开源数据包（含 SHA256 校验），并在本地约 2 分钟编译为带全量简繁双索引的统一 SQLite 数据库：

```bash
python tools/guji.py sync
```

同步完成后本地解锁：
- **Harvard CBDB**：**649,532 位**中国历代历史人物、**205,109 条**字号别称、**34,342 条**历代职官（含 Charles Hucker 权威英译）、**262,287 条**科举入仕记录、**593,489 条**任官记录、**547,836 条**亲属关系边、**186,490 条**社会交游边、**30,156 条**历史地址
- **法鼓文理学院 DILA 佛学规范三库**：**52,311 位**佛学人物（含完整中文小传、梵巴别名与宗派世系）、**59,526 处**佛学圣地/寺院/名山/西域古国（含经纬度与历史考证注）、**5,636 部**大藏经经录（覆盖大正/卍续/嘉兴/补编等 19 部藏经）
- **哈佛–复旦 CHGIS TGAZ 历史地名库**：**82,103 条** 763 BCE–1911 CE 历史政区（含今地对应、隶属沿革与 2.5 万条考证注记）+ **245,042 条**简繁/拼音/藏/满蒙多语别名
- **CC-CEDICT**：**125,721 条**汉英双语词典词条

---

## 二、15 项核心命令速查手册

全部命令仅需 **Python 3.8+ 标准库**（无需 `pip install`），支持 Windows / macOS / Linux：

```bash
# 1. 全景统计看板
python tools/guji.py stats

# 2. 五维古籍字书字典（Unihan + IDS + 《说文解字》 + 《大宋重修广韵》 + 语料用例）
python tools/guji.py char 德 疏 襜 U+23A81 --corpus -p 殆知阁/史藏/正史 -n 5

# 3. 《大宋重修广韵》中古音韵地位、反切、小韵同音字与同韵目字
python tools/guji.py rhyme 东 --same-rhyme
python tools/guji.py rhyme 東平 --limit 15

# 4. 典籍全景卡片（馆藏路径/质量分级 + CBDB/DILA著者 + 《四库全书总目提要》官修解题）
python tools/guji.py book 资治通鉴 --full
python tools/guji.py book 金刚般若波罗蜜经

# 5. 按书名/CBDB或DILA著者/朝代/质量等级查书
python tools/guji.py find 苏轼 --dynasty 宋 --tier S,A
python tools/guji.py find 玄奘 -n 10

# 6. 跨平台全文检索（自动展开 Unihan 简繁/异体）
python tools/guji.py grep 疏称 --variants -p 殆知阁/史藏/正史
python tools/guji.py grep 乾隆 --variants broad -p 殆知阁/史藏

# 7. 历代帝王年号 ↔ 公元纪年/干支双向换算 + 史料联动检索
python tools/guji.py era 嘉祐三年 --grep -p 殆知阁/史藏/正史 -n 10
python tools/guji.py era 1058
python tools/guji.py era 公元前140年

# 8. 双库历史人物检索（Harvard CBDB 64.9万 + DILA 佛学人物 5.2万，含科举/历官/亲属交游/全别名联检）
python tools/guji.py person 苏轼 --network --grep -p 殆知阁/史藏/正史 -n 15
python tools/guji.py person 东坡 --dynasty 宋
python tools/guji.py person 玄奘
python tools/guji.py person 唐三藏
python tools/guji.py person 鸠摩罗什
python tools/guji.py person 智顗

# 9. CBDB 3.4 万历代职官辞典（含 Charles Hucker 英译、别称简称、历任代表人物与语料用例）
python tools/guji.py office 翰林学士 --dynasty 宋 --grep -p 殆知阁/史藏/正史 -n 10

# 10. 三库历史地理（CHGIS TGAZ 8.2万 + DILA 圣地古寺 5.9万 + CBDB 3万 + 馆藏方志）
python tools/guji.py place 长安 --year -200
python tools/guji.py place 临安 --year 1200 --grep -p 殆知阁/史藏/地理 -n 10
python tools/guji.py place 五台山
python tools/guji.py place 大慈恩寺

# 11. 中国历代度量衡换算（先秦至清 12 朝 ↔ 现代公制）
python tools/guji.py unit 10 汉尺
python tools/guji.py unit 100 唐里
python tools/guji.py unit 宋石
python tools/guji.py unit 尺

# 12. 多源古今词典检索（CC-CEDICT + CBDB职官 + 说文/广韵 + DILA）
python tools/guji.py dict 格物致知 --grep -p 殆知阁/儒藏 -n 10

# 13. 导出 AI 预训练 / RAG 富元数据 JSONL（自动注入 CBDB_ID / DILA_ID / 大藏经号 / 朝代 / 生卒年 / 籍贯 / 质量等级）
python tools/guji.py export -o corpus_sa.jsonl --tier S,A --enrich --mask-pua --strip-notes --max-chars 2000

# 14. 构建本地 SQLite FTS5 trigram 毫秒级全文索引（推荐 --dedup 方案 C 零重复满血模式：殆知阁全库 + Kanripo 832 部独占/更全增量，17.45 亿字符查询 1.5–17 ms）
python tools/guji.py index --dedup
python tools/guji.py index -p 殆知阁/史藏   # 也可仅索引指定部类

# 15. 同步外部权威数据源
python tools/guji.py sync

# 16. 启动本地满血科研网页端（与 GitHub Pages 共享古典美学界面，浏览器直连 FTS5 与十大权威库）
python tools/guji.py serve --port 8765
```

---

## 三、外部开源数据源授权与学术引用（100% 开源合规）

本数据中心严格仅整合公开发布的开源/学术权威数据集与公版古典文献；`.guji_cache/` 中的全量外部库由用户本地运行 `sync` 直接从官方源拉取，不随 Git 仓库再分发。引用或再分发衍生数据时请遵守各上游协议：

1. **Unicode Unihan Database** — [Unicode License v3](https://www.unicode.org/license.txt)  
   `https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip`
2. **China Biographical Database (CBDB)** — [CC BY-NC-SA 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/) 及 [CBDB Data Licensing Terms](https://cbdb.hsites.harvard.edu/cbdb-data-licensing-terms)  
   China Biographical Database Project (CBDB), Fairbank Center for Chinese Studies, Harvard University, `https://cbdb.hsites.harvard.edu/`（SQLite 发布镜像：`cbdb-project/cbdb_sqlite` & Hugging Face `cbdb/cbdb-sqlite`，当前版本 `cbdb_20261226.sqlite3`）。
3. **DILA Authority Databases（時間／人物／地名／經錄規範資料庫）** — [CC BY-SA 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/)  
   法鼓文理學院（Dharma Drum Institute of Liberal Arts），`https://github.com/DILA-edu/Authority-Databases`
4. **CHGIS / TGAZ Temporal Gazetteer** — Harvard–Fudan China Historical GIS（[CC BY-NC 4.0 / 学术开放授权](https://chgis.fairbank.fas.harvard.edu/)）  
   China Historical GIS (CHGIS), Fairbank Center for Chinese Studies, Harvard University & Center for Historical Geographical Studies, Fudan University（SQLite 镜像：Hugging Face `kltng/tgaz-sqlite`，上游 `fccs-dci/containerized_tgaz`）。
5. **nk2028/tshet-uinh-data（《大宋重修廣韻》機讀資料）** — [CC0-1.0 Public Domain](https://creativecommons.org/publicdomain/zero/1.0/)  
   `https://github.com/nk2028/tshet-uinh-data`
6. **CC-CEDICT** — [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)  
   MDBG Chinese Dictionary，`https://www.mdbg.net/chinese/dictionary?page=cc-cedict`
7. **CHISE / CJKVI IDS** — GNU GPL / CC BY-SA，`https://github.com/cjkvi/cjkvi-ids`
8. **OpenCC** — Apache License 2.0，`https://github.com/BYVoid/OpenCC`
9. **公版古典文献与史学标准**：东汉·许慎《说文解字》、清·纪昀《钦定四库全书总目提要》（均属公有领域）；中国历代度量衡换算标准据吴承洛《中国度量衡史》、丘光明《中国历代度量衡考》。
