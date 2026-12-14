import json
import os
from functools import lru_cache
from time import perf_counter

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
import chromadb
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from knowledge import ALIASES, GUIDES, ROOT

MODELS = {
    "tfidf": lambda: TfidfVectorizer(),
    "char": lambda: TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)),
    "count": lambda: CountVectorizer(binary=True),
}


def chunks(strategy):
    for service, guide in GUIDES.items():
        title = " ".join(a for a, s in ALIASES.items() if s == service)
        words = (title + ". " + guide).split()
        parts = {
            "document": [title + ". " + guide],
            "sentence": [title, guide],
            "window": [" ".join(words[i : i + 6]) for i in range(0, len(words), 4)],
        }
        for part in parts[strategy]:
            yield service, part


@lru_cache
def index(model, strategy):
    names, docs = zip(*chunks(strategy))
    encoder = MODELS[model]()
    vectors = encoder.fit_transform(docs).toarray().astype(float)
    collection = chromadb.EphemeralClient().get_or_create_collection(
        "desk-" + model + "-" + strategy,
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )
    collection.upsert(
        ids=list(map(str, range(len(names)))),
        embeddings=vectors.tolist(),
        metadatas=[{"service": s} for s in names],
    )
    return encoder, collection


def retrieve(requests, model="tfidf", strategy="document"):
    encoder, collection = index(model, strategy)
    vectors = encoder.transform(requests).toarray().astype(float)
    results = collection.query(query_embeddings=vectors.tolist(), n_results=1)
    return [
        row[0]["service"] if vector.any() else None
        for row, vector in zip(results["metadatas"], vectors)
    ]


if __name__ == "__main__":
    cases = json.loads((ROOT / "golden.json").read_text())
    for model in MODELS:
        for strategy in ("document", "sentence", "window"):
            index(model, strategy)
            start = perf_counter()
            predictions = retrieve([c["request"] for c in cases], model, strategy)
            print(
                model,
                strategy,
                sum(p == c["service"] for p, c in zip(predictions, cases)),
                "of",
                len(cases),
                round(1000 * (perf_counter() - start), 2),
                "ms",
            )
