# 中文课程资料问答实验

本项目按照仓库中的 Track B 立项逐步实现轻量混合 RAG。RAG 可以先理解为“先查资料，再根据证据回答”。

第一步先完成资料处理，代码和说明使用中文注释，按小步提交。

```powershell
uv sync --locked
uv run python prepare.py
```

默认使用 `data/demo/notes/` 的六份自编演示笔记，结果保存在 `data/processed/chunks.jsonl`。

请先阅读 [第一步说明](docs/01-prepare.md)，理解文本块、来源和页码，后续再加入检索、回答与评测。
