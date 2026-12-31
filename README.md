# 中文课程资料问答：从零理解 RAG

**先从资料里找证据，再让模型根据证据回答，并保留原文位置。** 这就是本项目的 RAG 流程，不需要从头训练大模型。

本仓库按 Track B 立项实现 PDF/TXT/MD 处理、四种检索、本地回答、引用检查、中文界面和可复现实验。刚入门请读 [从零认识这个项目](docs/00-start-here.md)。成品入口：[交付目录](delivery/README.md)、[英文报告](report/main.pdf)、[中文结果解读](docs/11-results.md)。

## 期末答辩

[材料清单与分阶段打包](delivery/README.md) · [实验结果文件索引](experiments/README.md) · [中文逐题复盘](docs/17-evidence-trace.md)

- 先看[实机录屏](delivery/demo.mp4)，再按[8 分钟讲稿](delivery/talk.md)对照[中文幻灯片](delivery/final/OurTeam_Final_Slides.pdf)。[PowerPoint 源稿](delivery/rag-presentation.pptx)每页都带讲者备注。
- [英文 ACL 报告](report/main.pdf)含 8 页正文和 1 页参考文献。[贡献说明](delivery/final/OurTeam_Contributions.pdf)按立项分工与实际记录分列，个人工作待核对。
- 重排在原版前五块找全了 48 道可答题的证据。其中 32 次作答通过引用检查，22 次实际摘录覆盖全部标注。可直接[打开实验复盘](docs/17-evidence-trace.md)查看各题原文。

## 中期检查

先看 [3 页中文报告](delivery/midterm/OurTeam_Milestone.pdf)和 [5 页进展幻灯片](delivery/midterm/OurTeam_Milestone_Slides.pdf)。[中期目录](delivery/midterm/README.md)包含 Word、PowerPoint 源文件、逐页讲解和复查命令。两版题库分开报告，引用失败另有[重放分析](docs/16-citation-replay.md)。

## 先运行起来

使用 Python 3.12，依赖版本由 `uv.lock` 锁定。仓库内含公开教材、题库和已保存结果，可直接运行关键词检索和实验复盘。正式实验使用 Windows、Python 3.12.14 和 CPU 检索。

