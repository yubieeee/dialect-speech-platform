# lexicon · 字音与读法摘录

放 **我们整理后的** 对照表，不要整本字典扫描件。

| 文件 | 内容 |
|------|------|
| [`common_words.tsv`](common_words.tsv) | 常用词 ~205 条（餐饮/数字/地名/动物/颜色等），自 `../image/常用词拼音/`；**完善中草稿** |
| [`chars_draft.tsv`](chars_draft.tsv) | 《海南音字典》单字音 **strict** 草稿（~2280；已与附录一对冲突清洗） |
| [`oral_888_draft.tsv`](oral_888_draft.tsv) | 《口语对照888句》**strict** 词条/短句（~350 条；每音节必带调） |
| [`chars_2800_draft.tsv`](chars_2800_draft.tsv) | 同书附录一常用字 **strict** 草稿（~890 条；远非 2800） |
| [`woon_examples_draft.tsv`](woon_examples_draft.tsv) | 《海南方言》云惟利韵母章例字 25（IPA；非海南拼音） |
| [`woon_homophones_draft.tsv`](woon_homophones_draft.tsv) | 同音字表图表九 **a/ai/au** 代表字 30（人工） |
| [`qc/`](qc/) | `qc-lexicon` 剔除 sidecar |
| （OCR 工作稿） | `../reports/woon_ocr/` 全表扫描草稿；**不进本目录** |
| `musheng_letter.tsv` | 《木生的信》· 汉字↔文昌拼音 |
| `shui_diao_ge_tou.tsv` | 水调歌头·明月几时有 |
| `little_prince_rose.tsv` | 《小王子》中的玫瑰 |
| `qiannian_guyantian.tsv` | 千年古盐田 |
| `wuzhi_shange.tsv` | 五指山歌 |
| `zhongqiu_bing.tsv` | 中秋饼 |
| `geguo_guoge.tsv` | 各国国歌（绕口令） |
| `jiujiu_bujian.tsv` | 久久不见久久见 |
| `raoshe_shunkouliu.tsv` | 饶舌顺口溜 |
| `chars.tsv` | （待）单字表终校版 ← 从 `chars_draft` 精修 |
| `finance_reading.tsv` | （待）金额/日期金融读法 |
| `bank_terms.tsv` | （待）柜面术语 |

原始截图在 `../image/`；音系见 `../phonology/wenchang_ipa.tsv`。  
`常用词拼音/` 仍有未摘页，可继续往 `common_words.tsv` 追加。

### 自动抽取草稿（strict）

共用校验：`corpus_kit.lexicon.phonetic_strict`（音节必须合法 **且带调 1–8**）。  
繁→简：`python -m corpus_kit zh-convert`（OpenCC `t2s`；抽取已接入；可 `--scan` / `--in-place`）。

| 产物 | 源 / 复跑 | 规则摘要 |
|------|-----------|----------|
| `chars_draft.tsv` | `book/海南音字典…docx` · `extract-dict` | 行首字头；同字 >3 读只留自证；medium 须有同音字 |
| `oral_888_draft.tsv` | `book/…888句…docx` · `extract-oral` | 全音节带调；短词音节数≈字数；拒拟音当普通话 |
| `chars_2800_draft.tsv` | 同上附录一 | 单字单音节带调 |
| `sentences/oral_888_draft.jsonl` | 随 oral 复跑 | 较长句子集 |

```bash
PYTHONPATH=corpus-kit python -m corpus_kit extract-dict --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit extract-oral --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit extract-woon --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit qc-lexicon --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit qc-assets --dialect wenchang
```

`phonetic` 多为通行海音；「文昌读」进 `wenchang_alt`（召回很少）。  
与 `common_words` 对照时口语/文读可能双出（如 鸡 `goi¹`/`gi¹`）。  
`finance` 可再精修进 `bank_terms.tsv`。

### 抽检（2026-11-26）

- 先手删误绑 6 条（`东 ba⁶ 巴` 等）；再 `qc-lexicon`：与 `chars_2800` 冲突且非自证 **180** 条（含 `两 lud⁸/su¹`）→ `qc/chars_draft_dropped.tsv`；保留 ~2280。
- `oral_888`：21 条 `qc_flag=len_mismatch`（音节数与汉字差 ≥3），句子仍留。
- `common_words` 对照图截补全约 84–205 号；小程序 `fang¹`/`fo²` 含方案外声母 **f**，按截图保留。
- 云惟利图表九全表 OCR 已迁 `../reports/woon_ocr/`（声母行未校，抽查三/衫误标 `f`）；lexicon 只留人工代表字 30。
- 小王子 `phonetic` 去掉逗号，便于校验。
- 校验韵母已与 `wenchang_ipa.tsv` 对齐（补 `iag`/`iog`/`om`/`ob`），`yiag⁸`/`liag⁸` 不再被判非法。
