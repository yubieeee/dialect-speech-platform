# dialect-assets · 多方言研究资产

本目录只放 **按方言划分的数据**（字音、句本、音视频、训练清单等）。  
入库 / 调试脚本在平台根，不进本目录：

| 工具 | 职责 |
|------|------|
| [`../corpus-kit/`](../corpus-kit/) | crawl / mine / ingest / qc；书摘 `extract-dict` / `extract-oral` / `extract-woon`；审查 `qc-assets` / `qc-lexicon`；SFT 准备 `prepare-sft`（不开训）；图书馆 :7871 |
| [`../cosy-lab/`](../cosy-lab/) | CosyVoice3 调试台、批跑、听感合成 |

环境：conda **`tts`**（本目录无独立 venv）。

```bash
conda activate tts
PYTHONPATH=corpus-kit python -m corpus_kit init --dialect <name>
```

当前方言：[`wenchang/`](wenchang/)（文昌话 · TTS-28）。以后可并列 `shanghai/` 等，布局相同。

---

## 目录布局（每个 `<dialect>/`）

```text
<dialect>/
├── image/          # 图截金标（音标表、短文、常用词）
├── book/           # 电子书 PDF/DOCX（本机；gitignore）
├── video/          # 长期保留的整段源片 + .srt / .gold.srt
├── inbox/          # mine 投放区，读完可清（gitignore）
├── raw/            # 切句后的原格式短音频；manifest 的 raw 指向这里
├── wav16k/         # transcode 后的 16 kHz 单声道（gitignore）
├── refs/           # zero-shot 参考音，与 wav16k 分开
├── phonology/      # 音系（声韵调 / IPA）
├── lexicon/        # 字音·词条对照（整理后的表，非整书）
├── sentences/      # 评测句 / 朗读金标 jsonl
├── train/          # data/ 训练清单；exports/；exp/（gitignore）
├── evals/          # 听感表、合成评测产物元数据
├── reports/        # qc / 丢弃清单
├── lab_uploads/    # 调试台临时预览（可清）
├── sources/        # 台账与本机工作目录（无脚本）；≠ corpus-kit 里的代码包
└── manifest.jsonl  # 已入库音文对主清单
```

同名对照：`corpus-kit/corpus_kit/sources/` 是爬取 / 本机导入的 **代码包**；本目录 `<dialect>/sources/` 只放 `BIBLIOGRAPHY.md` 与 `notes/`、`private_files/`、`mine_work/`、`crawl_dl/`。

## 阅读索引

目录保持扁平，下面四层只用于对照，不另建父目录。

| 层 | 目录 |
|----|------|
| 源材料 | `image/` `book/` `video/` |
| 结构化金标 | `phonology/` `lexicon/` `sentences/` |
| 音文对 | `inbox/` → `raw/` → `wav16k/` + `manifest.jsonl` → `train/` |
| 实验与台账 | `evals/` `reports/` `sources/`；`lab_uploads/` 为调试台临时预览 |

音文对链路：整段放 `video/`（长期留）或丢进 `inbox/`（用完可清）→ `mine` 切句写入 `raw/` 并记 `manifest.raw` → `transcode` 得到 `wav16k/` → 导出 `train/data/`。

---

## 数据类型 × 功能

按「干什么用」归类；Git 列见文末。

### 1. 音文对（可训 / 可评的口播）

| 类型 | 位置 | 功能 | 现状（文昌） |
|------|------|------|--------------|
| 入库清单 | `manifest.jsonl` | 每条一句：汉字、`raw`、`wav16k/`、说话人、时长；ASR/TTS 与调试台读它 | ~71 条 |
| 切句原音频 | `raw/` | `mine` / `import` 拷入的短音频；`manifest.raw` 指向这里 | 与清单对齐 |
| 训练波形 | `wav16k/*.wav` | `transcode` 后的 16 kHz mono；`isolate-vocals` 后只留人声 | 与清单对齐 |
| 混音备份 | `wav16k_mix/` | 分离前的 wav16k 拷贝 | 有配乐时保留 |
| 整段源片 | `video/*.mp4` + `.gold.srt` | 长期保留的口播成片与金标字幕 | 木生的信、教师节、乡音的故事 |
| 投放区 | `inbox/` | 待 `mine` 的整段；读完可清 | 工作目录 |
| 原件备份 | `sources/private_files/` | `mine --keep-original` | 工作目录 |
| 训练清单 | `train/data/{asr,tts}_train.jsonl` | 从 manifest 导出的训练子集 | 已有初版 |

**功能链路**：`video/` 或 `inbox/` → `mine`（切句进 `raw/`）→ `transcode`（`wav16k/`）+ `manifest.jsonl` → `train/data/` → Cosy / ASR。

### 2. 文本金标（有拼音、不一定有声）

| 类型 | 位置 | 功能 | 现状（文昌） |
|------|------|------|--------------|
| 句级金标 | `sentences/*_gold.jsonl` | `id` + `text_zh` + `phonetic`；G2P、朗读采集、评测对齐 | 短文合计 ~93 句；木生的信 25（有口播） |
| 柜面评测句 | `sentences/eval_bank_v0.json` | 银行场景冻结句；调试台下拉 | v0 |
| 口语长句草稿 | `sentences/oral_888_draft.jsonl` | 书摘长句（strict OCR）；无口播 | ~132 |
| 索引说明 | `sentences/short_texts_phonetic.md` 等 | 篇目与句数一览 | 有 |

