> 阅读提示：本文保留最初的入门步骤。当前版本新增 24 章课程资料、120 题和第四种重排序方法，最新入口与复现方式见 [README](../README.md) 和 [复现说明](10-reproduce.md)。

# 第二步：先找对资料

本步只看 `retrieve.py`。所有方法读取同一份文本块；默认返回前 5 个结果。此时还没有写答案。

## B1：BM25 关键词基线

```powershell
uv run python retrieve.py "相邻文本块为什么要有重叠？" --method bm25
```

代码先对问题和原文使用同一套 jieba 分词。BM25 会考虑词语在当前块中出现多少次、在整套资料中有多少块包含它，以及当前块有多长。默认 `k1=1.5`、`b=0.75`。

`BM25.__init__` 准备统计信息，`BM25.search` 执行评分。公式采用正值 IDF：

```text
idf(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
score = Σ idf(t) × tf(t) × (k1 + 1)
        / (tf(t) + k1 × (1 - b + b × 文本长度 / 平均长度))
```

N 是文本块数量，df 是包含某词的块数，tf 是该词在当前块中的次数。程序去重问题词、过滤一小组固定停用词，并保留否定词。不匹配任何有效词项时返回空列表，不拿零分片段凑数。

## B2：BGE + FAISS 语义检索

第一次使用需要下载依赖和模型。运行：

```powershell
uv sync --locked --extra dense
uv run --extra dense python retrieve.py "句子刚好在片段边界被截断，怎样减轻这个问题？" --method dense
```

使用立项指定的 `BAAI/bge-small-zh-v1.5`，权重版本固定在代码中。文档不加检索指令，问题加上模型说明中的中文检索前缀。向量做归一化，FAISS `IndexFlatIP` 用内积进行精确搜索，此时内积等于余弦相似度。BGE 固定使用 CPU，以便没有独立显卡的同学也能运行。

文档向量缓存在 `.cache/dense/`。缓存名称同时包含资料内容和模型版本信息，修改资料或切分设置后会重新建立缓存。模型权重由 Hugging Face 的本地缓存管理，不提交到仓库。网络无法访问模型托管站点时，BM25 仍可使用；程序不会把 BM25 结果冒充成 BGE 结果。

## H1：RRF 混合检索

```powershell
uv run --extra dense python retrieve.py "怎样减轻片段边界造成的信息丢失？" --method hybrid
```

BM25 和 BGE 分别提供最多 20 个候选，再计算：

```text
融合分数 = 1 / (60 + BM25名次) + 1 / (60 + BGE名次)
```

名次从 1 开始。如果某片段只出现在一个候选列表，就只累加该列表的贡献。这里的 60 是平滑常数，不是返回结果数量。同一列表的重复编号不重复加分。演示语料只有十几个块，候选集合会比 20 小。

## 如何看结果

每条结果显示原文、来源、块编号和当前方法的得分。分数只用于该方法内排序，不能横向当成“回答正确概率”。尤其是向量检索，即使资料中完全没有答案，也可能找出相对最相似的片段。

先人工读第一名，看看它能不能回答问题；再观察相关片段是否落在后几名。遇到失败，记录问题和返回片段，比盲目换大模型更有助于定位原因。

## 使用与实现的边界

项目自己实现 BM25 评分和 RRF 融合；jieba、Sentence Transformers、BGE 权重和 FAISS 属于已有工具或模型，不计为从头训练或自主发明。

- [BGE 官方模型说明](https://huggingface.co/BAAI/bge-small-zh-v1.5)
- [Sentence Transformers 编码接口](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
- [FAISS 官方文档](https://faiss.ai/)
- [RRF 原始论文 DOI](https://doi.org/10.1145/1571941.1572114)

可选的 H2 重排序留到真实资料和验证集准备好之后再加入，当前不会输出虚假的 H2 结果。