安装 [uv](https://docs.astral.sh/uv/getting-started/installation/) 后，在仓库目录打开 PowerShell：

```powershell
.\start.ps1
```

打开终端显示的本机地址，通常是 `http://127.0.0.1:8501`。默认使用 24 章公开中文教材，先查 BM25 证据，不要求 GPU 或生成模型。也可以切换到六份自编入门笔记，或上传自己的资料。

如果系统不允许运行 PowerShell 脚本，可逐行执行：

```powershell
uv sync --locked
uv run --no-sync streamlit run app.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
```

四种检索使用 `./start.ps1 -Full`，或先运行 `uv sync --locked --extra dense`。首次会下载 BGE 和重排序模型。生成回答另需本机 Ollama：

```powershell
ollama pull qwen3:4b-instruct-2507-q4_K_M
```

然后勾选“使用本地 Ollama 组织回答”。[复现说明](docs/10-reproduce.md)给出了模型来源、固定版本、安装与断点恢复步骤。

## 怎样看懂代码

先看前五个核心脚本，再按需要查看资料导入、正式实验和复算入口。

| 顺序 | 文件 | 作用 | 中文说明 |
|---|---|---|---|
| 1 | [prepare.py](prepare.py) | 读资料、切块、保存来源位置 | [资料处理](docs/01-prepare.md) |
| 2 | [retrieve.py](retrieve.py) | BM25、BGE、RRF、重排序 | [基础检索](docs/02-retrieval.md)、[重排与切分](docs/09-rerank-and-chunks.md) |
| 3 | [answer.py](answer.py) | 本地回答、拒答和引用检查 | [回答流程](docs/03-answer-and-demo.md) |
| 4 | [app.py](app.py) | 中文演示界面 | [界面使用](docs/03-answer-and-demo.md) |
| 5 | [evaluate.py](evaluate.py) | 计算指标、保存逐题记录 | [评测与复现](docs/10-reproduce.md) |
| 6 | [import_corpus.py](import_corpus.py) | 固定教材版本并检查指纹 | [公开课程资料](docs/07-course-data.md) |
| 7 | [experiment.py](experiment.py) | 验证集选配置，再冻结测试 | [题库划分](docs/08-question-set.md) |
| 8 | [compare_versions.py](compare_versions.py) | 用教材和保存的排名复算两版结果 | [两版题库复测](docs/15-version-comparison.md) |
| 9 | [review_failures.py](review_failures.py) | 检查引用失败的原因 | [58 次重放与换行实验](docs/16-citation-replay.md) |
| 10 | [trace_evidence.py](trace_evidence.py) | 比较排名、引用块和逐字摘录 | [逐题复盘](docs/17-evidence-trace.md) |

注释、README、每步说明和提交信息使用中文，最终技术报告使用英文。报告与演示稿的构建脚本放在 `report/`、`delivery/`，不属于 RAG 主流程。

## 数据与结果

- [教材及许可](data/course/README.md)：24 章固定版本《动手学深度学习》中文正文，约 7.6 万字符。
- [120 道题](data/course/questions.jsonl)：96 道可回答、24 道资料外问题，按章节划分开发、验证和测试。
- [切分消融](experiments/validation-ablation.json)：两种策略、三种块大小。
- [冻结配置](experiments/frozen-config.json)：240 字符固定窗口、40 字符重叠，四方法共用。
- [正式测试记录](experiments/course-test.json)：60 道保留测试题，共 240 次方法与问题组合。
- [修订版补充复测](experiments/course-v2-followup.json)沿用原版配置。两版各 240 条，差异见[逐题对照](docs/15-version-comparison.md)。

**题库由 AI 辅助起草，人工独立复核尚未完成。** Recall/MRR 衡量找证据的效果，不是答案正确率。引用检查通过也不代表结论被原文支持。小组复核按用户要求暂缓，空白字段保留为待确认，见 [复核与贡献模板](docs/12-review-and-contributions.md)。

## 离线查看实验

启动网页，左侧选“实验复盘”。先看原版 `bptt-03`，再切到 `glove-01` 比较两版标注。复盘读取已保存的实验记录，基础环境即可使用。见[操作与统计](docs/17-evidence-trace.md)。

## 验证代码

```powershell
uv run --no-sync python import_corpus.py --verify-only
uv run --no-sync python compare_versions.py
uv run --no-sync python review_failures.py
uv run --no-sync python trace_evidence.py
uv run --no-sync python -m unittest discover -s tests -v
uv run --no-sync python prepare.py --input data/course/documents
uv run --no-sync python evaluate.py --questions data/course/questions.jsonl --split dev --methods bm25 --output outputs/my-dev.json
```

30 项单元测试、两版记录复算、引用重放核验和证据追踪均可离线运行。GitHub Actions 自动执行这些检查。真实 BGE、FAISS、重排序和 Qwen 调用另有实验记录。

## 文件整理约定

正式实验只索引 `data/course/documents`，不要把题库、标准答案、许可文本或报告放进检索资料。

`data/raw/` 放自己的课件；`data/processed/`、`.cache/`、`outputs/` 保存可重建文件和个人输出，默认不提交。`experiments/` 保存用于报告的记录，代码版本、依赖锁和数据指纹帮助复现。

BM25/RRF 逻辑由项目实现；BGE、Qwen 和依赖库使用现有模型与工具。代码、题库草稿、文档和报告含 Codex 辅助，不将自动生成内容归为组员独立贡献。推进依据见 [交付计划](docs/06-delivery-plan.md) 与 [历史开发记录](docs/05-progress.md)。
