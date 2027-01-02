(() => {
  'use strict';

  const RAW_BASE = 'https://raw.githubusercontent.com/Miyuki1952/guji-md/main/';
  const GH_BLOB = 'https://github.com/Miyuki1952/guji-md/blob/main/';
  const KANGXI_RADICALS = [
    '', '一','丨','丶','丿','乙','亅','二','亠','人','儿','入','八','冂','冖','冫','几','凵','刀','力',
    '勹','匕','匚','匸','十','卜','卩','厂','厶','又','口','囗','土','士','夂','夊','夕','大','女','子',
    '宀','寸','小','尢','尸','屮','山','巛','工','己','巾','干','幺','广','廴','廾','弋','弓','彐','彡',
    '彳','心','戈','戶','手','支','攴','文','斗','斤','方','无','日','曰','月','木','欠','止','歹','殳',
    '毋','比','毛','氏','气','水','火','爪','父','爻','爿','片','牙','牛','犬','玄','玉','瓜','瓦','甘',
    '生','用','田','疋','疒','癶','白','皮','皿','目','矛','矢','石','示','禸','禾','穴','立','竹','米',
    '糸','缶','网','羊','羽','老','而','耒','耳','聿','肉','臣','自','至','臼','舌','舛','舟','艮','色',
    '艸','虍','虫','血','行','衣','襾','見','角','言','谷','豆','豕','豸','貝','赤','走','足','身','車',
    '辛','辰','辵','邑','酉','釆','里','金','長','門','阜','隶','隹','雨','靑','非','面','革','韋','韭',
    '音','頁','風','飛','食','首','香','馬','骨','高','髟','鬥','鬯','鬲','鬼','魚','鳥','鹵','鹿','麥',
    '麻','黃','黍','黑','黹','黽','鼎','鼓','鼠','鼻','齊','齒','龍','龜','龠'
  ];
  const STEMS = '甲乙丙丁戊己庚辛壬癸';
  const BRANCHES = '子丑寅卯辰巳午未申酉戌亥';
  const CN_DIGITS = { '零':0,'〇':0,'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'元':1 };

  const state = {
    mode: 'detecting', // 'local' | 'static'
    activeTab: 'grep',
    stats: null,
    cache: {},
    readerFont: 18,
    readerVertical: false,
    readerCurrent: null,
  };

  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

  function fmtYear(y) {
    if (y === null || y === undefined || y === '') return '?';
    const n = Number(y);
    if (Number.isNaN(n)) return String(y);
    if (n === 9999) return '今';
    return n < 0 ? `前${-n}` : String(n);
  }
  function yearToGanzhi(y) {
    const astro = y > 0 ? y : y + 1;
    const idx = ((astro - 4) % 60 + 60) % 60;
    return STEMS[idx % 10] + BRANCHES[idx % 12];
  }
  function numToCnYear(n) {
    if (n === 1) return '元';
    const d = '零一二三四五六七八九';
    if (n < 10) return d[n];
    if (n === 10) return '十';
    if (n < 20) return '十' + d[n % 10];
    return d[Math.floor(n / 10)] + '十' + (n % 10 ? d[n % 10] : '');
  }
  function parseCnNum(s) {
    if (!s) return null;
    if (/^\d+$/.test(s)) return parseInt(s, 10);
    if (s === '元') return 1;
    if (s in CN_DIGITS) return CN_DIGITS[s];
    const t = s.replace(/廿/g, '二十').replace(/卅/g, '三十');
    if (t.includes('十')) {
      const [a, b] = t.split('十');
      return (a ? (CN_DIGITS[a] ?? 1) : 1) * 10 + (b ? (CN_DIGITS[b] ?? 0) : 0);
    }
    let val = 0;
    for (const c of t) {
      if (!(c in CN_DIGITS)) return null;
      val = val * 10 + CN_DIGITS[c];
    }
    return val;
  }

  // =========================================================================
  // 静态浏览器数据加载引擎（GitHub Pages 零后端模式下按需解压 .gz / CSV / TSV）
  // =========================================================================
  async function fetchTextSmart(relPath) {
    const resp = await fetch(relPath);
    if (!resp.ok) throw new Error(`加载 ${relPath} 失败 (${resp.status})`);
    if (relPath.endsWith('.gz')) {
      if (typeof DecompressionStream === 'undefined') {
        throw new Error('当前浏览器不支持原生 DecompressionStream，请升级 Chrome / Edge / Safari / Firefox');
      }
      const ds = new DecompressionStream('gzip');
      const stream = resp.body.pipeThrough(ds);
      return await new Response(stream).text();
    }
    return await resp.text();
  }

  function parseCSV(text) {
    const rows = [];
    const s = text.replace(/^\uFEFF/, '');
    let i = 0, n = s.length, field = '', row = [], inQ = false;
    while (i < n) {
      const ch = s[i];
      if (inQ) {
        if (ch === '"' && s[i + 1] === '"') { field += '"'; i += 2; }
        else if (ch === '"') { inQ = false; i++; }
        else { field += ch; i++; }
      } else {
        if (ch === '"') { inQ = true; i++; }
        else if (ch === ',') { row.push(field); field = ''; i++; }
        else if (ch === '\n' || ch === '\r') {
          if (ch === '\r' && s[i + 1] === '\n') i++;
          row.push(field); field = '';
          if (row.length > 1 || row[0] !== '') rows.push(row);
          row = []; i++;
        } else { field += ch; i++; }
      }
    }
    if (field !== '' || row.length) { row.push(field); rows.push(row); }
    if (!rows.length) return [];
    const hdr = rows[0];
    return rows.slice(1).map((r) => {
      const obj = {};
      hdr.forEach((h, idx) => { obj[h] = r[idx] ?? ''; });
      return obj;
    });
  }

  function parseTSV(text) {
    const lines = text.replace(/^\uFEFF/, '').split(/\r?\n/);
    if (!lines.length) return [];
    const hdr = lines[0].split('\t');
    const out = [];
    for (let i = 1; i < lines.length; i++) {
      if (!lines[i]) continue;
      const cols = lines[i].split('\t');
      const obj = {};
      for (let j = 0; j < hdr.length; j++) obj[hdr[j]] = cols[j] ?? '';
      out.push(obj);
    }
    return out;
  }

  async function loadStatic(key, loader) {
    if (state.cache[key]) return state.cache[key];
    const val = await loader();
    state.cache[key] = val;
    return val;
  }

  const getVariants = () => loadStatic('variants', async () => JSON.parse(await fetchTextSmart('tools/data/variants.json.gz')));
  const getReigns = () => loadStatic('reigns', async () => parseTSV(await fetchTextSmart('tools/data/reigns.tsv')));
  const getUnits = () => loadStatic('units', async () => parseTSV(await fetchTextSmart('tools/data/units.tsv')));
  const getCharDict = () => loadStatic('charDict', async () => {
    const rows = parseTSV(await fetchTextSmart('tools/data/char_dict.tsv.gz'));
    const m = new Map();
    for (const r of rows) m.set(r.char, r);
    return m;
  });
  const getShuowen = () => loadStatic('shuowen', async () => {
    const rows = parseTSV(await fetchTextSmart('tools/data/shuowen.tsv.gz'));
    const m = new Map();
    for (const r of rows) {
      if (!m.has(r.char)) m.set(r.char, []);
      m.get(r.char).push(r);
      if (r.char_simp !== r.char) {
        if (!m.has(r.char_simp)) m.set(r.char_simp, []);
        m.get(r.char_simp).push(r);
      }
    }
    return m;
  });
  const getGuangyun = () => loadStatic('guangyun', async () => {
    const rows = parseTSV(await fetchTextSmart('tools/data/guangyun.tsv.gz'));
    const byChar = new Map(), byXy = new Map(), byYm = new Map();
    for (const r of rows) {
      for (const k of (r.char === r.char_simp ? [r.char] : [r.char, r.char_simp])) {
        if (!byChar.has(k)) byChar.set(k, []);
        byChar.get(k).push(r);
      }
      if (!byXy.has(r.xiaoyun)) byXy.set(r.xiaoyun, []);
      byXy.get(r.xiaoyun).push(r.char);
      if (!byYm.has(r.yunmu)) byYm.set(r.yunmu, []);
      byYm.get(r.yunmu).push(r.char);
    }
    return { rows, byChar, byXy, byYm };
  });
  const getSiku = () => loadStatic('siku', async () => parseTSV(await fetchTextSmart('tools/data/siku_tiyao.tsv.gz')));
  const getDzgCatalog = () => loadStatic('dzg', async () => {
    const [dzg, tiers, cbdb, bud] = await Promise.all([
      fetchTextSmart('目录/殆知阁.csv').then(parseCSV),
      fetchTextSmart('目录/质量分级清单.csv').then(parseCSV),
      fetchTextSmart('目录/人物书目关联.csv').then(parseCSV),
      fetchTextSmart('目录/佛典书目关联.csv').then(parseCSV),
    ]);
    const tierM = new Map(tiers.map((r) => [r['路径'], r]));
    const cbdbM = new Map(cbdb.filter((r) => r['殆知阁路径']).map((r) => [r['殆知阁路径'], r]));
    const budM = new Map(bud.filter((r) => r['殆知阁路径']).map((r) => [r['殆知阁路径'], r]));
    return { dzg, tierM, cbdb, cbdbM, bud, budM };
  });
  const getGazetteers = () => loadStatic('gaz', async () => parseCSV(await fetchTextSmart('目录/地名方志索引.csv')));

  async function normStrStatic(s) {
    const v = await getVariants();
    const t2s = v.t2s || {};
    let out = '';
    for (const ch of (s || '')) out += t2s[ch] || ch;
    return out;
  }
  async function getCharVarsStatic(ch, mode = 'strict') {
    const v = await getVariants();
    let res = ch;
    for (const c of (v.strict?.[ch] || '')) if (!res.includes(c)) res += c;
    if (mode === 'broad') {
      for (const c of (v.broad_extra?.[ch] || '')) if (!res.includes(c)) res += c;
    }
    return res;
  }

  async function apiGet(path) {
    const resp = await fetch(path);
    const data = await resp.json();
    if (!resp.ok || data.error) throw new Error(data.error || `HTTP ${resp.status}`);
    return data;
  }

  // =========================================================================
  // 古籍阅读器（本地直读 / GitHub Pages 走 Raw CORS 直读全文！）
  // =========================================================================
  function stripFrontmatter(txt) {
    return txt.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '').replace(/<!--[\s\S]*?-->/g, '');
  }

  async function openReader(relPath, partIdx = 0) {
    const modal = $('#readerModal');
    const body = $('#readerBody');
    const sel = $('#readerPartSelect');
    modal.classList.add('open');
    body.textContent = '正在载入古籍精校正文…';
    sel.style.display = 'none';
    state.readerCurrent = { path: relPath, part: partIdx };

    try {
      if (state.mode === 'local') {
        const d = await apiGet(`/api/show?path=${encodeURIComponent(relPath)}&part=${partIdx}`);
        $('#readerTitle').textContent = d.book || relPath;
        $('#readerPath').textContent = d.path;
        $('#readerTier').className = `tier tier-${d.tier || 'S'}`;
        $('#readerTier').textContent = d.tier && d.tier !== '-' ? `${d.tier}级` : '';
        $('#readerGhLink').href = GH_BLOB + d.path.split('/').map(encodeURIComponent).join('/');
        if (d.parts && d.parts.length > 1) {
          sel.style.display = '';
          sel.innerHTML = d.parts.map((p, idx) => `<option value="${idx}" ${idx === d.part_index ? 'selected' : ''}>第 ${idx + 1} / ${d.parts.length} 分卷</option>`).join('');
          sel.onchange = () => openReader(d.book_path, Number(sel.value));
        }
        body.textContent = d.content + (d.truncated ? '\n\n……（单卷过长，已截断前 25 万字；命令行运行 guji.py show 可输出完整正文）' : '');
      } else {
        // GitHub Pages 静态模式：直接通过 GitHub Raw CORS 读取任意一卷正文！
        let fetchPath = relPath;
        let parts = [];
        if (relPath.toLowerCase().endsWith('/readme.md')) {
          const readmeTxt = await (await fetch(RAW_BASE + relPath.split('/').map(encodeURIComponent).join('/'))).text();
          const dir = relPath.slice(0, -'README.md'.length);
          const matches = [...readmeTxt.matchAll(/\[(\d+)\]\((\d+\.md)\)/g)];
          parts = matches.map((m) => dir + m[2]);
          if (parts.length) fetchPath = parts[Math.max(0, Math.min(partIdx, parts.length - 1))];
        }
        const rawResp = await fetch(RAW_BASE + fetchPath.split('/').map(encodeURIComponent).join('/'));
        if (!rawResp.ok) throw new Error(`从 GitHub 读取原文失败 (${rawResp.status})`);
        const txt = stripFrontmatter(await rawResp.text());
        $('#readerTitle').textContent = relPath.split('/').slice(-2).join(' · ').replace(/\.md$/i, '');
        $('#readerPath').textContent = fetchPath + '（直连 GitHub 原文）';
        $('#readerTier').textContent = '原文';
        $('#readerTier').className = 'tier tier-S';
        $('#readerGhLink').href = GH_BLOB + fetchPath.split('/').map(encodeURIComponent).join('/');
        if (parts.length > 1) {
          sel.style.display = '';
          sel.innerHTML = parts.map((p, idx) => `<option value="${idx}" ${idx === partIdx ? 'selected' : ''}>第 ${idx + 1} / ${parts.length} 分卷</option>`).join('');
          sel.onchange = () => openReader(relPath, Number(sel.value));
        }
        body.textContent = txt.slice(0, 250000);
      }
      body.scrollTop = 0;
    } catch (err) {
      body.textContent = '加载失败：' + err.message;
    }
  }
  window.openReader = openReader;

  // =========================================================================
  // 跨标签跳转辅助函数（点人物/地名/检索无缝联动！）
  // =========================================================================
  function jumpTo(tab, query, extra = {}) {
    state.activeTab = tab;
    document.querySelectorAll('.tab-btn').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
    renderTab(tab, { q: query, ...extra });
  }
  window.jumpTo = jumpTo;

  function staticUpgradeHint(featureName) {
    return `<div class="notice-box">
      <strong>提示：</strong>当前为 <strong>GitHub Pages 公开在线版</strong>（零安装直接浏览）。${esc(featureName)}依托本地 SQLite 索引（25.5 GB FTS5 / 370 MB 十大权威库），克隆仓库后运行以下两条命令即可在本地浏览器打开完整满血版：<br/>
      <code>python tools/guji.py sync</code> &nbsp;→&nbsp; <code>python tools/guji.py serve</code>
    </div>`;
  }

  // =========================================================================
  // 9 大研究功能标签渲染器
  // =========================================================================
  function renderTab(tab, preset = {}) {
    const panel = $('#panel');
    if (tab === 'grep') renderGrepTab(panel, preset);
    else if (tab === 'books') renderBooksTab(panel, preset);
    else if (tab === 'person') renderPersonTab(panel, preset);
    else if (tab === 'place') renderPlaceTab(panel, preset);
    else if (tab === 'char') renderCharTab(panel, preset);
    else if (tab === 'era') renderEraTab(panel, preset);
    else if (tab === 'office') renderOfficeTab(panel, preset);
    else if (tab === 'unit') renderUnitTab(panel, preset);
    else if (tab === 'dict') renderDictTab(panel, preset);
  }

  // --- 1. 全文检索 ---
  function renderGrepTab(panel, preset) {
    const isStatic = state.mode === 'static';
    panel.innerHTML = `
      ${isStatic ? staticUpgradeHint('17.45 亿字符 1.5–17 毫秒级全文检索') : ''}
      <div class="search-bar">
        <input id="grepQ" class="search-input" placeholder="输入 3 字以上经典文句、人名或专名（支持 Unihan 简繁/异体自动展开）…" value="${esc(preset.q || '')}" />
        <select id="grepVar" class="search-select">
          <option value="strict" ${(preset.variants ?? 'strict') === 'strict' ? 'selected' : ''}>精准异体/简繁展开</option>
          <option value="broad" ${preset.variants === 'broad' ? 'selected' : ''}>广义语义异体展开</option>
          <option value="" ${preset.variants === '' ? 'selected' : ''}>仅精确原字</option>
        </select>
        <select id="grepPrefix" class="search-select">
          <option value="">全量去重库（殆知阁+Kanripo增量）</option>
          <option value="殆知阁/史藏">史藏</option>
          <option value="殆知阁/儒藏">儒藏</option>
          <option value="殆知阁/子藏">子藏</option>
          <option value="殆知阁/集藏">集藏</option>
          <option value="殆知阁/佛藏">佛藏</option>
          <option value="殆知阁/道藏">道藏</option>
          <option value="殆知阁/医藏">医藏</option>
          <option value="殆知阁/诗藏">诗藏</option>
          <option value="殆知阁/易藏">易藏</option>
          <option value="殆知阁/艺藏">艺藏</option>
          <option value="Kanripo">Kanripo 832部增量</option>
        </select>
        <button id="grepGo" class="btn-primary">毫秒检索</button>
      </div>
      <div class="examples">
        示例：
        ${['昭慈永佑𣪁宫', '蔡仕舢', '尚书大传', '貂襜褕', '嘉祐三年', '学而时习之', '疏称'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="grepOut"></div>
    `;
    if (preset.prefix) $('#grepPrefix').value = preset.prefix;

    const run = async () => {
      const q = $('#grepQ').value.trim();
      const out = $('#grepOut');
      if (!q) return;
      if (state.mode === 'static') {
        out.innerHTML = `<div class="empty">公开静态版暂无法在浏览器加载 25.5 GB 全文索引；您可以点击「<a href="#" onclick="jumpTo('books','${esc(q)}');return false">书目与四库提要</a>」检索 15,694 部书目与 9,838 部四库提要，或在本地启动 <code>python tools/guji.py serve</code> 使用 17.45 亿字符毫秒全文检索。</div>`;
        return;
      }
      out.innerHTML = '<div class="loading">正在从 17.45 亿字符 FTS5 全文索引检索…</div>';
      try {
        const p = $('#grepPrefix').value;
        const v = $('#grepVar').value;
        const d = await apiGet(`/api/grep?q=${encodeURIComponent(q)}&p=${encodeURIComponent(p)}&variants=${encodeURIComponent(v)}&n=50`);
        if (!d.hits.length) {
          out.innerHTML = '<div class="empty">未检得匹配文句，可尝试切换「广义语义异体展开」或缩短关键词。</div>';
          return;
        }
        out.innerHTML = `
          <div class="meta-bar">
            <span>命中 <strong>${d.count}</strong> 条（引擎：<code>${esc(d.engine)}</code> · 异体模式：<code>${esc(d.variants || '精确')}</code>）</span>
            <span>耗时 <strong>${d.elapsed_ms} ms</strong></span>
          </div>
          ${d.hits.map((h) => `
            <div class="result-card">
              <div class="card-head">
                <div>
                  <span class="tier tier-${esc(h.tier)}">${esc(h.tier)}</span>
                  <span class="card-title">${esc(h.book)}</span>
                  <span class="card-meta" style="margin-left:8px">${esc(h.category)} · ${esc(h.path)}:${h.line}</span>
                </div>
                <button class="btn-secondary" onclick="openReader('${esc(h.path)}')">阅读本卷</button>
              </div>
              <div class="snippet">…${esc(h.before)}<mark>${esc(h.match)}</mark>${esc(h.after)}…</div>
            </div>
          `).join('')}
        `;
      } catch (e) {
        out.innerHTML = `<div class="empty">检索出错：${esc(e.message)}</div>`;
      }
    };
    $('#grepGo').onclick = run;
    $('#grepQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#grepQ').value = el.dataset.ex; run(); });
    if (preset.q) run();
  }

  // --- 2. 书目与四库全书总目提要 ---
  function renderBooksTab(panel, preset) {
    panel.innerHTML = `
      <div class="search-bar">
        <input id="bookQ" class="search-input" placeholder="输入书名、CBDB/DILA 作者或大藏经号（如 资治通鉴、苏轼、金刚经、T0262）…" value="${esc(preset.q || '')}" />
        <select id="bookTier" class="search-select">
          <option value="">全部质量等级</option>
          <option value="S">S 级（零残码核心精校）</option>
          <option value="S,A">S+A 级（4.85亿字零残码）</option>
          <option value="S,A,B">S+A+B 级（10.82亿字高可用）</option>
        </select>
        <select id="bookCat" class="search-select">
          <option value="">全部十大部类</option>
          ${['史藏','儒藏','子藏','集藏','佛藏','道藏','医藏','诗藏','易藏','艺藏'].map((c) => `<option value="${c}">${c}</option>`).join('')}
        </select>
        <button id="bookGo" class="btn-primary">查书与提要</button>
      </div>
      <div class="examples">
        示例：
        ${['资治通鉴', '史记', '东坡志林', '论语', '金刚般若波罗蜜经', '清实录光绪朝实录', '本草纲目'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="bookOut"></div>
    `;
    const run = async () => {
      const q = $('#bookQ').value.trim();
      const tier = $('#bookTier').value;
      const cat = $('#bookCat').value;
      const out = $('#bookOut');
      out.innerHTML = '<div class="loading">正在检索 15,694 部馆藏书目与 9,838 部《四库全书总目提要》…</div>';
      try {
        let items = [], siku = [], ms = 0;
        const t0 = performance.now();
        if (state.mode === 'local') {
          const [fRes, bRes] = await Promise.all([
            apiGet(`/api/find?q=${encodeURIComponent(q)}&tier=${encodeURIComponent(tier)}&category=${encodeURIComponent(cat)}&n=40`),
            q ? apiGet(`/api/book?q=${encodeURIComponent(q)}&n=6`) : Promise.resolve({ siku: [] }),
          ]);
          items = fRes.items || [];
          siku = bRes.siku || [];
          ms = Math.round(performance.now() - t0);
        } else {
          const [{ dzg, tierM, cbdbM, budM }, sikuRows, qn] = await Promise.all([
            getDzgCatalog(),
            q ? getSiku() : Promise.resolve([]),
            normStrStatic(q),
          ]);
          const allowT = tier ? new Set(tier.split(',')) : null;
          for (const r of dzg) {
            if (cat && !r['分类'].startsWith(cat)) continue;
            const ti = tierM.get(r['路径']) || {};
            const tr = ti['等级'] || '-';
            if (allowT && !allowT.has(tr)) continue;
            const cl = cbdbM.get(r['路径']);
            const bl = budM.get(r['路径']);
            if (qn) {
              const hay = await normStrStatic(r['书名'] + ' ' + (cl?.['CBDB规范名'] || '') + ' ' + (bl?.['DILA规范名'] || '') + ' ' + (bl?.['大藏经编号'] || ''));
              if (!hay.includes(qn)) continue;
            }
            items.push({
              tier: tr, title: r['书名'], category: r['分类'], chars: Number(r['字数'] || 0),
              pua: Number(ti['PUA残码数'] || 0), status: r['对照状态'], kr_id: r['Kanripo主对应'] || '',
              dynasty: cl?.['朝代'] || bl?.['朝代'] || '', author: cl?.['CBDB规范名'] || bl?.['DILA规范名'] || '',
              cbdb_id: cl?.['CBDB_ID'] || '', dila_id: bl?.['DILA人物ID'] || '', canon_id: bl?.['大藏经编号'] || '',
              path: r['路径'],
            });
            if (items.length >= 40) break;
          }
          if (qn) {
            const qClean = qn.replace(/[\s·\-《》]+/g, '');
            siku = sikuRows.filter((s) => s.title_norm === qClean || (qClean.length >= 2 && s.title_norm.includes(qClean)))
              .sort((a, b) => (a.title_norm === qClean ? 0 : 1) - (b.title_norm === qClean ? 0 : 1))
              .slice(0, 6);
          }
          ms = Math.round(performance.now() - t0);
        }

        let html = `<div class="meta-bar"><span>馆藏命中 <strong>${items.length}</strong> 部 · 《四库提要》命中 <strong>${siku.length}</strong> 条</span><span>耗时 <strong>${ms} ms</strong></span></div>`;
        if (siku.length) {
          html += `<div class="section-h">《钦定四库全书总目提要》官修权威解题</div>`;
          html += siku.map((s) => `
            <div class="result-card">
              <div class="card-head">
                <div><span class="chip gold">${esc(s.cat)}</span> <span class="card-title">《${esc(s.title)}》</span> <span class="card-meta">${esc(s.vols)}</span></div>
                ${s.dzg_path ? `<button class="btn-secondary" onclick="openReader('${esc(s.dzg_path)}')">阅读馆藏正文</button>` : ''}
              </div>
              <div class="snippet" style="font-size:14.5px">${esc(s.abstract.slice(0, 480))}${s.abstract.length > 480 ? '…' : ''}</div>
            </div>
          `).join('');
        }
        if (items.length) {
          html += `<div class="section-h">馆藏精校书目（点击「阅读正文」直达内置古籍阅读器）</div>`;
          html += items.map((it) => `
            <div class="result-card">
              <div class="card-head">
                <div>
                  <span class="tier tier-${esc(it.tier)}">${esc(it.tier)}级</span>
                  <span class="card-title">${esc(it.title)}</span>
                  ${it.author ? `<span class="chip jade" style="margin-left:8px" onclick="jumpTo('person','${esc(it.author)}')">${esc(it.dynasty ? it.dynasty + '·' : '')}${esc(it.author)}</span>` : ''}
                  ${it.canon_id ? `<span class="chip gold">${esc(it.canon_id)}</span>` : ''}
                </div>
                <button class="btn-primary" style="padding:5px 12px;font-size:13px" onclick="openReader('${esc(it.path)}')">阅读正文</button>
              </div>
              <div class="card-meta">${esc(it.category)} · ${it.chars.toLocaleString()} 字 · PUA 残码:${it.pua} · ${esc(it.status)}${it.kr_id ? ' · ' + esc(it.kr_id) : ''} · <code>${esc(it.path)}</code></div>
            </div>
          `).join('');
        } else if (!siku.length) {
          html += '<div class="empty">未检得匹配典籍。</div>';
        }
        out.innerHTML = html;
      } catch (e) {
        out.innerHTML = `<div class="empty">查询失败：${esc(e.message)}</div>`;
      }
    };
    $('#bookGo').onclick = run;
    $('#bookQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#bookQ').value = el.dataset.ex; run(); });
    if (preset.q) run();
  }

  // --- 3. 人物与关系网 (CBDB 64.9万 + DILA 5.2万) ---
  function renderPersonTab(panel, preset) {
    panel.innerHTML = `
      ${state.mode === 'static' ? staticUpgradeHint('64.9 万全量 CBDB 社会关系网与 5.2 万完整 DILA 人物小传（当前公开版支持检索 3,516 位馆藏著者与 9,474 部著述）') : ''}
      <div class="search-bar">
        <input id="perQ" class="search-input" placeholder="输入人名、字号、尊号、CBDB ID 或 DILA ID（如 苏轼、东坡、玄奘、唐三藏、鸠摩罗什、智顗）…" value="${esc(preset.q || '')}" />
        <input id="perDy" class="search-input" style="max-width:130px;min-width:100px" placeholder="限朝代(可选)" value="${esc(preset.dynasty || '')}" />
        <button id="perGo" class="btn-primary">双库查人物</button>
      </div>
      <div class="examples">
        示例：
        ${['苏轼', '东坡', '朱熹', '玄奘', '唐三藏', '鸠摩罗什', '智顗', '王安石', '司马光'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="perOut"></div>
    `;
    const run = async () => {
      const q = $('#perQ').value.trim();
      const dy = $('#perDy').value.trim();
      const out = $('#perOut');
      if (!q) return;
      out.innerHTML = '<div class="loading">正在双库检索 Harvard CBDB + 法鼓 DILA 佛学人物规范库…</div>';
      try {
        if (state.mode === 'local') {
          const d = await apiGet(`/api/person?q=${encodeURIComponent(q)}&dynasty=${encodeURIComponent(dy)}&limit=6`);
          if (!d.cbdb.length && !d.dila.length) {
            out.innerHTML = `<div class="empty">在 CBDB（64.9万）与 DILA（5.2万）人物库中均未检得「${esc(q)}」。</div>`;
            return;
          }
          let html = `<div class="meta-bar"><span>CBDB 命中 <strong>${d.cbdb.length}</strong> 位 · DILA 佛学命中 <strong>${d.dila.length}</strong> 位</span><span>耗时 <strong>${d.elapsed_ms} ms</strong></span></div>`;
          for (const p of d.cbdb) {
            const life = (p.birth_year || p.death_year) ? `${fmtYear(p.birth_year)}–${fmtYear(p.death_year)}` : (p.index_year ? `指数年 ${fmtYear(p.index_year)}` : '生卒未详');
            html += `
              <div class="result-card">
                <div class="card-head">
                  <div>
                    <span class="chip jade">Harvard CBDB #${p.id}</span>
                    <span class="card-title">${esc(p.name)}</span>
                    <span class="card-meta" style="margin-left:8px">${esc(p.pinyin)} · ${esc(p.dynasty || '朝代未详')} · ${esc(life)}</span>
                  </div>
                  <div style="display:flex;gap:6px">
                    <button class="btn-secondary" onclick="jumpTo('grep','${esc(p.name)}')">搜全库语料</button>
                    <a class="btn-secondary" href="${esc(p.url)}" target="_blank" rel="noopener">CBDB 原页</a>
                  </div>
                </div>
                <div class="kv-grid">
                  ${p.native_place ? `<div class="k">籍贯坐标</div><div class="v"><span class="chip" onclick="jumpTo('place','${esc(p.native_place)}')">${esc(p.native_place)}</span>${p.lon ? ` (${p.lon.toFixed(3)}E, ${p.lat.toFixed(3)}N)` : ''}</div>` : ''}
                  ${p.altnames.length ? `<div class="k">字号别称</div><div class="v">${p.altnames.map((a) => `<span class="chip">${esc(a.name)}${a.type ? '(' + esc(a.type) + ')' : ''}</span>`).join(' ')}</div>` : ''}
                  ${p.entries.length ? `<div class="k">科举入仕</div><div class="v">${p.entries.map((e) => `${e.year ? fmtYear(e.year) + '年 ' : ''}${esc(e.desc)}${e.rank ? '(' + esc(e.rank) + ')' : ''}`).join('；')}</div>` : ''}
                  ${p.offices.length ? `<div class="k">主要历官</div><div class="v">${p.offices.map((o) => `<span class="chip" onclick="jumpTo('office','${esc(o)}')">${esc(o)}</span>`).join(' ')}</div>` : ''}
                  ${p.books.length ? `<div class="k">馆藏著述 (${p.books.length})</div><div class="v">${p.books.slice(0, 14).map((b) => `<div style="margin:3px 0"><span class="tier tier-${esc(b.tier)}">${esc(b.tier)}</span> <a href="#" onclick="openReader('${esc(b.path)}');return false">${esc(b.title)}</a></div>`).join('')}</div>` : ''}
                  ${p.kinship.length ? `<div class="k">亲属网络</div><div class="v">${p.kinship.map((k) => `<span class="chip" onclick="jumpTo('person','${k.id}')">${esc(k.rel)}: ${esc(k.name)}</span>`).join(' ')}</div>` : ''}
                  ${p.assoc.length ? `<div class="k">社会交游</div><div class="v">${p.assoc.map((a) => `<span class="chip accent" onclick="jumpTo('person','${a.id}')">${esc(a.rel)}: ${esc(a.name)}</span>`).join(' ')}</div>` : ''}
                </div>
              </div>
            `;
          }
          for (const p of d.dila) {
            const life = (p.birth_year || p.death_year) ? `${fmtYear(p.birth_year)}–${fmtYear(p.death_year)}` : '生卒未详';
            html += `
              <div class="result-card">
                <div class="card-head">
                  <div>
                    <span class="chip gold">DILA 佛学人物 ${esc(p.id)}</span>
                    <span class="card-title">${esc(p.name)}</span>
                    <span class="card-meta" style="margin-left:8px">${esc(p.dynasty || '朝代未详')} · ${esc(life)}${p.is_monk ? ' · 僧伽' : ''}</span>
                  </div>
                  <div style="display:flex;gap:6px">
                    <button class="btn-secondary" onclick="jumpTo('grep','${esc(p.name)}')">搜全库语料</button>
                    <a class="btn-secondary" href="${esc(p.url)}" target="_blank" rel="noopener">DILA 原页</a>
                  </div>
                </div>
                <div class="kv-grid">
                  ${p.origin ? `<div class="k">籍贯/出身</div><div class="v">${esc(p.origin)}</div>` : ''}
                  ${p.altnames ? `<div class="k">别名尊号</div><div class="v">${esc(p.altnames)}</div>` : ''}
                  ${p.concise ? `<div class="k">学者小传</div><div class="v">${esc(p.concise)}</div>` : ''}
                  ${p.books.length ? `<div class="k">佛藏译著 (${p.books.length})</div><div class="v">${p.books.slice(0, 14).map((b) => `<div style="margin:3px 0"><span class="tier tier-${esc(b.tier)}">${esc(b.tier)}</span> ${b.canon_id ? `<code>${esc(b.canon_id)}</code> ` : ''}<a href="#" onclick="openReader('${esc(b.path)}');return false">${esc(b.title)}</a></div>`).join('')}</div>` : ''}
                </div>
              </div>
            `;
          }
          out.innerHTML = html;
        } else {
          // 静态公开模式：从 人物书目关联.csv + 佛典书目关联.csv 检索
          const [{ cbdb, bud }, qn, dyn] = await Promise.all([getDzgCatalog(), normStrStatic(q), normStrStatic(dy)]);
          const byC = new Map(), byD = new Map();
          for (const r of cbdb) {
            if (dyn && !(await normStrStatic(r['朝代'])).includes(dyn)) continue;
            const hay = await normStrStatic(r['CBDB规范名'] + ' ' + r['目录作者'] + ' ' + r['别称字号'] + ' ' + r['CBDB_ID']);
            if (hay.includes(qn)) {
              if (!byC.has(r['CBDB_ID'])) byC.set(r['CBDB_ID'], []);
              byC.get(r['CBDB_ID']).push(r);
            }
          }
          for (const r of bud) {
            if (dyn && !(await normStrStatic(r['朝代'])).includes(dyn)) continue;
            const hay = await normStrStatic(r['DILA规范名'] + ' ' + r['DILA人物ID']);
            if (hay.includes(qn)) {
              if (!byD.has(r['DILA人物ID'])) byD.set(r['DILA人物ID'], []);
              byD.get(r['DILA人物ID']).push(r);
            }
          }
          if (!byC.size && !byD.size) {
            out.innerHTML = `<div class="empty">内置馆藏著者表中未检得「${esc(q)}」；本地启动满血版可查全部 64.9 万 CBDB + 5.2 万 DILA 人物。</div>`;
            return;
          }
          let html = '';
          for (const [id, books] of [...byC.entries()].slice(0, 6)) {
            const b0 = books[0];
            html += `<div class="result-card"><div class="card-head"><div><span class="chip jade">CBDB #${esc(id)}</span> <span class="card-title">${esc(b0['CBDB规范名'])}</span> <span class="card-meta">${esc(b0['朝代'])} · ${fmtYear(b0['生年'])}–${fmtYear(b0['卒年'])} · ${esc(b0['籍贯'])}</span></div><a class="btn-secondary" href="${esc(b0['CBDB链接'])}" target="_blank">CBDB</a></div><div class="kv-grid">${b0['别称字号'] ? `<div class="k">别称字号</div><div class="v">${esc(b0['别称字号'])}</div>` : ''}<div class="k">馆藏著述 (${books.length})</div><div class="v">${books.slice(0, 12).map((b) => `<div><span class="tier tier-${esc(b['质量等级'])}">${esc(b['质量等级'])}</span> <a href="#" onclick="openReader('${esc(b['殆知阁路径'])}');return false">${esc(b['书名'])}</a></div>`).join('')}</div></div></div>`;
          }
          for (const [id, books] of [...byD.entries()].slice(0, 6)) {
            const b0 = books[0];
            html += `<div class="result-card"><div class="card-head"><div><span class="chip gold">DILA ${esc(id)}</span> <span class="card-title">${esc(b0['DILA规范名'])}</span> <span class="card-meta">${esc(b0['朝代'])} · ${fmtYear(b0['生年'])}–${fmtYear(b0['卒年'])}</span></div><a class="btn-secondary" href="${esc(b0['DILA链接'])}" target="_blank">DILA</a></div><div class="kv-grid"><div class="k">佛藏译著 (${books.length})</div><div class="v">${books.slice(0, 12).map((b) => `<div><span class="tier tier-${esc(b['质量等级'])}">${esc(b['质量等级'])}</span> ${b['大藏经编号'] ? `<code>${esc(b['大藏经编号'])}</code> ` : ''}<a href="#" onclick="openReader('${esc(b['殆知阁路径'])}');return false">${esc(b['书名'])}</a></div>`).join('')}</div></div></div>`;
          }
          out.innerHTML = html;
        }
      } catch (e) {
        out.innerHTML = `<div class="empty">检索出错：${esc(e.message)}</div>`;
      }
    };
    $('#perGo').onclick = run;
    $('#perQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#perQ').value = el.dataset.ex; run(); });
    if (preset.q) run();
  }

  // --- 4. 历史地理与圣地 (CHGIS TGAZ 8.2万 + DILA 5.9万 + CBDB 3万 + 方志) ---
  function renderPlaceTab(panel, preset) {
    panel.innerHTML = `
      ${state.mode === 'static' ? staticUpgradeHint('CHGIS TGAZ 8.2 万历史政区时间切片与 DILA 5.9 万圣地古寺（当前公开版支持检索 151 部馆藏方志与经纬度）') : ''}
      <div class="search-bar">
        <input id="plQ" class="search-input" placeholder="输入古地名、府州县、名山或古寺（如 长安、临安、五台山、大慈恩寺、少林寺）…" value="${esc(preset.q || '')}" />
        <input id="plYear" class="search-input" style="max-width:150px;min-width:110px" placeholder="公元年切片(如 -200)" value="${esc(preset.year || '')}" />
        <button id="plGo" class="btn-primary">三库查地理</button>
      </div>
      <div class="examples">
        示例：
        ${[['长安','-200'], ['临安','1200'], ['五台山',''], ['大慈恩寺',''], ['少林寺',''], ['洛阳','300'], ['苏州','']].map(([w, y]) => `<span class="chip" data-ex="${esc(w)}" data-yr="${esc(y)}">${esc(w)}${y ? ' (' + y + ')' : ''}</span>`).join('')}
      </div>
      <div id="plOut"></div>
    `;
    const run = async () => {
      const q = $('#plQ').value.trim();
      const yr = $('#plYear').value.trim();
      const out = $('#plOut');
      if (!q) return;
      out.innerHTML = '<div class="loading">正在查询 CHGIS TGAZ + DILA 圣地古寺 + CBDB + 馆藏方志…</div>';
      try {
        if (state.mode === 'local') {
          const d = await apiGet(`/api/place?q=${encodeURIComponent(q)}&year=${encodeURIComponent(yr)}`);
          let html = `<div class="meta-bar"><span>TGAZ ${d.tgaz.length} · DILA ${d.dila.length} · CBDB ${d.cbdb.length} · 方志 ${d.gazetteers.length}</span><span>耗时 <strong>${d.elapsed_ms} ms</strong></span></div>`;
          const mapLink = (lon, lat) => (lon && lat && (lon !== 0 || lat !== 0)) ? `<a class="chip jade" href="https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=10/${lat}/${lon}" target="_blank" rel="noopener">${lon.toFixed(4)}E, ${lat.toFixed(4)}N ↗</a>` : '';
          if (d.tgaz.length) {
            html += `<div class="section-h">Harvard–Fudan CHGIS TGAZ 历史政区（763 BCE–1911 CE）</div>`;
            html += d.tgaz.map((r) => `
              <div class="result-card">
                <div class="card-head">
                  <div><span class="chip jade">${esc(r.id)}</span> <span class="card-title">${esc(r.name)}</span> <span class="card-meta">(${esc(r.ftype || '-')}) · ${fmtYear(r.beg_yr)}..${fmtYear(r.end_yr)}${r.parent ? ' · 隶属:' + esc(r.parent) : ''}</span></div>
                  ${mapLink(r.lon, r.lat)}
                </div>
                ${r.present_loc ? `<div class="card-meta"><strong>今地对应：</strong>${esc(r.present_loc)}</div>` : ''}
                ${r.note ? `<div class="snippet" style="font-size:13.5px;margin-top:6px">${esc(r.note)}</div>` : ''}
              </div>
            `).join('');
          }
          if (d.dila.length) {
            html += `<div class="section-h">法鼓 DILA 佛学圣地 / 寺院 / 名山 / 古国</div>`;
            html += d.dila.map((r) => `
              <div class="result-card">
                <div class="card-head">
                  <div><span class="chip gold">${esc(r.id)}</span> <span class="card-title">${esc(r.name)}</span> <span class="card-meta">${esc(r.category || '-')} · ${esc(r.district || '-')}</span></div>
                  ${mapLink(r.lon, r.lat)}
                </div>
                ${r.altnames ? `<div class="card-meta">别名：${esc(r.altnames)}</div>` : ''}
                ${r.note ? `<div class="snippet" style="font-size:13.5px;margin-top:6px">${esc(r.note)}</div>` : ''}
              </div>
            `).join('');
          }
          if (d.gazetteers.length) {
            html += `<div class="section-h">馆藏相关地方志与地理典籍</div>`;
            html += d.gazetteers.map((g) => `<div class="result-card"><span class="tier tier-${esc(g.tier)}">${esc(g.tier)}</span> <a href="#" onclick="openReader('${esc(g.path)}');return false"><strong>${esc(g.title)}</strong></a> <span class="card-meta">(${esc(g.place)} · ${esc(g.category)})</span></div>`).join('');
          }
          if (!d.tgaz.length && !d.dila.length && !d.cbdb.length && !d.gazetteers.length) {
            html += `<div class="empty">未检得历史地名「${esc(q)}」。</div>`;
          }
          out.innerHTML = html;
        } else {
          const [gaz, qn] = await Promise.all([getGazetteers(), normStrStatic(q)]);
          const hits = [];
          for (const g of gaz) {
            if ((await normStrStatic(g['地名'] + ' ' + g['书名'])).includes(qn)) hits.push(g);
          }
          if (!hits.length) {
            out.innerHTML = `<div class="empty">内置 151 部方志索引中未检得「${esc(q)}」；本地满血版可查 8.2 万 CHGIS TGAZ + 5.9 万 DILA 圣地古寺。</div>`;
            return;
          }
          out.innerHTML = hits.map((g) => `
            <div class="result-card">
              <div class="card-head">
                <div><span class="tier tier-${esc(g['质量等级'])}">${esc(g['质量等级'])}</span> <a href="#" onclick="openReader('${esc(g['路径'])}');return false"><strong>${esc(g['书名'])}</strong></a> <span class="card-meta">${esc(g['地名'])} (${esc(g['政区级别'])}, 隶属:${esc(g['上级政区'])})</span></div>
                ${g['经度'] && g['纬度'] ? `<a class="chip jade" href="https://www.openstreetmap.org/?mlat=${g['纬度']}&mlon=${g['经度']}#map=10/${g['纬度']}/${g['经度']}" target="_blank">${g['经度']}E, ${g['纬度']}N ↗</a>` : ''}
              </div>
            </div>
          `).join('');
        }
      } catch (e) {
        out.innerHTML = `<div class="empty">查询出错：${esc(e.message)}</div>`;
      }
    };
    $('#plGo').onclick = run;
    $('#plQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#plQ').value = el.dataset.ex; $('#plYear').value = el.dataset.yr || ''; run(); });
    if (preset.q) run();
  }

  // --- 5. 五维古籍字典与《广韵》（本地与 GitHub Pages 100% 满血一致！） ---
  function renderCharTab(panel, preset) {
    panel.innerHTML = `
      <div class="search-bar">
        <input id="charQ" class="search-input" placeholder="输入汉字、U+XXXX 码位（查五维字典），或输入韵部如 東平、魚（切换查广韵韵部）…" value="${esc(preset.q || '')}" />
        <select id="charMode" class="search-select">
          <option value="char">五维字典（Unihan+IDS+说文+广韵）</option>
          <option value="rhyme">《大宋重修广韵》小韵/韵部</option>
        </select>
        <button id="charGo" class="btn-primary">查检</button>
      </div>
      <div class="examples">
        字书示例：
        ${['德', '疏', '襜', 'U+23A81', '道', '玄'].map((w) => `<span class="chip" data-cm="char" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
        &nbsp; 广韵示例：
        ${['东', '東平', '魚', '支'].map((w) => `<span class="chip gold" data-cm="rhyme" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="charOut"></div>
    `;
    const run = async () => {
      const q = $('#charQ').value.trim();
      const mode = $('#charMode').value;
      const out = $('#charOut');
      if (!q) return;
      out.innerHTML = '<div class="loading">正在查询 103,004 字 Unihan + CHISE IDS + 《说文解字》 + 《大宋重修广韵》…</div>';
      try {
        const t0 = performance.now();
        if (mode === 'char') {
          let results = [];
          if (state.mode === 'local') {
            results = (await apiGet(`/api/char?q=${encodeURIComponent(q)}`)).results;
          } else {
            const [cd, swM, gy] = await Promise.all([getCharDict(), getShuowen(), getGuangyun()]);
            const chars = [];
            for (const tok of q.split(/\s+/)) {
              if (/^U\+[0-9A-Fa-f]{4,6}$/i.test(tok)) chars.push(String.fromCodePoint(parseInt(tok.slice(2), 16)));
              else for (const ch of tok) if (!chars.includes(ch)) chars.push(ch);
            }
            for (const ch of chars.slice(0, 10)) {
              const cp = ch.codePointAt(0);
              const rec = cd.get(ch) || {};
              const sv = await getCharVarsStatic(ch, 'strict');
              const bv = await getCharVarsStatic(ch, 'broad');
              let rs_fmt = '';
              if (rec.rs && rec.rs.includes('.')) {
                const [rp, rm] = rec.rs.split('.');
                const rn = parseInt(rp.replace("'", ''), 10);
                rs_fmt = `${KANGXI_RADICALS[rn] || ''}部(${rp})+${rm}画`;
              }
              let sw = swM.get(ch) || [];
              if (!sw.length) for (const v of sv) if (swM.get(v)?.length) { sw = swM.get(v); break; }
              let gyH = gy.byChar.get(ch) || [];
              if (!gyH.length) for (const v of sv) if (gy.byChar.get(v)?.length) { gyH = gy.byChar.get(v); break; }
              results.push({
                char: ch, cp: 'U+' + cp.toString(16).toUpperCase().padStart(4, '0'),
                rs_fmt, strokes: rec.strokes || '', ids: rec.ids || '',
                mandarin: rec.mandarin || '', cantonese: rec.cantonese || '', tang: rec.tang || '', fanqie: rec.fanqie || '',
                kangxi: rec.kangxi || '', hanyu: rec.hanyu || '', sbgy: rec.sbgy || '',
                definition: rec.definition || '', strict_variants: sv, broad_variants: bv,
                shuowen: sw.slice(0, 3), guangyun: gyH.slice(0, 6),
              });
            }
          }
          const ms = Math.round(performance.now() - t0);
          out.innerHTML = `<div class="meta-bar"><span>检得 <strong>${results.length}</strong> 字（五维合参）</span><span>耗时 <strong>${ms} ms</strong></span></div>` +
            results.map((r) => `
              <div class="result-card">
                <div class="char-hero">
                  <div class="glyph-box">${esc(r.char)}</div>
                  <div style="flex:1;min-width:260px">
                    <div class="card-head">
                      <div><span class="card-title">${esc(r.char)}</span> <code style="margin-left:8px">${esc(r.cp)}</code> ${r.block ? `<span class="chip">${esc(r.block)}</span>` : ''}</div>
                      <button class="btn-secondary" onclick="jumpTo('grep','${esc(r.char)}')">查语料用例</button>
                    </div>
                    <div class="kv-grid">
                      ${r.rs_fmt || r.strokes ? `<div class="k">部首笔画</div><div class="v">${esc(r.rs_fmt || '-')} · 总 ${esc(r.strokes || '-')} 画</div>` : ''}
                      ${r.ids ? `<div class="k">CHISE IDS</div><div class="v"><code>${esc(r.ids)}</code></div>` : ''}
                      <div class="k">古今读音</div><div class="v">普通话: ${esc(r.mandarin || '-')} | 粤语: ${esc(r.cantonese || '-')} | 中古唐音: ${esc(r.tang || '-')}${r.fanqie ? ' | 反切: ' + esc(r.fanqie) : ''}</div>
                      ${r.kangxi || r.hanyu || r.sbgy ? `<div class="k">辞书页码</div><div class="v">${r.kangxi ? '康熙字典 ' + esc(r.kangxi) + ' · ' : ''}${r.hanyu ? '汉语大字典 ' + esc(r.hanyu) + ' · ' : ''}${r.sbgy ? '宋本广韵 ' + esc(r.sbgy) : ''}</div>` : ''}
                      ${r.definition ? `<div class="k">Unihan释义</div><div class="v">${esc(r.definition)}</div>` : ''}
                      ${r.strict_variants && r.strict_variants.length > 1 ? `<div class="k">等价异体</div><div class="v">${[...r.strict_variants].map((v) => `<span class="chip" onclick="jumpTo('char','${esc(v)}')">${esc(v)}</span>`).join(' ')}</div>` : ''}
                      ${r.shuowen?.length ? `<div class="k">《说文解字》</div><div class="v">${r.shuowen.map((s) => `<div><strong>${esc(s.char)}</strong>（${esc(s.radical)}#${esc(s.id)}）${esc(s.gloss)} ${s.fanqie ? `<code>${esc(s.fanqie)}</code>` : ''}</div>`).join('')}</div>` : ''}
                      ${r.guangyun?.length ? `<div class="k">《广韵》CC0</div><div class="v">${r.guangyun.map((g) => `<div style="margin-bottom:4px"><span class="chip gold">${esc(g.pos)} · ${esc(g.yunmu)}韵 · ${esc(g.fanqie)}切</span> ${esc(g.gloss.slice(0, 140))}${g.gloss.length > 140 ? '…' : ''}</div>`).join('')}</div>` : ''}
                    </div>
                  </div>
                </div>
              </div>
            `).join('');
        } else {
          let d;
          if (state.mode === 'local') {
            d = await apiGet(`/api/rhyme?q=${encodeURIComponent(q)}`);
          } else {
            const gy = await getGuangyun();
            const qn = await normStrStatic(q);
            if ([...q].length === 1) {
              const sv = await getCharVarsStatic(q, 'strict');
              const hits = [];
              const seen = new Set();
              for (const c of [...sv, q]) {
                for (const r of (gy.byChar.get(c) || [])) {
                  const k = r.char + '|' + r.xiaoyun;
                  if (!seen.has(k)) { seen.add(k); hits.push(r); }
                }
              }
              d = {
                mode: 'char',
                items: hits.map((r) => ({
                  ...r,
                  homophones: [...new Set(gy.byXy.get(r.xiaoyun) || [])].join(''),
                  rhyme_chars: [...new Set(gy.byYm.get(r.yunmu) || [])].slice(0, 140).join(''),
                  rhyme_total: new Set(gy.byYm.get(r.yunmu) || []).size,
                })),
              };
            } else {
              const grp = new Map();
              for (const r of gy.rows) {
                if (r.yunmu.includes(q) || r.pos.includes(q) || r.yunmu.includes(qn) || r.pos.includes(qn)) {
                  const k = `${r.xiaoyun}|${r.yunmu}|${r.pos}|${r.fanqie}`;
                  if (!grp.has(k)) grp.set(k, { xiaoyun: r.xiaoyun, yunmu: r.yunmu, pos: r.pos, fanqie: r.fanqie, chars: [] });
                  grp.get(k).chars.push(r.char);
                }
              }
              d = { mode: 'group', total_groups: grp.size, groups: [...grp.values()].slice(0, 50).map((g) => ({ ...g, chars: [...new Set(g.chars)].join('') })) };
            }
          }
          const ms = Math.round(performance.now() - t0);
          if (d.mode === 'char') {
            out.innerHTML = `<div class="meta-bar"><span>《大宋重修广韵》命中 <strong>${d.items.length}</strong> 个音项</span><span>耗时 <strong>${ms} ms</strong></span></div>` +
              (d.items.length ? d.items.map((it) => `
                <div class="result-card">
                  <div class="card-head"><div><span class="card-title">${esc(it.char)}</span> <span class="chip gold">${esc(it.pos)}</span> <span class="chip jade">${esc(it.yunmu)}韵 · ${esc(it.fanqie)}切 · 小韵#${esc(it.xiaoyun)}</span></div></div>
                  <div class="kv-grid">
                    <div class="k">原书古注</div><div class="v">${esc(it.gloss)}</div>
                    <div class="k">小韵同音字</div><div class="v" style="font-family:var(--font-serif);font-size:17px">${esc(it.homophones)}</div>
                    <div class="k">同韵目字 (${it.rhyme_total})</div><div class="v" style="font-family:var(--font-serif)">${esc(it.rhyme_chars)}…</div>
                  </div>
                </div>
              `).join('') : '<div class="empty">《广韵》中未检得该字。</div>');
          } else {
            out.innerHTML = `<div class="meta-bar"><span>共检得 <strong>${d.total_groups}</strong> 个小韵（显示前 ${d.groups.length} 组）</span><span>耗时 <strong>${ms} ms</strong></span></div>` +
              `<div class="table-wrap"><table class="data-table"><thead><tr><th>小韵</th><th>韵目</th><th>音韵地位</th><th>反切</th><th>同音字</th></tr></thead><tbody>` +
              d.groups.map((g) => `<tr><td>#${esc(g.xiaoyun)}</td><td>${esc(g.yunmu)}</td><td>${esc(g.pos)}</td><td>${esc(g.fanqie)}切</td><td style="font-family:var(--font-serif);font-size:16px">${esc(g.chars)}</td></tr>`).join('') +
              `</tbody></table></div>`;
          }
        }
      } catch (e) {
        out.innerHTML = `<div class="empty">查询失败：${esc(e.message)}</div>`;
      }
    };
    $('#charGo').onclick = run;
    $('#charQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => {
      $('#charMode').value = el.dataset.cm || 'char';
      $('#charQ').value = el.dataset.ex;
      run();
    });
    if (preset.q) run();
  }

  // --- 6. 历代年号换算（本地与 GitHub Pages 100% 满血一致！） ---
  function renderEraTab(panel, preset) {
    panel.innerHTML = `
      <div class="search-bar">
        <input id="eraQ" class="search-input" placeholder="输入帝王年号（如 嘉祐三年、乾隆、贞观十七年）或公元年（如 1058、-140、公元前140年）…" value="${esc(preset.q || '')}" />
        <button id="eraGo" class="btn-primary">双向换算</button>
      </div>
      <div class="examples">
        示例：
        ${['嘉祐三年', '1058', '公元前140年', '乾隆', '贞观十七年', '万历十五年', '光绪二十四年'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="eraOut"></div>
    `;
    const run = async () => {
      const q = $('#eraQ').value.trim();
      const out = $('#eraOut');
      if (!q) return;
      out.innerHTML = '<div class="loading">正在换算 DILA + CBDB 965 条历代年号…</div>';
      try {
        let d;
        if (state.mode === 'local') {
          d = await apiGet(`/api/era?q=${encodeURIComponent(q)}`);
        } else {
          const reigns = await getReigns();
          const mYr = q.match(/^(?:公元)?(前|BC|BCE|-)?\s*(\d{1,4})\s*年?$/i);
          if (mYr) {
            let yr = parseInt(mYr[2], 10);
            if (mYr[1]) yr = -yr;
            const hits = [];
            for (const r of reigns) {
              const sy = parseInt(r.start_year, 10), ey = parseInt(r.end_year, 10);
              if (sy <= yr && yr <= ey) {
                const off = yr - sy + 1 - (sy < 0 && yr > 0 ? 1 : 0);
                hits.push({ dynasty: r.dynasty, emperor: r.emperor, era: r.era_trad, era_simp: r.era_simp, offset: off, cn_year: numToCnYear(off), start_year: sy, end_year: ey, source: r.source });
              }
            }
            d = { mode: 'year', year: yr, ganzhi: yearToGanzhi(yr), hits };
          } else {
            const mEra = q.replace(/\s+/g, '').match(/^([\u4e00-\u9fff]{2,4}?)(?:(元|[一二三四五六七八九十廿卅〇零\d]{1,3})年?)?$/);
            if (!mEra) throw new Error('无法解析纪年格式');
            const ep = mEra[1], yn = mEra[2] ? parseCnNum(mEra[2]) : null;
            const en = await normStrStatic(ep);
            const hits = [];
            for (const r of reigns) {
              if (r.era_simp === en || r.era_trad === ep) {
                const sy = parseInt(r.start_year, 10), ey = parseInt(r.end_year, 10);
                const item = { dynasty: r.dynasty, emperor: r.emperor, era: r.era_trad, era_simp: r.era_simp, start_year: sy, end_year: ey, max_reign_year: parseInt(r.max_reign_year, 10), source: r.source, start_gz: yearToGanzhi(sy), end_gz: yearToGanzhi(ey) };
                if (yn !== null) {
                  let cy = sy + yn - 1;
                  if (sy < 0 && cy >= 0) cy += 1;
                  item.calc_year = cy; item.calc_gz = yearToGanzhi(cy); item.in_range = cy <= ey; item.cn_year = numToCnYear(yn);
                }
                hits.push(item);
              }
            }
            d = { mode: 'era', query: q, yr_num: yn, hits };
          }
        }
        if (!d.hits.length) { out.innerHTML = '<div class="empty">未检得对应年号记录。</div>'; return; }
        if (d.mode === 'year') {
          out.innerHTML = `<div class="section-h">公元 ${fmtYear(d.year)} 年（干支：${esc(d.ganzhi)}）并发政权年号</div>` +
            `<div class="table-wrap"><table class="data-table"><thead><tr><th>朝代</th><th>帝王</th><th>年号纪年</th><th>年号跨度</th><th>来源</th><th>联动</th></tr></thead><tbody>` +
            d.hits.map((h) => `<tr><td><strong>${esc(h.dynasty)}</strong></td><td>${esc(h.emperor || '-')}</td><td>${esc(h.era)}${esc(h.cn_year)}年（第${h.offset}年）</td><td>${fmtYear(h.start_year)}..${fmtYear(h.end_year)}</td><td><code>${esc(h.source)}</code></td><td><button class="btn-secondary" onclick="jumpTo('grep','${esc(h.era_simp + h.cn_year + '年')}')">查同年史料</button></td></tr>`).join('') +
            `</tbody></table></div>`;
        } else {
          out.innerHTML = `<div class="section-h">历代年号换算结果（共 ${d.hits.length} 条）</div>` +
            `<div class="table-wrap"><table class="data-table"><thead><tr><th>朝代</th><th>帝王</th><th>年号</th><th>换算公元 / 干支</th><th>年号起止</th><th>联动</th></tr></thead><tbody>` +
            d.hits.map((h) => {
              const targetQ = d.yr_num ? (h.era_simp + h.cn_year + '年') : h.era_simp;
              const col4 = d.yr_num !== null
                ? `<strong>公元 ${fmtYear(h.calc_year)} 年（${esc(h.calc_gz)}）</strong>${h.in_range ? '' : ' <span class="chip accent">超出止年</span>'}`
                : `公元 ${fmtYear(h.start_year)}..${fmtYear(h.end_year)}（${esc(h.start_gz)}..${esc(h.end_gz)}，共${h.max_reign_year}年）`;
              return `<tr><td><strong>${esc(h.dynasty)}</strong></td><td>${esc(h.emperor || '-')}</td><td>${esc(h.era)}${h.cn_year ? esc(h.cn_year) + '年' : ''}</td><td>${col4}</td><td>${fmtYear(h.start_year)}..${fmtYear(h.end_year)}</td><td><button class="btn-secondary" onclick="jumpTo('grep','${esc(targetQ)}')">查史料</button></td></tr>`;
            }).join('') + `</tbody></table></div>`;
        }
      } catch (e) {
        out.innerHTML = `<div class="empty">换算出错：${esc(e.message)}</div>`;
      }
    };
    $('#eraGo').onclick = run;
    $('#eraQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#eraQ').value = el.dataset.ex; run(); });
    if (preset.q) run();
  }

  // --- 7. 历代职官辞典 (CBDB 3.4万 + Charles Hucker 英译) ---
  function renderOfficeTab(panel, preset) {
    panel.innerHTML = `
      ${state.mode === 'static' ? staticUpgradeHint('Harvard CBDB 34,342 条历代职官辞典（含 Charles Hucker 权威英译与 59.3 万任官记录）') : ''}
      <div class="search-bar">
        <input id="offQ" class="search-input" placeholder="输入古代官职名（如 翰林学士、节度使、提举、参知政事、御史中丞）…" value="${esc(preset.q || '')}" />
        <input id="offDy" class="search-input" style="max-width:130px;min-width:100px" placeholder="限朝代(可选)" />
        <button id="offGo" class="btn-primary">查职官</button>
      </div>
      <div class="examples">
        示例：
        ${['翰林学士', '节度使', '提举', '参知政事', '尚书左仆射', '军机大臣'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="offOut"></div>
    `;
    const run = async () => {
      const q = $('#offQ').value.trim();
      const dy = $('#offDy').value.trim();
      const out = $('#offOut');
      if (!q) return;
      if (state.mode === 'static') { out.innerHTML = '<div class="empty">历代职官辞典需本地启动满血版（<code>python tools/guji.py serve</code>）使用。</div>'; return; }
      out.innerHTML = '<div class="loading">正在查询 CBDB / Hucker 3.4 万历代职官辞典…</div>';
      try {
        const d = await apiGet(`/api/office?q=${encodeURIComponent(q)}&dynasty=${encodeURIComponent(dy)}`);
        if (!d.items.length) { out.innerHTML = `<div class="empty">未检得官职「${esc(q)}」。</div>`; return; }
        out.innerHTML = `<div class="meta-bar"><span>命中 <strong>${d.items.length}</strong> 条历代职官</span><span>耗时 <strong>${d.elapsed_ms} ms</strong></span></div>` +
          d.items.map((o) => `
            <div class="result-card">
              <div class="card-head">
                <div><span class="chip jade">${esc(o.dynasty || '-')}</span> <span class="card-title">${esc(o.name)}</span> <span class="card-meta">${esc(o.pinyin)} · #${o.id}</span></div>
                <button class="btn-secondary" onclick="jumpTo('grep','${esc(o.name)}')">查全库用例</button>
              </div>
              <div class="kv-grid">
                ${o.trans_eng ? `<div class="k">Hucker 英译</div><div class="v"><strong>${esc(o.trans_eng)}</strong></div>` : ''}
                ${o.altnames ? `<div class="k">别称简称</div><div class="v">${esc(o.altnames)}</div>` : ''}
                ${o.holders.length ? `<div class="k">历任代表人物</div><div class="v">${o.holders.map((h) => `<span class="chip" onclick="jumpTo('person','${h.id}')">${esc(h.name)} (${h.year ? fmtYear(h.year) : fmtYear(h.birth) + '–' + fmtYear(h.death)})</span>`).join(' ')}</div>` : ''}
              </div>
            </div>
          `).join('');
      } catch (e) {
        out.innerHTML = `<div class="empty">查询失败：${esc(e.message)}</div>`;
      }
    };
    $('#offGo').onclick = run;
    $('#offQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#offQ').value = el.dataset.ex; run(); });
    if (preset.q) run();
  }

  // --- 8. 历代度量衡换算（本地与 GitHub Pages 100% 满血一致！） ---
  function renderUnitTab(panel, preset) {
    panel.innerHTML = `
      <div class="search-bar">
        <input id="unitQ" class="search-input" placeholder="输入数值、朝代或单位（如 10 汉尺、100 唐里、宋石、50 清两、尺、唐）…" value="${esc(preset.q || '尺')}" />
        <button id="unitGo" class="btn-primary">换算公制</button>
      </div>
      <div class="examples">
        示例：
        ${['10 汉尺', '100 唐里', '宋石', '50 清两', '尺', '斤', '亩', '唐'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="unitOut"></div>
    `;
    const fmtM = (val, u) => {
      if (u === 'cm' && val >= 100) return `${val.toFixed(2)} cm（= ${(val/100).toFixed(3)} m）`;
      if (u === 'm' && val >= 1000) return `${val.toFixed(1)} m（= ${(val/1000).toFixed(3)} km）`;
      if (u === 'mL' && val >= 1000) return `${val.toFixed(1)} mL（= ${(val/1000).toFixed(3)} L）`;
      if (u === 'g' && val >= 1000) return `${val.toFixed(1)} g（= ${(val/1000).toFixed(3)} kg）`;
      if (u === '㎡') return `${val.toFixed(1)} ㎡（= ${(val/666.667).toFixed(3)} 今市亩）`;
      return `${val.toFixed(3)} ${u}`;
    };
    const run = async () => {
      const q = $('#unitQ').value.trim();
      const out = $('#unitOut');
      try {
        let hits = [], mult = 1;
        if (state.mode === 'local') {
          const d = await apiGet(`/api/unit?q=${encodeURIComponent(q)}`);
          hits = d.hits; mult = d.mult;
        } else {
          const rows = await getUnits();
          let rest = q;
          const m = q.match(/^(\d+(?:\.\d+)?)\s*(.*)$/);
          if (m) { mult = parseFloat(m[1]); rest = m[2].trim(); }
          let rn = (await normStrStatic(rest)).replace(/\s+/g, '');
          const eras = [...new Set(rows.map((r) => r.era))].sort((a, b) => b.length - a.length);
          const units = [...new Set(rows.map((r) => r.unit))].sort((a, b) => b.length - a.length);
          let se = '', su = '';
          for (const e of eras) if (rn.includes(e)) { se = e; rn = rn.replace(e, ''); break; }
          for (const u of units) if (rn.includes(u)) { su = u; break; }
          hits = rows.filter((r) => (!se || r.era === se) && (!su || r.unit === su))
            .map((r) => ({ ...r, result_str: fmtM(parseFloat(r.metric_val) * mult, r.metric_unit) }));
        }
        if (!hits.length) { out.innerHTML = '<div class="empty">未检得对应度量衡项。</div>'; return; }
        out.innerHTML = `<div class="table-wrap"><table class="data-table"><thead><tr><th>朝代</th><th>类别</th><th>古代计量</th><th>现代公制换算</th><th>进制</th><th>考证备注</th></tr></thead><tbody>` +
          hits.map((h) => `<tr><td><strong>${esc(h.era)}</strong></td><td>${esc(h.category)}</td><td>${mult} ${esc(h.unit)}</td><td><strong style="color:var(--accent)">${esc(h.result_str)}</strong></td><td>${esc(h.relation)}</td><td class="card-meta">${esc(h.notes)}</td></tr>`).join('') +
          `</tbody></table></div>`;
      } catch (e) {
        out.innerHTML = `<div class="empty">换算出错：${esc(e.message)}</div>`;
      }
    };
    $('#unitGo').onclick = run;
    $('#unitQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#unitQ').value = el.dataset.ex; run(); });
    run();
  }

  // --- 9. 古今词典 (CC-CEDICT + CBDB 职官 + DILA) ---
  function renderDictTab(panel, preset) {
    panel.innerHTML = `
      ${state.mode === 'static' ? staticUpgradeHint('CC-CEDICT 12.5 万汉英双语词典与多源实体词典') : ''}
      <div class="search-bar">
        <input id="dictQ" class="search-input" placeholder="输入古典词语、成语、官名或佛学名相（如 格物致知、中庸、涅槃、翰林学士）…" value="${esc(preset.q || '')}" />
        <button id="dictGo" class="btn-primary">查词典</button>
      </div>
      <div class="examples">
        示例：
        ${['格物致知', '涅槃', '翰林学士', '天下为公', '春秋笔法'].map((w) => `<span class="chip" data-ex="${esc(w)}">${esc(w)}</span>`).join('')}
      </div>
      <div id="dictOut"></div>
    `;
    const run = async () => {
      const q = $('#dictQ').value.trim();
      const out = $('#dictOut');
      if (!q) return;
      if (state.mode === 'static') { out.innerHTML = '<div class="empty">请使用「五维字典与广韵」查单字古训，或在本地启动 <code>python tools/guji.py serve</code> 使用 12.5 万 CC-CEDICT 全库。</div>'; return; }
      out.innerHTML = '<div class="loading">正在多源检索词条…</div>';
      try {
        const d = await apiGet(`/api/dict?q=${encodeURIComponent(q)}`);
        let html = `<div class="meta-bar"><span>CC-CEDICT ${d.cedict.length} · 职官 ${d.offices.length} · DILA ${d.dila.length}</span><span>耗时 <strong>${d.elapsed_ms} ms</strong></span></div>`;
        if (d.cedict.length) {
          html += `<div class="section-h">CC-CEDICT 汉英词典（CC BY-SA 4.0）</div>` +
            d.cedict.map((c) => `<div class="result-card"><div class="card-head"><div><span class="card-title">${esc(c.simp)}</span>${c.trad !== c.simp ? `（${esc(c.trad)}）` : ''} <code>[${esc(c.pinyin)}]</code></div><button class="btn-secondary" onclick="jumpTo('grep','${esc(c.simp)}')">查语料</button></div><div class="snippet" style="font-size:14.5px">${esc(c.defs)}</div></div>`).join('');
        }
        if (d.offices.length) {
          html += `<div class="section-h">CBDB 历代职官辞典</div>` +
            d.offices.map((o) => `<div class="result-card"><span class="chip jade">${esc(o.dynasty)}</span> <strong>${esc(o.name)}</strong> (${esc(o.pinyin)}) : ${esc(o.trans_eng)}</div>`).join('');
        }
        if (d.dila.length) {
          html += `<div class="section-h">DILA 佛学人物规范</div>` +
            d.dila.map((p) => `<div class="result-card"><span class="chip gold">${esc(p.id)}</span> <strong>${esc(p.name)}</strong> (${esc(p.dynasty)}) : ${esc(p.concise)}</div>`).join('');
        }
        if (!d.cedict.length && !d.offices.length && !d.dila.length) html += '<div class="empty">未检得该词条。</div>';
        out.innerHTML = html;
      } catch (e) {
        out.innerHTML = `<div class="empty">查询出错：${esc(e.message)}</div>`;
      }
    };
    $('#dictGo').onclick = run;
    $('#dictQ').onkeydown = (e) => { if (e.key === 'Enter') run(); };
    panel.querySelectorAll('[data-ex]').forEach((el) => el.onclick = () => { $('#dictQ').value = el.dataset.ex; run(); });
    if (preset.q) run();
  }

  // =========================================================================
  // 启动探测与全局事件绑定
  // =========================================================================
  async function init() {
    // 主题切换
    const savedTheme = localStorage.getItem('guji_theme');
    if (savedTheme === 'dark') document.documentElement.dataset.theme = 'dark';
    $('#themeBtn').onclick = () => {
      const next = document.documentElement.dataset.theme === 'dark' ? '' : 'dark';
      document.documentElement.dataset.theme = next;
      localStorage.setItem('guji_theme', next);
      $('#themeBtn').textContent = next === 'dark' ? '宣纸日间' : '暗色护眼';
    };
    if (savedTheme === 'dark') $('#themeBtn').textContent = '宣纸日间';

    // 阅读器控制
    $('#readerClose').onclick = () => $('#readerModal').classList.remove('open');
    $('#readerModal').onclick = (e) => { if (e.target.id === 'readerModal') $('#readerModal').classList.remove('open'); };
    $('#readerVertBtn').onclick = () => {
      state.readerVertical = !state.readerVertical;
      $('#readerBody').classList.toggle('vertical', state.readerVertical);
      $('#readerVertBtn').textContent = state.readerVertical ? '切换横排' : '切换竖排';
    };
    $('#readerFontPlus').onclick = () => { state.readerFont = Math.min(28, state.readerFont + 2); $('#readerBody').style.fontSize = state.readerFont + 'px'; };
    $('#readerFontMinus').onclick = () => { state.readerFont = Math.max(13, state.readerFont - 2); $('#readerBody').style.fontSize = state.readerFont + 'px'; };

    // 标签切换
    document.querySelectorAll('.tab-btn').forEach((btn) => {
      btn.onclick = () => {
        state.activeTab = btn.dataset.tab;
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        renderTab(state.activeTab);
      };
    });

    // 探测本地满血后端 vs GitHub Pages 公开静态模式
    try {
      const resp = await fetch('/api/stats');
      if (resp.ok) {
        const s = await resp.json();
        if (s && s.mode === 'local_full') {
          state.mode = 'local';
          state.stats = s;
          const pill = $('#modePill');
          pill.className = 'mode-pill local';
          pill.textContent = '本地满血模式 · 十大权威库 + 毫秒全文索引';
          if (s.dh_db?.persons_count) {
            $('#statPersonVal').textContent = (Number(s.dh_db.persons_count) + Number(s.dh_db.dila_persons_count || 0)).toLocaleString() + ' 位';
          }
          if (s.dh_db?.tgaz_places_count) {
            const totalGeo = Number(s.dh_db.tgaz_places_count) + Number(s.dh_db.dila_places_count || 0) + Number(s.dh_db.places_count || 0);
            $('#statGeoVal').textContent = totalGeo.toLocaleString() + ' 处';
          }
          if (s.fts5_db?.size_gb) {
            $('#statFtsVal').textContent = `${s.fts5_db.size_gb} GB`;
            $('#statFtsSub').textContent = `${Number(s.fts5_db.chars || 0).toLocaleString()} 字符 · 1.5–17 ms`;
          } else {
            $('#statFtsVal').textContent = '未建索引';
            $('#statFtsSub').textContent = '运行 guji.py index --dedup';
          }
          renderTab('grep');
          return;
        }
      }
    } catch (_e) {
      // 静默回落至公开静态门户模式
    }

    state.mode = 'static';
    const pill = $('#modePill');
    pill.className = 'mode-pill static';
    pill.textContent = 'GitHub Pages 公开在线版 · 零安装即用';
    $('#statFtsVal').textContent = '本地专属';
    $('#statFtsSub').textContent = '支持在线读 15,694 部原文';
    // 静态公开版默认先打开最惊艳的「书目与四库提要」标签（零等待直接查 15,694 部书+四库提要+直读原文！）
    jumpTo('books', '');
  }

  init();
})();
