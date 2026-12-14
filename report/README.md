# 英文技术报告

`main.tex` 是可编辑源稿，`main.pdf` 是编译版本。当前正文 8 页，参考文献另占 1 页。模板文件 `acl.sty`、`acl_natbib.bst` 来自 [ACL 官方样式仓库](https://github.com/acl-org/acl-style-files)，固定提交 `d5adc823ff0f80f98c80405ca0ab66c68e684409`，保留原文件内的版权和许可声明。报告使用 preprint 双栏样式，不冒充正式发表论文。

结果表格由 `build_tables.py` 读取实际 JSON 生成，避免手抄数字。编译需要 Python 3.12、LaTeX（如 MiKTeX/TeX Live）和 BibTeX：

```powershell
uv run --no-sync python report/build_tables.py
cd report
pdflatex -interaction=nonstopmode -halt-on-error main.tex
bibtex main
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

英文正文明确说明：题库由 AI 起草，人工质量评分、作者信息和小组贡献暂未确认。技术内容和实验结果可以审核，署名不能替小组虚构。中文理解路线见 `docs/00-start-here.md`，答辩讲解另放在 `delivery/`。
