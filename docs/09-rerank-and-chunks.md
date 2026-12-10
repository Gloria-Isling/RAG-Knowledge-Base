# 第七步：先粗查，再精读候选片段

原来的混合检索会合并两份排名。新增的 `rerank` 在此基础上，把 RRF 前 20 个片段与问题成对交给 `BAAI/bge-reranker-base` 打分，再保留排名靠前的片段。可以把它理解为：先查目录找到候选，再逐段读一遍。

| 名称 | 实际步骤 | 主要成本 |
|---|---|---|
| B1 / bm25 | 中文分词后匹配关键词 | 低 |
| B2 / dense | BGE 向量与 FAISS 内积检索 | 问题编码 |
| H1 / hybrid | BM25 + BGE，各取 20 个，RRF 合并 | 两路检索 |
| H2 / rerank | H1 前 20 个，再成对评分 | 20 对文本的模型推理 |

四种方式共享资料、切分和题目。重排序不是生成答案，也不保证一定比 BM25 好。它的分数不是正确率。本项目固定模型提交号，使用 CPU、4 个 PyTorch 线程、8 对一批；不训练新模型。

## 两种切分

`fixed` 是等长窗口。`paragraph` 仍有最大字符数，但优先在窗口后半段的空行结束，没有空行则寻找句末或换行，最后才退回固定窗口。相邻块继续重叠 40 个字符，原文坐标不变。它是“边界优先的窗口”，不是自动理解语义主题。

```powershell
uv run python prepare.py --input data/course/documents --strategy paragraph --chunk-size 240
uv run --extra dense python retrieve.py "词元化的作用是什么？" --method rerank
```

字符不是模型 token。BGE 输入、重排序的问题与片段总长度都在调用前检查，超过模型上限会报错，不悄悄截断。模型权重首次下载较慢，之后由 Hugging Face 缓存复用。

模型依据：[BGE 重排序器说明](https://huggingface.co/BAAI/bge-reranker-base)。
