# 展示与交付文件

## 中期检查

[中期目录](midterm/README.md)包含 [3 页中文报告](midterm/OurTeam_Milestone.pdf)、[5 页进展幻灯片](midterm/OurTeam_Milestone_Slides.pdf)、可编辑源稿、讲解提纲与复算命令。两份 PDF 使用 OurTeam 暂代组号。单独演示时可用下面列出的录屏和样例文本。

## 期末答辩与项目资料

- `rag-presentation.pptx`：9 页中文答辩稿，文字、流程和结果表均可编辑，每页带讲者备注。
- `demo.mp4`：47.8 秒实际本地页面操作录屏，附中文字幕，无配音。
- `demo.srt`：可修改的独立字幕。
- `ui-demo.png`：录屏过程中保存的真实界面截图。
- `results-summary.json`：由实测逐题记录汇总，供演示稿使用。
- `talk.md`：约 5 分钟的中文讲解提纲。
- `manifest.json`：交付文件的 SHA-256 指纹与核对记录。

英文报告位于 `report/main.pdf`，正文 8 页、参考文献另 1 页；源稿和生成表格脚本也在 `report/`。小组署名和人工复核仍为待确认，详见 `docs/12-review-and-contributions.md`。

`build_slides.mjs` 是材料构建脚本，不是运行 RAG 所需依赖。它使用 Codex 的 `@oai/artifact-tool`，并从环境变量读取 `RUNTIME_NODE_MODULES`、`RUNTIME_PYTHON`、`SLIDES_SKILL_DIR`。正常答辩直接用 PowerPoint 修改已交付的 PPTX，无需安装这套构建工具。

`record_demo.cjs` 使用 Playwright 控制本机 Edge 和已经启动的 Streamlit。它只录制该页面，不录制整个桌面。录屏可由普通屏幕录制工具重新制作；本次版本保留了实际操作与等待过程，未用图片伪装运行结果。
