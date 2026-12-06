"""BM25 with positive IDF and equal-weight reciprocal rank fusion."""
import math
import re
from collections import Counter


def tokens(text):
    return re.findall(r"[^\W_]+", text.casefold())


def bm25(question, passages):
    query = set(tokens(question))
    docs = [Counter(tokens(p.title + " " + p.text)) for p in passages]
    lengths = [sum(d.values()) for d in docs]
    mean = sum(lengths) / max(1,len(docs)) or 1
    scores = [0.0] * len(docs)
    for term in sorted(query):
        df = sum(term in doc for doc in docs)
        idf = math.log1p((len(docs)-df+.5)/(df+.5))
        for i, doc in enumerate(docs):
            tf = doc[term]
            scores[i] += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * lengths[i]/mean))
    return scores


def fuse(dense_ids, keyword_ids, constant):
    scores = Counter()
    for ranking in (dense_ids, keyword_ids):
        for rank, i in enumerate(ranking,1):
            scores[i] += 1 / (constant + rank)
    return scores
