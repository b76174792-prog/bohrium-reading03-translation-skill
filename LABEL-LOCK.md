# 原图标签锁定（Python 3，标准库）

仅适用于本案已有兼容的双语 labels 数组合同，或明确规定与下述本地六键对象无损对应的合同。不要为了运行脚本改动官方交付结构。已核验的清单存在且合同适配时，最终组装必须执行 merge 与 check；没有清单或不能适配时不要猜测，遵守原合同。

1. 先放大原图逐项核对，记录稳定且唯一的**位置 ID**（按原图面板／阅读顺序）；清单顺序就是最终显示顺序。允许两个位置的源文字完全相同。大小写、空格、Unicode 字形要原样记录；不以 OCR、生稿或同一模型的第二次输出充当已核验文字。
2. 单独保管已核验的 `verified-labels.json`。源字面只由它供给。例如：

```json
{"labels":[{"id":"panel-1:left-label","source":"Control","mode":"translate"},{"id":"panel-1:axis-end","source":"Q","mode":"copy"}]}
```

3. 译者只回传 ID 和译文，不回传、不决定源字形。需要翻译时填目标文字；已经确认只需照录的符号用 `copy`，可用空 zh 作占位。每个 ID 均出现一次；返回顺序不限：

```json
{"labels":[{"id":"panel-1:axis-end","zh":""},{"id":"panel-1:left-label","zh":"对照组"}]}
```

4. 本地兼容合同为六键 `source`、`caption_en`、`caption_zh`、`labels`、`reading_note_zh`、`uncertainty_zh`；`labels` 为 `{"en":"…","zh":"…"}` 数组（初稿可有待锁定的字形；数量须一致），其余均为字符串。用不同于初稿和正式结果的临时文件接收 UTF-8；两步返回 0 才把该文件交付为结果。终端若会重编码 stdout，将 CLI 作为子进程捕获原始字节写入临时文件。

```text
python scripts/label_lock.py merge --manifest verified-labels.json --payload draft.json --translations label-translations.json > staged.json
python scripts/label_lock.py check --manifest verified-labels.json --payload staged.json
```

出错返回非零，不产出可交付的 JSON。正式结果不增加 ID 或清单字段，除 labels 外不改任何值。检查的是**源标签**，以及 copy 模式的目标符号；不检查译文语义、公式其他位置、箭头或读图说明，仍需对原图核查。此步骤不需要网络、OCR 软件或额外模型。