"""BM25 keyword ranking. A word counts more if it is rare, and less if the text is long."""
import re
from collections import Counter, defaultdict

import numpy as np

K1, B = 1.5, 0.75
_STOP = set("a an and are as at be but by for from have i in is it my of on or so that the this to was with me need want looking find show something".split())


def tokenize(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    # Drop a plural "s" so "shampoos" matches "shampoo".
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words if w not in _STOP]


class BM25:
    def __init__(self, texts):
        docs = [tokenize(t) for t in texts]
        lengths = np.array([len(d) for d in docs], dtype=np.float32)
        self.n = len(docs)
        norm = K1 * (1 - B + B * lengths / lengths.mean())
        postings = defaultdict(lambda: ([], []))
        for i, doc in enumerate(docs):
            for word, count in Counter(doc).items():
                postings[word][0].append(i)
                postings[word][1].append(count)
        self.postings = {}
        for word, (ids, counts) in postings.items():
            ids, counts = np.array(ids), np.array(counts, dtype=np.float32)
            rarity = np.log(1 + (self.n - len(ids) + 0.5) / (len(ids) + 0.5))
            self.postings[word] = (ids, rarity * counts * (K1 + 1) / (counts + norm[ids]))

    def scores(self, query):
        total = np.zeros(self.n, dtype=np.float32)
        for word in set(tokenize(query)):
            if word in self.postings:
                ids, values = self.postings[word]
                total[ids] += values
        return total
