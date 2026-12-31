# 实验结果与复算入口

先看 `course-test.json`，搜索 `bptt-03`，即可对照四种方法的提问、排名与生成状态。打开 `evidence-trace.json` 查看同题的证据名次、引用块和摘录覆盖情况。原版和修订版是同一批题的两次运行，请分别统计。

## 对照英文报告

| 文件 | 内容 | 报告位置 |
|---|---|---|
| `validation-ablation.json` | H1 融合检索的六组切分实验，每组 30 道验证题。其中 24 道可答题计入检索质量 | 表 2 |
| `frozen-config.json` | 先选出的 240 字符固定窗口、重叠 40 字符，以及代码和数据指纹 | 第 5 节 |
| `course-test.json` | 原版 60 道测试题 × 4 种方法。每题保留排名、耗时和生成结果 | 表 3–6 |
| `evidence-trace.json` | 两版各 240 条记录。按每条标注追踪原句名次、引用来源和逐字摘录 | 表 7–9 |
| `course-v2-followup.json` | 修订版沿用原配置复测。10 道修订中只有 2 道属于测试集 | 表 9 |
| `citation-replay.json` | 还原原版 58 次失败的输入后重新生成，43 次摘录未逐字命中，10 次来源不符，5 次通过 | 第 8 节 |

`test-audit.json` 记录原版逐题核验。`course-dev-smoke.json`、`demo-smoke.json` 和 `prompt-probe.json` 分别用于开发集、入门样例与单条提示词测试，均不计入正式测试成绩。

## 指标读法

- `summary` 按方法汇总，`records` 按题号和方法展开。`bm25`、`dense`、`hybrid`、`rerank` 分别对应 B1、B2、H1、H2。
- 每版测试有 48 道可答题与 12 道资料外题。`recall_at_5` 先按题计算前五块覆盖的标注比例，再求平均。`full_at_5` 只数全部标注都在前五块内的题目。
- `answered` 表示系统展示了通过引用检查的回答，`abstained` 表示拒答，`invalid_output` 表示未通过检查。人工正确率和语义支持评分仍为空。
- `in_cited_block` 表示标注落在模型所引的文本块内。`in_quote` 要求标注完整落在能唯一定位的摘录区间内。题目汇总要求每条标注都满足条件。
- 以原版 H2 为例，48 题全部在前五块找全，32 题作答通过，29 题引用块包含全部标注，22 题摘录包含全部标注。不能把任何一项读作人工答题正确率。

## 离线核对

解压源码包，在含 `pyproject.toml` 的目录执行以下命令。首次安装依赖需要网络或可用缓存，后续核对不调用生成模型。源码包里的 `experiments` 与单独提交的实验目录来自同一份文件。

```powershell
uv sync --locked
uv run --no-sync python import_corpus.py --verify-only
uv run --no-sync python compare_versions.py
uv run --no-sync python review_failures.py
uv run --no-sync python trace_evidence.py
uv run --no-sync python report/build_tables.py
```
