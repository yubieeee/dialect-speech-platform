const $ = (id) => document.getElementById(id);
const state = {
  dialect: "",
  overview: null,
  lexRel: "",
  lexQ: "",
  lexOffset: 0,
  sentRel: "",
  sentQ: "",
  sentOffset: 0,
};

function tag(maturity) {
  const label = { gold: "金标", "draft-strict": "draft-strict", draft: "草稿", note: "摘录", pending: "待补" }[maturity] || maturity;
  const el = document.createElement("span");
  el.className = `tag ${maturity || "note"}`;
  el.textContent = label;
  return el;
}

async function api(path) {
  const res = await fetch(path);
  const data = await res.json();
  if (!data.ok) throw new Error(data.error || res.statusText);
  return data;
}

function fileUrl(rel) {
  return `/api/file?dialect=${encodeURIComponent(state.dialect)}&rel=${encodeURIComponent(rel)}`;
}

function fillSelect(sel, items, getValue, getLabel) {
  sel.innerHTML = "";
  for (const it of items) {
    const opt = document.createElement("option");
    opt.value = getValue(it);
    opt.textContent = getLabel(it);
    sel.appendChild(opt);
  }
}

function renderList(el, items, onClick) {
  el.innerHTML = "";
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "item";
    empty.textContent = "（空）";
    el.appendChild(empty);
    return;
  }
  for (const it of items) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = `${it.name}${it.rows != null ? " · " + it.rows + " 条" : ""}`;
    btn.appendChild(tag(it.maturity));
    if (onClick) btn.addEventListener("click", () => onClick(it));
    el.appendChild(btn);
  }
}

function renderTable(table, header, rows, wrapKeys) {
  table.innerHTML = "";
  const thead = document.createElement("thead");
  const trh = document.createElement("tr");
  for (const h of header) {
    const th = document.createElement("th");
    th.textContent = h;
    trh.appendChild(th);
  }
  thead.appendChild(trh);
  const tb = document.createElement("tbody");
  for (const row of rows) {
    const tr = document.createElement("tr");
    for (const h of header) {
      const td = document.createElement("td");
      const val = row[h] == null ? "" : String(row[h]);
      td.textContent = val;
      if (h === "phonetic" || h === "ipa" || h.includes("ipa")) td.className = "ph";
      if (wrapKeys.has(h)) td.classList.add("wrap");
      tr.appendChild(td);
    }
    tb.appendChild(tr);
  }
  table.appendChild(thead);
  table.appendChild(tb);
}

function pager(el, total, offset, limit, onPage) {
  el.innerHTML = "";
  const n = Math.ceil(total / limit) || 1;
  const page = Math.floor(offset / limit) + 1;
  const prev = document.createElement("button");
  prev.textContent = "上一页";
  prev.disabled = page <= 1;
  prev.addEventListener("click", () => onPage(offset - limit));
  const next = document.createElement("button");
  next.textContent = "下一页";
  next.disabled = page >= n;
  next.addEventListener("click", () => onPage(offset + limit));
  const info = document.createElement("span");
  info.textContent = `第 ${page}/${n} 页 · 共 ${total} 条`;
  el.append(prev, info, next);
}

function gotoTab(id) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === id));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === id));
}

async function loadOverview() {
  const data = await api(`/api/overview?dialect=${encodeURIComponent(state.dialect)}`);
  state.overview = data;
  const c = data.counts;
  $("stats").innerHTML = "";
  const bits = [
    ["字表", `${c.lexicon_tables} 份 / ${c.lexicon_rows} 条`],
    ["句本", `${c.sentence_files} 份 / ${c.sentence_rows} 条`],
    ["图截", c.images],
    ["书档", c.books],
    ["口播成片", c.videos],
    ["音文对", c.manifest],
  ];
  for (const [k, v] of bits) {
    const s = document.createElement("span");
    s.textContent = `${k} ${v}`;
    $("stats").appendChild(s);
  }
  renderList($("homeLex"), data.lexicon, (it) => {
    gotoTab("lexicon");
    $("lexFile").value = it.rel;
    state.lexRel = it.rel;
    state.lexOffset = 0;
    loadLexicon();
  });
  renderList($("homeSent"), data.sentences, (it) => {
    gotoTab("sentences");
    $("sentFile").value = it.rel;
    state.sentRel = it.rel;
    state.sentOffset = 0;
    loadSentences();
  });
  fillSelect($("lexFile"), data.lexicon, (it) => it.rel, (it) => `${it.name} (${it.rows ?? "?"} · ${it.maturity})`);
  fillSelect($("sentFile"), data.sentences, (it) => it.rel, (it) => `${it.name} (${it.rows ?? "?"} · ${it.maturity})`);
  fillSelect($("phFile"), data.phonology, (it) => it.rel, (it) => it.name);
  if (data.lexicon.length && !state.lexRel) state.lexRel = data.lexicon[0].rel;
  if (data.sentences.length && !state.sentRel) state.sentRel = data.sentences[0].rel;
}

