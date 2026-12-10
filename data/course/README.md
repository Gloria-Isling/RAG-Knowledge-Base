# 可复现的中文 NLP 教材资料集

来源为《动手学深度学习》（Dive into Deep Learning）官方中文源码中的 24 个 NLP 相关章节，原作者为 Aston Zhang、Zachary C. Lipton、Mu Li、Alexander J. Smola 和 D2L 社区贡献者。本项目不是教材官方项目，也不暗示作者认可本实验。

- 原仓库：[d2l-ai/d2l-zh](https://github.com/d2l-ai/d2l-zh)。
- 固定版本：`e6b18ccea71451a55fcd861d7b96fddf2587b09a`。
- 书籍版本声明：2.0.0；取自该提交的 `config.ini`，不跟随网站后来更新的章节。
- 取得日期：2026-12-11。
- 书籍许可依据：[固定版本 config.ini](https://github.com/d2l-ai/d2l-zh/blob/e6b18ccea71451a55fcd861d7b96fddf2587b09a/config.ini)，声明 `CC-BY-SA-4.0 and MIT-0`。
- 本目录教材正文和从其派生的题库使用 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，完整条款见 `LICENSE-CC-BY-SA-4.0.txt`。上游根目录另有 Apache-2.0 LICENSE，原样保留为 `UPSTREAM-LICENSE.txt`，不将其混同于教材正文的许可。

## 做过哪些修改

`documents/` 是从 Markdown 导出的纯文字，而不是教材完整镜像。`import_corpus.py` 移除代码块、展示公式、图片、练习、讨论和部分排版标记，保留正文、标题、行内公式与参考标签。不执行教材代码，不生成教材没有给出的答案。由于移除了图片和展示公式，本版本不适合评估依赖图片或完整公式推导的问题。

每章的上游路径、固定下载地址、原文 SHA-256、导出文字 SHA-256、字符数和题目划分都在 `manifest.json`。原始 Markdown 缓存在本机 `.cache/course-source/`；可共享的导出文字直接入库。

```powershell
# 不联网检查入库文字是否被意外改动
uv run python import_corpus.py --verify-only

# 按固定版本重新下载/清洗，并核对两份指纹
uv run python import_corpus.py

# 单独建立教材索引输入，不覆盖原来的玩具演示
uv run python prepare.py --input data/course/documents --output data/processed/course-chunks.jsonl
uv run python retrieve.py "词表中的未知词元有什么作用？" --chunks data/processed/course-chunks.jsonl
```

## 问题划分约定

资料全集对所有方法开放。问题按其标注来源章节分组，同章的所有题只能属于一种划分：6 章开发、6 章验证、12 章保留测试。章节间概念可能相关，因此不能把这种划分称为完全独立的跨领域评测。

计划每章 5 道问题，共 120 道，其中 96 道可回答、24 道证据不足。题目由 AI 辅助起草，原文位置与数据一致性由程序检查；人工复核延后，题库不会标记为“已完成人工标注”。

引用教材时使用：Zhang, A., Lipton, Z. C., Li, M., and Smola, A. J. (2023). *Dive into Deep Learning*. Cambridge University Press. https://d2l.ai/
