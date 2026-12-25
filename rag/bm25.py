"""BM25 keyword search over authorized records."""
import re

from rank_bm25 import BM25Okapi

# Keeps medical tokens such as hba1c, 120/80, b12, type-2 and 7.8 intact.
TOKEN = re.compile(r"[a-z0-9µ]+(?:[./\-][a-z0-9]+)*")

STOPWORDS = frozenset("""a an and are as at be been by can could did do does for
from had has have his her how i in is it its me my of on or our patient patients
please show tell that the their them there these this to was were what when where
which who will with would you your about any all""".split())


def tokenize(text):
    tokens = []
    for token in TOKEN.findall(str(text).lower()):
        if token in STOPWORDS:
            continue
        # Light plural folding so "medications" matches "medication".
        if len(token) > 4 and token.endswith("s") and not token.endswith(("ss", "is", "us")):
            token = token[:-1]
        tokens.append(token)
    return tokens


class BM25Retriever:

    @staticmethod
    def search(query, records, limit=20):
        """Return record IDs ordered best first; only records sharing a term."""
        terms = tokenize(query)
        if not terms or not records:
            return []

        corpus = [tokenize(f"{r['title']} {r['text']}") or ["_"] for r in records]
        scores = BM25Okapi(corpus).get_scores(terms)

        wanted = set(terms)
        # BM25 IDF can be zero or negative in very small sets, so membership
        # is decided by term overlap and the score is used only for ordering.
        matches = [
            (float(score), record["id"])
            for score, record, tokens in zip(scores, records, corpus)
            if wanted.intersection(tokens)
        ]
        matches.sort(key=lambda item: (-item[0], item[1]))
        return [record_id for _, record_id in matches[:limit]]
