"""第二步：比较 BM25、BGE 向量检索和 RRF 混合检索。"""

import argparse
import hashlib
import json
import logging
import math
import re
from collections import Counter
from pathlib import Path

import jieba

from prepare import DEFAULT_CHUNKS, ROOT, load_chunks

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
# 固定模型版本，避免未来下载到更新的权重而无法复现实验。
MODEL_REVISION = "7999e1d3359715c523056ef9478215996d62a620"
QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："
RERANKER_NAME = "BAAI/bge-reranker-base"
RERANKER_REVISION = "2cfc18c9415c912f9d8155881c133215df768a70"
CPU_THREADS = 4
METHODS = ("bm25", "dense", "hybrid", "rerank")
STOPWORDS = set("的 了 是 在 和 与 及 吗 呢 啊 请 什么 如何 为什么 一个 哪些 怎样".split())
jieba.setLogLevel(logging.WARNING)


def tokenize(text):
    """问题与资料共用同一个分词器；保留否定词，不把“不”当停用词。"""
    return [
        word
        for word in jieba.lcut(text.lower(), HMM=False)
        if word not in STOPWORDS and re.search(r"[\w]", word)
    ]


def corpus_digest(chunks):
    serialized = json.dumps(chunks, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class BM25:
    """自己实现评分公式；分词、词频和文档频率只在建索引时计算一次。"""

    def __init__(self, chunks, k1=1.5, b=0.75):
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("BM25 参数需要 k1 > 0 且 0 <= b <= 1。")
        self.chunks, self.k1, self.b = chunks, k1, b
        self.counts = [Counter(tokenize(chunk["text"])) for chunk in chunks]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average_length = sum(self.lengths) / max(len(chunks), 1)
        self.df = Counter(word for count in self.counts for word in count)

    def search(self, query, top_k):
        query_words = set(tokenize(query))
        ranked = []
        for chunk, counts, length in zip(self.chunks, self.counts, self.lengths):
            score = 0.0
            for word in sorted(query_words):
                frequency = counts[word]
                if frequency == 0:
                    continue
                idf = math.log1p((len(self.chunks) - self.df[word] + 0.5) / (self.df[word] + 0.5))
                length_norm = 1 - self.b + self.b * length / max(self.average_length, 1)
                score += idf * frequency * (self.k1 + 1) / (frequency + self.k1 * length_norm)
            # 没有匹配时不凑满 top_k，避免把零分片段当成证据。
            if score > 0:
                ranked.append(dict(chunk, score=score))
        return sorted(ranked, key=lambda item: (-item["score"], item["chunk_id"]))[:top_k]


def reciprocal_rank_fusion(rankings, top_k, k=60):
    """按名次融合，不直接相加 BM25 分数与余弦相似度。"""
    if k <= 0 or top_k <= 0:
        raise ValueError("RRF 的 k 和 top_k 必须大于 0。")
    scores, records = Counter(), {}
    for ranking in rankings:
        seen = set()
        for rank, chunk in enumerate(ranking, 1):
            chunk_id = chunk["chunk_id"]
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            scores[chunk_id] += 1 / (k + rank)
            records[chunk_id] = chunk
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))[:top_k]
    return [dict(records[chunk_id], score=scores[chunk_id]) for chunk_id in ordered]


