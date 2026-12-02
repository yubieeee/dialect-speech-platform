# corpus-kit · 可复用方言语料入库工具

目标产物：**音频 + 文本对齐**的 `manifest.jsonl`。

已具备入库前处理雏形：`init` / `mine` / `ocr-subs` / `crawl` / `ingest` / `qc` / `slim`。  
书摘 / 字音工具：`extract-dict` / `extract-oral` / `zh-convert`（写回 `dialect-assets/`，脚本只在本库）。  
本库 `corpus_kit/sources/` 是爬取与本机导入的 **代码包**；方言侧 `dialect-assets/<dialect>/sources/` 只放台账和工作目录。  
本地 Web 台：

```bash
conda activate tts              # 或直接跑 run.sh（已指向该 env）
cd corpus-kit/web
./run.sh
# 入库台 http://127.0.0.1:7870

cd corpus-kit/library
./run.sh
# 只读图书馆 http://127.0.0.1:7871  （浏览 dialect-assets，不写盘）
```

## 运行环境

**conda `tts`**（`/home/apc/miniconda3/envs/tts/bin/python`）。`web/run.sh` 默认用它；可用 `CORPUS_KIT_PYTHON` 覆盖。

缺依赖时在 **该 env 内** 安装，勿用系统 pip：

```bash
conda activate tts
pip install -U aiohttp yt-dlp rapidocr onnxruntime opencv-python-headless Pillow
```

系统 `/usr/bin/ffmpeg` 可直接用。

## 依赖

- conda `tts`（Python ≥ 3.10）
- `ffmpeg` / `ffprobe`
- Web 台：`aiohttp`
- 网络爬取：`yt-dlp`
- 硬字幕 OCR：`rapidocr` + `onnxruntime` + Pillow

## 路径 A：网络爬取（推荐省事）

给公开可合法使用的 URL（或 URL 列表），自动拉 **音视频 + 字幕** 并切句入库：

```bash
cd /home/apc/xny/dialect-speech-platform
conda activate tts
# 缺 yt-dlp 时: pip install -U yt-dlp

# urls.txt 一行一个链接
PYTHONPATH=corpus-kit python -m corpus_kit crawl \
  --dialect wenchang \
  --url-file urls.txt \
  --i-have-rights \
  --license-note "示例：CC-BY / 官方可下载 / 已获授权-台账见 BIBLIOGRAPHY" \
  --locale min-hainan
```

单条：

```bash
PYTHONPATH=corpus-kit python -m corpus_kit crawl \
  --dialect wenchang \
  --url 'https://…' \
  --i-have-rights \
  --license-note "已获授权-内部采集"
```

| 开关 | 说明 |
|------|------|
| `--i-have-rights` | **必填**版权确认 |
| `--license-note` | **必填**来源/授权说明 |
| `--cookies-from-browser chrome` | 需登录的站点可借浏览器 Cookie |
| `--allow-empty-text` | 允许无字幕也入库（默认要求有文本） |
| `--no-auto-subs` | 不要 yt-dlp 自动字幕 |

下载落在 `dialect-assets/<dialect>/sources/crawl_dl/<时间戳>/`（gitignore）。

**边界**：基于 yt-dlp，覆盖 YouTube / B 站等常见公开页；**不**破解 DRM、不绕过付费墙、不针对盗版站写专用爬虫。无软字幕时自动字幕（若有）可作初稿，仍需人工 `待校`。

## 路径 B：录屏 + 硬字幕 OCR（视频号等）

微信视频号等无法直链下载时：本机录屏（画面上有字幕）→ OCR 出时间轴 → 切音文对。  
媒资放在对应方言目录：`dialect-assets/<dialect>/video/` 或 `inbox/`。

```bash
conda activate tts
# 缺 OCR 依赖时: pip install -U rapidocr onnxruntime opencv-python-headless Pillow

# 只生成 srt（可对 dialect-assets/wenchang/video/*.mp4）
PYTHONPATH=corpus-kit python -m corpus_kit ocr-subs \
  --input dialect-assets/wenchang/video/某录屏.mp4 \
  --ocr-band 0.68,0.95

# 或一步入库（无软字幕时自动 OCR）
# 把录屏丢进 dialect-assets/wenchang/inbox/ 后：
PYTHONPATH=corpus-kit python -m corpus_kit mine \
  --dialect wenchang \
  --ocr-hardsubs \
  --require-text \
  --license-note "screen_record_channels_ocr"
```

