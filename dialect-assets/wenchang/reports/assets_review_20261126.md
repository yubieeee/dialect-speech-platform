# dialect-assets 审查 · 2026-11-26

由 `python -m corpus_kit qc-assets` 生成（只读）。清洗草稿用 `qc-lexicon`。

## lexicon

| 文件 | 条数 | 类 | bad_ph | 方案外 f | 繁体 |
|------|------|----|--------|----------|------|
| chars_2800_draft.tsv | 890 | pinyin | 0 | 0 | 0 |
| chars_draft.tsv | 2280 | pinyin | 0 | 0 | 0 |
| common_words.tsv | 205 | pinyin | 2 | 2 | 0 |
| geguo_guoge.tsv | 1 | pinyin | 0 | 0 | 0 |
| jiujiu_bujian.tsv | 8 | pinyin | 0 | 0 | 0 |
| little_prince_rose.tsv | 13 | pinyin | 0 | 0 | 0 |
| musheng_letter.tsv | 25 | pinyin | 0 | 0 | 0 |
| oral_888_draft.tsv | 349 | pinyin | 0 | 0 | 0 |
| qiannian_guyantian.tsv | 11 | pinyin | 0 | 0 | 0 |
| raoshe_shunkouliu.tsv | 6 | pinyin | 0 | 0 | 0 |
| shui_diao_ge_tou.tsv | 19 | pinyin | 0 | 0 | 0 |
| woon_examples_draft.tsv | 25 | ipa |  |  | 0 |
| woon_homophones_draft.tsv | 30 | ipa |  |  | 0 |
| wuzhi_shange.tsv | 5 | pinyin | 0 | 0 | 0 |
| zhongqiu_bing.tsv | 5 | pinyin | 0 | 0 | 0 |

## sentences

| 文件 | 条数 | bad_ph | phonetic 含逗号 | 繁体 |
|------|------|--------|-----------------|------|
| geguo_guoge_gold.jsonl | 1 | 0 | 0 | 0 |
| jiujiu_bujian_gold.jsonl | 8 | 0 | 0 | 0 |
| little_prince_rose_gold.jsonl | 13 | 0 | 0 | 0 |
| musheng_letter_gold.jsonl | 25 | 0 | 0 | 0 |
| oral_888_draft.jsonl | 132 | 0 | 0 | 0 |
| qiannian_guyantian_gold.jsonl | 11 | 0 | 0 | 0 |
| raoshe_shunkouliu_gold.jsonl | 6 | 0 | 0 | 0 |
| shui_diao_ge_tou_gold.jsonl | 19 | 0 | 0 | 0 |
| wuzhi_shange_gold.jsonl | 5 | 0 | 0 | 0 |
| zhongqiu_bing_gold.jsonl | 5 | 0 | 0 | 0 |

## gold ↔ lexicon tsv

| gold | tsv | n | 拼音不一致 |
|------|-----|---|------------|
| musheng_letter_gold.jsonl | musheng_letter.tsv | 25/25 | 0 |
| shui_diao_ge_tou_gold.jsonl | shui_diao_ge_tou.tsv | 19/19 | 0 |
| little_prince_rose_gold.jsonl | little_prince_rose.tsv | 13/13 | 0 |
| qiannian_guyantian_gold.jsonl | qiannian_guyantian.tsv | 11/11 | 0 |
| wuzhi_shange_gold.jsonl | wuzhi_shange.tsv | 5/5 | 0 |
| zhongqiu_bing_gold.jsonl | zhongqiu_bing.tsv | 5/5 | 0 |
| geguo_guoge_gold.jsonl | geguo_guoge.tsv | 1/1 | 0 |
| jiujiu_bujian_gold.jsonl | jiujiu_bujian.tsv | 8/8 | 0 |
| raoshe_shunkouliu_gold.jsonl | raoshe_shunkouliu.tsv | 6/6 | 0 |

## manifest / OCR 位置

- manifest 71 条；缺 wav 0；清单外 wav ['教师节__clip0024.wav']
- 云惟利 OCR 在 lexicon：无；reports/woon_ocr：['woon_homophones_ocr.tsv', 'woon_notes_draft.tsv']

## 约定

- lexicon 不放全表 OCR；工作稿只在 `reports/woon_ocr/`
- `common_words` 的 `f-` 按图截保留，记 scheme_f，不当非法音节去删
- 长句 / 短文 tsv 用 max_syl=40；common_words 用 8；单字表用 2