async function loadCatalog() {
  const data = await api(`/api/catalog?dialect=${encodeURIComponent(state.dialect)}`);
  const host = $("bibTables");
  host.innerHTML = "";
  if (!data.bibliography.tables.length) {
    host.innerHTML = "<p class='hint'>没有解析到书目表。</p>";
  }
  for (const tb of data.bibliography.tables) {
    const wrap = document.createElement("div");
    wrap.className = "table-wrap";
    wrap.style.marginBottom = "14px";
    const table = document.createElement("table");
    renderTable(table, tb.header, tb.rows, new Set(tb.header));
    wrap.appendChild(table);
    host.appendChild(wrap);
  }
  const books = $("bookList");
  books.innerHTML = "";
  for (const b of data.books) {
    const row = document.createElement("div");
    row.className = "item";
    const a = document.createElement("a");
    a.className = "file";
    a.textContent = b.name;
    if (b.suffix === ".pdf") {
      a.href = fileUrl(b.rel);
      a.target = "_blank";
    } else {
      a.href = "#";
      a.addEventListener("click", (e) => e.preventDefault());
      a.title = "docx 请在本机打开 book/ 目录";
    }
    row.appendChild(a);
    row.append(` · ${(b.bytes / 1024 / 1024).toFixed(1)} MB`);
    books.appendChild(row);
  }
  const vids = $("videoList");
  vids.innerHTML = "";
  for (const v of data.videos) {
    const row = document.createElement("div");
    row.className = "item";
    row.textContent = `${v.name} · ${(v.bytes / 1024 / 1024).toFixed(1)} MB`;
    vids.appendChild(row);
  }
}

async function loadPhonology() {
  const rel = $("phFile").value;
  if (!rel) {
    $("phBody").innerHTML = "<p class='hint'>无音系文件</p>";
    return;
  }
  if (rel.endsWith(".tsv")) {
    const data = await api(`/api/tsv?dialect=${encodeURIComponent(state.dialect)}&rel=${encodeURIComponent(rel)}&limit=200`);
    const wrap = document.createElement("div");
    wrap.className = "table-wrap";
    const table = document.createElement("table");
    renderTable(table, data.header, data.rows, new Set(["note"]));
    wrap.appendChild(table);
    $("phBody").innerHTML = "";
    const meta = document.createElement("p");
    meta.className = "hint";
    meta.textContent = data.comments.slice(0, 3).join(" · ");
    $("phBody").append(meta, wrap);
  } else {
    const data = await api(`/api/text?dialect=${encodeURIComponent(state.dialect)}&rel=${encodeURIComponent(rel)}`);
    const pre = document.createElement("div");
    pre.className = "md";
    pre.textContent = data.text;
    $("phBody").innerHTML = "";
    $("phBody").appendChild(pre);
  }
}

async function loadLexicon() {
  const rel = $("lexFile").value || state.lexRel;
  if (!rel) return;
  state.lexRel = rel;
  const q = $("lexQ").value.trim();
  const data = await api(
    `/api/tsv?dialect=${encodeURIComponent(state.dialect)}&rel=${encodeURIComponent(rel)}&q=${encodeURIComponent(q)}&offset=${state.lexOffset}&limit=80`
  );
  $("lexMeta").textContent = `${data.rel} · ${data.maturity} · ${data.comments[1] || data.comments[0] || ""}`;
  renderTable($("lexTable"), data.header, data.rows, new Set(["text_zh", "tongyin", "raw", "text_en", "note"]));
  pager($("lexPager"), data.total, data.offset, data.limit, (off) => {
    state.lexOffset = Math.max(0, off);
    loadLexicon();
  });
}

