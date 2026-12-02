# 文昌话（海南话）· TTS-28

通用工具在平台根 `corpus-kit/`、`cosy-lab/`（conda **`tts`**）。  
只读浏览：`./corpus-kit/library/run.sh` → http://127.0.0.1:7871  
**数据类型与功能总表**见上一级 [`../README.md`](../README.md)；本页是文昌库存与日常流程。

## 目录

```text
wenchang/
├── image/           # 音标表 / 常用词 / 带音标短文 截图
├── book/            # 电子书（字典、888句…；gitignore）
├── video/           # 整段源片 + 字幕（长期保留）
├── inbox/           # 投放区，mine 后可清
├── raw/             # 切句短音频（manifest.raw）
├── wav16k/          # 16 kHz（自 raw 转码）
├── refs/            # zero-shot 参考音
├── phonology/       # IPA · 罗马字说明
├── lexicon/         # 字音词表（含 draft-strict）
├── sentences/       # 评测句 · 金标 jsonl
├── train/data|exports|exp/
├── evals/  reports/  lab_uploads/
├── sources/         # 台账与工作目录（无脚本；≠ corpus_kit/sources 代码包）
└── manifest.jsonl   # 已入库音文对
```

## 现有库存（约数）

| 类别 | 要点 |
|------|------|
| 音文对 | `manifest.jsonl` ~71；`raw/` 切句、`wav16k/` 转码；整段：木生的信 / 教师节 / 乡音的故事 |
| 句金标 | 短文 `*_gold.jsonl` ~93；木生的信 25（有口播）；`eval_bank_v0` 柜面句；`oral_888_draft.jsonl` ~132 |
| 词表 | `common_words` ~205；`chars_draft` ~2280；`oral_888` ~350；`chars_2800` ~890；云惟利代表字 30。全表 OCR 在 `reports/woon_ocr/` |
| 音系 | `wenchang_ipa.tsv`；`romanization.md` |
| 书 | `book/` 海南音字典、888 句、**海南方言（云惟利）** → [`book/README.md`](book/README.md)；音系摘录 [`phonology/woon_weili_1987.md`](phonology/woon_weili_1987.md) |
| 听感 | `evals/W2 听感表…`；训练清单在 `train/data/` |

细目：[`lexicon/`](lexicon/README.md) · [`sentences/`](sentences/README.md) · [`phonology/`](phonology/README.md) · [`sources/BIBLIOGRAPHY.md`](sources/BIBLIOGRAPHY.md)

## 流程

1. 图截 → `image/`；要长期留的整段 → `video/`（字幕配对 `.gold.srt`）；临时投放 → `inbox/`
2. 登记 → `sources/BIBLIOGRAPHY.md`
3. `mine`：切句进 `raw/`，转码进 `wav16k/`，写入 `manifest.jsonl`
4. 训练清单 → `train/data/`
5. 听感 → `evals/`（合成默认预览，显式保存才落盘）
6. 书摘复跑 → `extract-dict|extract-oral`；全库审查 → `qc-assets`；草稿清洗 → `qc-lexicon`
7. 单说话人 SFT 准备 → `prepare-sft`（产物在 `train/exp/`，不自动开训）

图截拼音索引：[`sentences/short_texts_phonetic.md`](sentences/short_texts_phonetic.md)
