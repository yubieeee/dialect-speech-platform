# sources · 台账与本机工作目录（无工具脚本）

本目录 **只放数据/台账**，不放 Python 工具。  
与工具库里的 `corpus-kit/corpus_kit/sources/`（爬取、本机导入的代码包）不是同一处。

| 内容 | 说明 |
|------|------|
| [`BIBLIOGRAPHY.md`](BIBLIOGRAPHY.md) | 资料台账（版权、用途、本机路径） |
| `notes/` | 研究笔记 |
| `private_files/` | mine `--keep-original` 原件备份（gitignore） |
| `mine_work/` / `crawl_dl/` | 入库中间产物（gitignore） |

书摘 / 繁转简 / 拼音校验等脚本在工具库：

```bash
cd /path/to/dialect-speech-platform
conda activate tts
PYTHONPATH=corpus-kit python -m corpus_kit extract-dict --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit extract-oral --dialect wenchang
PYTHONPATH=corpus-kit python -m corpus_kit zh-convert --scan dialect-assets/wenchang/lexicon
```

详见 [`../../../corpus-kit/README.md`](../../../corpus-kit/README.md)。
