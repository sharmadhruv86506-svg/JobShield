import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MIN_SCORE = 0.08   # passages below this score are not shown
TOP_K = 3

# Load the small knowledge base once
ENTRIES = json.loads((Path(__file__).parent / "kb.json").read_text(encoding="utf-8"))
DOCS = [f'{e["title"]} {e["keywords"]} {e["text"]}' for e in ENTRIES]
VECTORIZER = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
MATRIX = VECTORIZER.fit_transform(DOCS)


def retrieve(text, result, company):
    # Build a query from the red flags, the domain status and the post itself
    names = " ".join(f["name"] for f in result["findings"])
    status = company["status"] if company else ""
    query = f"{names} {names} {status} {text[:1500]}"
    scores = cosine_similarity(VECTORIZER.transform([query]), MATRIX)[0]
    best = sorted(range(len(ENTRIES)), key=lambda i: scores[i], reverse=True)[:TOP_K]
    found = []
    for i in best:
        if scores[i] >= MIN_SCORE:
            e = ENTRIES[i]
            found.append({"title": e["title"], "text": e["text"], "source": e["source"],
                          "url": e["url"], "score": round(float(scores[i]), 2)})
    return found