class Retriever:
    """所有检索方式共用完全相同的文本块。BGE 只在需要时加载。"""

    def __init__(self, chunks, cache_dir=ROOT / ".cache/dense", candidates=20, rrf_k=60):
        if not chunks or candidates <= 0 or rrf_k <= 0:
            raise ValueError("文本块不能为空，候选数和 RRF 常数必须大于 0。")
        self.chunks = chunks
        self.bm25 = BM25(chunks)
        self.cache_dir = Path(cache_dir)
        self.candidates, self.rrf_k = candidates, rrf_k
        self.model = self.index = None
        self.reranker = None

    def ensure_dense(self):
        if self.index is not None:
            return
        try:
            import faiss
            import numpy as np
            import torch
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise RuntimeError(
                "向量依赖未安装。请使用 uv run --extra dense ...，或先运行 uv sync --extra dense。"
            ) from error

        torch.set_num_threads(CPU_THREADS)
        self.model = SentenceTransformer(
            MODEL_NAME,
            revision=MODEL_REVISION,
            device="cpu",
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
        texts = [chunk["text"] for chunk in self.chunks]
        self._check_token_lengths(texts)
        # 缓存同时绑定资料内容和模型版本，换资料/换块大小后不会误用旧向量。
        key = hashlib.sha256(
            f"{corpus_digest(self.chunks)}:{MODEL_NAME}:{MODEL_REVISION}".encode()
        ).hexdigest()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = self.cache_dir / f"{key}.npy"
        if cache_path.exists():
            vectors = np.load(cache_path, allow_pickle=False)
        else:
            vectors = self.model.encode(
                texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False
            )
            np.save(cache_path, vectors, allow_pickle=False)
        expected = (len(texts), self.model.get_embedding_dimension())
        if vectors.shape != expected or not np.isfinite(vectors).all():
            raise ValueError(f"向量缓存损坏，请删除该缓存后重试：{cache_path}")
        vectors = np.ascontiguousarray(vectors, dtype="float32")
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)

    def ensure_reranker(self):
        if self.reranker is not None:
            return
        try:
            import torch
            from sentence_transformers import CrossEncoder
        except ImportError as error:
            raise RuntimeError("重排序需要 uv sync --extra dense。") from error
        torch.set_num_threads(CPU_THREADS)
        self.reranker = CrossEncoder(
            RERANKER_NAME,
            revision=RERANKER_REVISION,
            device="cpu",
            max_length=512,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
            activation_fn=torch.nn.Identity(),
        )

    def rerank(self, query, candidates, top_k):
        """只重排 RRF 的前 candidates 个结果；分数是相关性 logit，不是概率。"""
        self.ensure_reranker()
        pairs = [(query, hit["text"]) for hit in candidates]
        lengths = self.reranker.tokenizer(
            [p[0] for p in pairs],
            [p[1] for p in pairs],
            truncation=False,
            padding=False,
            return_length=True,
        )["length"]
        if max(lengths, default=0) > 512:
            raise ValueError("问题与片段合计超过重排序器的 512 token 限制，请缩短输入。")
        scores = self.reranker.predict(pairs, batch_size=8, show_progress_bar=False)
        ranked = [dict(hit, score=float(score)) for hit, score in zip(candidates, scores)]
        return sorted(ranked, key=lambda hit: (-hit["score"], hit["chunk_id"]))[:top_k]

    def _check_token_lengths(self, texts):
        # 字符数与 token 数不同：超长输入直接报错，避免模型静默截断证据。
        lengths = self.model.tokenizer(texts, truncation=False, padding=False, return_length=True)[
            "length"
        ]
        if max(lengths, default=0) > self.model.max_seq_length:
            raise ValueError(
                f"输入超过 BGE 的 {self.model.max_seq_length} token 限制，请减小块大小或缩短问题。"
            )

    def dense_search(self, query, top_k):
        self.ensure_dense()
        encoded_query = QUERY_PREFIX + query
        self._check_token_lengths([encoded_query])
        vector = self.model.encode(
            [encoded_query], normalize_embeddings=True, show_progress_bar=False
        )
        scores, positions = self.index.search(
            vector.astype("float32"), min(top_k, len(self.chunks))
        )
        return [
            dict(self.chunks[int(index)], score=float(score))
            for score, index in zip(scores[0], positions[0])
            if index >= 0
        ]

    def search(self, query, method="bm25", top_k=5):
        if method not in METHODS or top_k <= 0:
            raise ValueError(f"method 应为 {METHODS}，top_k 必须大于 0。")
        if not query.strip() or not tokenize(query):
            return []
        if method == "bm25":
            return self.bm25.search(query, top_k)
        if method == "dense":
            return self.dense_search(query, top_k)
        count = max(self.candidates, top_k)
        fused = reciprocal_rank_fusion(
            [self.bm25.search(query, count), self.dense_search(query, count)],
            count if method == "rerank" else top_k,
            self.rrf_k,
        )
        return self.rerank(query, fused, top_k) if method == "rerank" else fused


def format_source(chunk):
    page = f"，第 {chunk['page']} 页" if chunk["page"] is not None else ""
    return f"{chunk['source']}{page}，字符 {chunk['start']}–{chunk['end']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="要查找的问题")
    parser.add_argument("--method", choices=METHODS, default="bm25")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    try:
        hits = Retriever(load_chunks(args.chunks)).search(args.query, args.method, args.top_k)
    except (ValueError, RuntimeError, OSError) as error:
        parser.exit(1, f"检索失败：{error}\n")
    print(f"问题：{args.query}\n方法：{args.method}，返回 {len(hits)} 个片段（分数不是正确率）。")
    for number, hit in enumerate(hits, 1):
        print(
            f"\n[{number}] {format_source(hit)}\n编号：{hit['chunk_id']}，分数：{hit['score']:.4f}\n{hit['text']}"
        )


if __name__ == "__main__":
    main()
