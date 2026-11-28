# 在工作区核对逐段交付

先逐页从原文建清单，再生成译文。清单每行是一段、一条表行、一个题注或其他范围内的逻辑单元。给相同文字的不同位置各分 ID。确认属于同一段的跨页续文只分一个 ID，按顺序记两个真实来源片段，分别核对译文是否包含两端意思。原件缺页或不可读时先记缺口，交付可译部分并说明限制。切勿依据完成稿倒推应译清单。仅对实际存在且在范围内的材料建立清单。

在 /app/work/inventory.json 中保存：
```json
{"case_id":"example","case_at":"/case_id","targets":["/pairs/*/target"],"locator_sibling":"at","units":[{"id":"u1","parts":[{"at":"p1.2","text":"The signal fell by"},{"at":"p2.1","text":"2.50 mV [3–5], with r = A/B."}],"locks":[{"source":"r = A/B","accept":["r = A/B"]}]}]}
```

这是原创示例。targets 按本案合同指定全部译文叶子；数组用 * 展开，其他段按 JSON Pointer，键名中的 / 写 ~1，~ 写 ~0。定位字段与译文同层时用 locator_sibling 固定键名；只有合同提供 case_id 字段才填 case_at。有独立原文字段且每个单元对应完整译文字段时，可选 `"source_sibling":"source"`，核对该同层字段是否照录冻结原文（仅忽略空白差异），不能用于单个双语字符串。若是单个双语字符串，targets 可为 ["/bilingual"]。不要把原文、状态或审校侧录选为译文。建表时挑出有误译风险的公式、大小写或单位组合做 locks；原件确证的等价排版可在 accept 明列。目标字段是数值等非字符串，或超出这些表示能力时，人工比对该字段的合同和原值；分别说明脚本核验范围。

1. 先从源文逐页逐栏盘点，用已有段号、页区和短锚点核对页首、页尾与末个在范围内的单元。清单与原件对读后冻结。长文按完成批次保存译文及映射。
2. 从 Skill 根运行 `python3 scripts/check_coverage.py --skeleton /app/work/inventory.json > /app/work/bindings.json`。填入实际译文字段。例如 `{"bindings":[{"id":"u1","target":"/pairs/0/target","locator":"/pairs/0/at"}]}`。脚本只读最终文件。绑定到整叶可省略 span；多个单元同处一叶时，用 Unicode 字符从 0 起的左闭右开 [start,end] 切出各自译文。读实际保存的 UTF-8 JSON 后计算范围，勿用字节数或转义后的字符串长度。译文改动后更新偏移并重跑。对已经合并的单元，只在原文逻辑允许时重设分段并保留父位置，勿为消掉告警而合并。
3. 双语单字符串可在 bindings.json 另加 echoes，元素也为 id、target、span。仅允许核对为该单元原文、原文片段或来源定位的区间充当回显；譬如 EN: 原文、ZH: 译文分别标出内容。原译完全相同的专名、公式或合法重复记在人工核销。程序不会依据一段英文判断另一语种的事实全部译入。
4. 对最终成品运行 `python3 scripts/check_coverage.py /app/work/inventory.json /app/work/bindings.json /app/output/result.json > /app/work/coverage-report.json`。返回 0 表示本次机械检查未报差异，1 是待复核项，2 是输入或映射错误。依次核对缺单元、重复 ID、同一范围重复占用、未映射文字、跨页定位以及数字与引用的差异。表格要按行列细分，确认数值跟随正确对象。代码保守匹配方括号数字引文及常见科学量值（如 m³/s、W/m²、kPa/min），同等的 Unicode 上标和显式 ^ 写法视为同一单位；换算、作者年份引文、复杂公式、语义关系与同数异义需回原件人工核验，按需加入锁。
5. 只修有原件依据的译文；无关告警在 /app/work 记 ID、差异、依据与处理，保留不确定项。重跑后再检查原合同的键、类型、嵌套、枚举、case_id 和最终文件可解析性。覆盖报告、映射和工作 ID 只在工作区使用。没有 Python 时，按同一源清单逐段手工核销并说明实际核对方式。