**功能**：不进 ASR 音文对也可做读法/前端/采集清单；有口播的（如木生的信）与 `video`/`manifest` 交叉。

### 3. 字音与词表（lexicon）

| 类型 | 位置 | 功能 | 现状（文昌） |
|------|------|------|--------------|
| 常用词 | `lexicon/common_words.tsv` | 餐饮/数字/地名等汉字↔海南拼音 | ~205（图截摘录） |
| 篇目词表 | `lexicon/{篇名}.tsv` | 与短文金标配套的字词对照 | 木生的信、水调歌头等 |
| 单字草稿 | `lexicon/chars_draft.tsv` | 《海南音字典》OCR strict 抽取 | ~2280（附录冲突已剔） |
| 口语词句草稿 | `lexicon/oral_888_draft.tsv` | 《888 句》strict；含 finance 等主题 | ~350 |
| 附录字表草稿 | `lexicon/chars_2800_draft.tsv` | 同书附录常用字（非全量） | ~890 |
| 云惟利例字 | `lexicon/woon_examples_draft.tsv` | 《海南方言》IPA 例字（非海南拼音） | 25 |
| 云惟利同音字 | `lexicon/woon_homophones_draft.tsv` | 图表九 a/ai/au 代表字 | 30 |
| 云惟利 OCR 工作稿 | `reports/woon_ocr/` | 全表扫描草稿 | 声母未校；不进 lexicon |
| （待） | `chars.tsv` / `finance_reading.tsv` / `bank_terms.tsv` | 终校单字、金融读法、柜面术语 | 空位 |

**功能**：注音统一、G2P、柜面读法、与 `phonology` 交叉校验。  
**不是** Cosy SFT 语料格式；整书永不入库，只留结构化表。

### 4. 音系（phonology）

| 类型 | 位置 | 功能 |
|------|------|------|
| 拼音→IPA | `phonology/wenchang_ipa.tsv` | 调 / 声母 / 韵母对照（~70 行级条目） |
| 方案说明 | `phonology/romanization.md` | 文昌特征、字典附录摘要 |
| 云惟利摘录 | `phonology/woon_weili_1987.md` | 《海南方言》1987 声韵调要点（IPA/六调）；同音字表已续摘 a/ai/au |
| （待） | `sandhi.md` | 连读变调 |

**功能**：听感质检、词典校验、W4 前端读法；**不是** 训练特征文件。

### 5. 原始资料（本机大文件）

| 类型 | 位置 | 功能 |
|------|------|------|
| 图截 | `image/` | 金标来源：`文昌话音标对应/`、`常用词拼音/`、`带音标短文/` |
| 电子书 | `book/` | 《海南音字典》《口语对照 888 句》《海南方言》云惟利等；gitignore |
| 书目台账 | `sources/BIBLIOGRAPHY.md` | 版权/用途/本机路径；只记元数据 |
| 抽取工具 | [`../corpus-kit/`](../corpus-kit/) `extract-dict` / `extract-oral` / `zh-convert` | 书摘 → 草稿；繁体 OpenCC t2s → 简体（脚本不进本目录） |

### 6. 评测与实验产物

| 类型 | 位置 | 功能 |
|------|------|------|
| 听感表 | `evals/` | 如 W2 A/B/C 听感记录 |
| QC 报告 | `reports/` | corpus-kit qc、丢弃条目 |
| Cosy 导出 | `train/exports/` | 调试台导出的说话人/配方配置 |
| checkpoint | `train/exp/` | 训练实验（gitignore） |
| 调试预览 | `lab_uploads/` | 临时合成/上传（可清） |

---

## 数据成熟度（约定）

| 标记 | 含义 | 能否当金标 |
|------|------|------------|
| 人工摘录 / `*_gold` | 图截或听写整理 | 评测、采集优先用 |
| `draft-strict` | OCR 自动抽 + 音节强制带调等过滤 | 可参考、交叉校对；**未母语终校** |
| 待建 | README 已占位 | 不要当已有数据 |

复跑书摘（文昌）：

```bash
cd /path/to/dialect-speech-platform
conda activate tts
PYTHONPATH=corpus-kit python -m corpus_kit extract-dict --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit extract-oral --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit qc-assets --dialect wenchang
```

---

## Git 分层

| 层 | 内容 | Git |
|----|------|-----|
| 清单与摘录 | manifest、sentences、lexicon、phonology、书目、听感 md | **提交** |
| 图截 | `image/` 小图 | 可提交 |
| 大媒体 / 整书 / wav / exp | `video/`、`book/`、`wav16k/`、`train/exp/`、`inbox/`… | **不提交**（见 [`.gitignore`](.gitignore)） |

上游 Cosy 权重在 `voice-engine/.runtime/`，不要拷进本目录。

---

## 方言入口

- **文昌**：[wenchang/README.md](wenchang/README.md) — 目录说明、流程、本地方便链
- 子目录细目：`lexicon/`、`sentences/`、`phonology/`、`book/` 各自 README