| 参数 | 说明 |
|------|------|
| `--ocr-hardsubs` | 开启硬字幕 OCR |
| `--ocr-band 0.68,0.95` | 只认画面下方字幕带（避开视频号顶栏/进度条） |
| `--ocr-interval 0.35` | 抽帧间隔；越小越准越慢 |

OCR 结果仍建议人工 `待校`。文昌话**不要用**百炼 ASR 当字幕（已实测不可用）。

## 路径 C：本机投放（已有软字幕）

```text
dialect-assets/wenchang/inbox/
  节目.mp4
  节目.srt
```

```bash
PYTHONPATH=corpus-kit python -m corpus_kit mine \
  --dialect wenchang --require-text --license-note "self_record"
```

`mine` 把切句拷进 `dialect-assets/<dialect>/raw/`（`manifest.raw`），再 `transcode` 到 `wav16k/`。`inbox/` 读完可清；要长期保留的整段放 `video/`。

带配乐的口播在转码后去人声（Demucs htdemucs）。混音备份在 `wav16k_mix/`，`wav16k/` 只留人声：

```bash
PYTHONPATH=corpus-kit python -m corpus_kit isolate-vocals --dialect wenchang
# 刚 transcode 覆盖过 wav16k 时，先刷新备份再分离：
PYTHONPATH=corpus-kit python -m corpus_kit isolate-vocals --dialect wenchang --refresh
```

入库台「短音频 ingest」可勾「分离人声」；维护页有「只留人声」。需要 `conda tts` 里的 `demucs`。

合成听感的批量代理（CAM++ 余弦，不判字对不对）：

```bash
PYTHONPATH=corpus-kit python -m corpus_kit eval-sim --dialect wenchang --synth dialect-assets/wenchang/evals/ep3 \
  --prompt dialect-assets/wenchang/wav16k/木生的信_男声__clip0015.wav
```

报告写到 `reports/sim_eval_日期.md`。真人互相比的 top-5 均值是刻度；合成分低于真人 p10，不要当成更像文昌。

## 路径 D：书摘 / 字音（写回 dialect-assets）

整书在 `dialect-assets/<dialect>/book/`（数据目录）；脚本在本库 `corpus_kit/lexicon/`。

```bash
cd /path/to/dialect-speech-platform
conda activate tts

# 《海南音字典》→ lexicon/chars_draft.tsv
PYTHONPATH=corpus-kit python -m corpus_kit extract-dict --dialect wenchang

# 《口语对照888句》→ oral_888 / chars_2800 / sentences draft
PYTHONPATH=corpus-kit python -m corpus_kit extract-oral --dialect wenchang

# 《海南方言》同音字表扫描页 OCR → reports/woon_ocr/（需 pdftoppm + rapidocr）
PYTHONPATH=corpus-kit python -m corpus_kit extract-woon --dialect wenchang

# draft 词表抽检清洗（会改 TSV）
PYTHONPATH=corpus-kit python -m corpus_kit qc-lexicon --dialect wenchang

# 只读全库审查 → reports/assets_review_YYYYMMDD.md
PYTHONPATH=corpus-kit python -m corpus_kit qc-assets --dialect wenchang

# 单说话人 Cosy LLM SFT 准备（写 train/exp/<name>/，不开训）
PYTHONPATH=corpus-kit python -m corpus_kit prepare-sft --dialect wenchang --speaker musheng_male

# 繁→简（OpenCC t2s）；可直接传字符串、--file、--dir --in-place、或 --scan
PYTHONPATH=corpus-kit python -m corpus_kit zh-convert --scan dialect-assets/wenchang/lexicon
```

依赖：`python-docx` 无需（读 zip XML）；繁转简需 `opencc`（conda `tts` 已装则直接用）。

## 其它命令

`init` / `ingest` / `import` / `transcode` / `qc`
