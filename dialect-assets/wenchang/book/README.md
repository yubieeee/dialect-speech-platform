# book · 电子书 / 扫描件

与 `image/`、`video/` 同级：本地方言相关的 **整书 PDF / DOCX**（体积大，gitignore `*.pdf` / `*.docx`，本机保留）。  
只把 **结构化摘录** 写入 `lexicon/` / `phonology/` / `sentences/`，不整书入库。

| 文件 | 说明 | 可入库摘录 | 状态 |
|------|------|------------|------|
| `海南音字典-梁猷刚.{pdf,docx}` | 梁猷刚 1988 | `chars_draft.tsv`（strict） | 已抽 |
| `海南话普通话英语常用口语对照888句 -- 王肃强,李强编.{pdf,docx}` | 南海 1993；文昌籍注音 | `oral_888_draft.tsv` / `chars_2800_draft.tsv` / `oral_888_draft.jsonl` | 已抽 |
| `海南方言-云惟利.{pdf,docx}` | 云惟利 1987；澳门东亚大学；**扫描件** | 音系摘录；例字 25；代表字 30；**全表 OCR** | 图表九已 OCR；标音举例 p.252+ 未抽 |

### 《海南方言》清洗结论

- 以 **PDF** 为准（docx 几乎无正文）；`pdftotext` 无文字层。
- **2026-11-26**：`pdftoppm` + RapidOCR 抽图表九 → `../reports/woon_ocr/`（不进 lexicon；声母行未校）。
- 声母按表左栏 18 行均分，**组内 ɓ/b/m 可能串行**；韵母/六调较稳。金标代表字仍用 `woon_homophones_draft.tsv`。
- 标音举例（书页 252+）未 OCR。

脚本：`extract-dict|extract-oral|extract-woon|qc-lexicon|qc-assets|zh-convert`。台账：`../sources/BIBLIOGRAPHY.md`。
