# lexicon 抽检清洗 · 2026-11-26

## 计数

| 表 | 清洗前 | 保留 | 剔除 | 备注 |
|----|--------|------|------|------|
| chars_draft | 2460 | 2280 | 180 | {'conflict_2800': 180} |
| chars_2800 | 890 | 890 | 0 | {} |
| oral_888 | 349 | 349 | invalid 0 | {'len_mismatch': 21} |

## chars_draft 剔除样例（conflict_2800 / bad_*）

| char | phonetic | tongyin | reason |
|------|----------|---------|--------|
| 两 | lud⁸ |  | conflict_2800 |
| 两 | su¹ |  | conflict_2800 |
| 产 | i⁴ | 医 | conflict_2800 |
| 会 | hab⁷ |  | conflict_2800 |
| 会 | sim² | 沉 | conflict_2800 |
| 伪 | leg⁷ | 勒 | conflict_2800 |
| 作 | gai⁴ | 界 | conflict_2800 |
| 儿 | deg⁷ |  | conflict_2800 |
| 儿 | ziang³ |  | conflict_2800 |
| 凯 | gui⁴ | 桂 | conflict_2800 |
| 到 | ddao⁴ | 导 | conflict_2800 |
| 到 | lou² | 炉 | conflict_2800 |

## chars_draft 保留抽样

| char | phonetic | tongyin |
|------|----------|---------|
| 三 | da¹ | 三 |
| 唬 | hhu³ | 胡 |
| 弟 | ddi⁵ | 地 |
| 枫 | pong¹ | 丰 |
| 狞 | neng² | 宁 |
| 繁 | pan² | 烦 |
| 蜍 | su² | 除 |
| 钊 | ziao¹ | 招 |

## 规则

- `chars_draft` 与附录一 `chars_2800` 读音不一致、且同音字不是本字 → 视为错绑字头，剔除。
- `oral_888` 音节数与汉字数差 ≥ 3 只打 `qc_flag=len_mismatch`，句子仍留着等人校。
- 未做母语终校；`common_words` / 图截金标未改。