async function loadSentences() {
  const rel = $("sentFile").value || state.sentRel;
  if (!rel) return;
  state.sentRel = rel;
  const q = $("sentQ").value.trim();
  const data = await api(
    `/api/jsonl?dialect=${encodeURIComponent(state.dialect)}&rel=${encodeURIComponent(rel)}&q=${encodeURIComponent(q)}&offset=${state.sentOffset}&limit=80`
  );
  $("sentMeta").textContent = `${data.rel} · ${data.maturity} · ${data.total} 条`;
  const header = data.header.length ? data.header : ["id", "text_zh", "phonetic"];
  const rows = data.rows.map((r) => (typeof r === "object" ? r : { raw: r }));
  renderTable($("sentTable"), header, rows, new Set(["text_zh", "text", "phonetic"]));
  pager($("sentPager"), data.total, data.offset, data.limit, (off) => {
    state.sentOffset = Math.max(0, off);
    loadSentences();
  });
}

async function loadImages() {
  const data = await api(`/api/images?dialect=${encodeURIComponent(state.dialect)}`);
  const host = $("albums");
  host.innerHTML = "";
  for (const [album, files] of Object.entries(data.albums)) {
    const h = document.createElement("div");
    h.className = "section-title";
    h.textContent = `${album} · ${files.length}`;
    const g = document.createElement("div");
    g.className = "gallery";
    for (const f of files) {
      const btn = document.createElement("button");
      btn.type = "button";
      const img = document.createElement("img");
      img.src = fileUrl(f.rel);
      img.alt = f.name;
      const cap = document.createElement("div");
      cap.className = "cap";
      cap.textContent = f.name;
      btn.append(img, cap);
      btn.addEventListener("click", () => {
        $("lightboxImg").src = fileUrl(f.rel);
        $("lightbox").showModal();
      });
      g.appendChild(btn);
    }
    host.append(h, g);
  }
}

function debounce(fn, ms) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
}

async function boot() {
  const st = await api("/api/status");
  $("verBadge").textContent = `library ${st.version}`;
  const sel = $("dialect");
  fillSelect(sel, st.dialects, (d) => d, (d) => d);
  state.dialect = st.dialects.includes("wenchang") ? "wenchang" : st.dialects[0] || "";
  sel.value = state.dialect;

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", async () => {
      gotoTab(tab.dataset.tab);
      if (tab.dataset.tab === "catalog") await loadCatalog();
      if (tab.dataset.tab === "phonology") await loadPhonology();
      if (tab.dataset.tab === "lexicon") await loadLexicon();
      if (tab.dataset.tab === "sentences") await loadSentences();
      if (tab.dataset.tab === "images") await loadImages();
    });
  });

  sel.addEventListener("change", async () => {
    state.dialect = sel.value;
    state.lexRel = "";
    state.sentRel = "";
    state.lexOffset = 0;
    state.sentOffset = 0;
    await loadOverview();
    const active = document.querySelector(".tab.active")?.dataset.tab;
    if (active === "catalog") await loadCatalog();
    if (active === "phonology") await loadPhonology();
    if (active === "lexicon") await loadLexicon();
    if (active === "sentences") await loadSentences();
    if (active === "images") await loadImages();
  });

  $("phFile").addEventListener("change", loadPhonology);
  $("lexFile").addEventListener("change", () => {
    state.lexOffset = 0;
    loadLexicon();
  });
  $("sentFile").addEventListener("change", () => {
    state.sentOffset = 0;
    loadSentences();
  });
  $("lexQ").addEventListener("input", debounce(() => {
    state.lexOffset = 0;
    loadLexicon();
  }, 220));
  $("sentQ").addEventListener("input", debounce(() => {
    state.sentOffset = 0;
    loadSentences();
  }, 220));

  if (state.dialect) await loadOverview();
}

boot().catch((err) => {
  $("stats").textContent = String(err);
});
