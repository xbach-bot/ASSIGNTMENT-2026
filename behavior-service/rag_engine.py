import glob
import os

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class KnowledgeBase:
    def __init__(self, kb_dir="kb"):
        self.kb_dir = kb_dir
        self.docs = []
        self.sources = []
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words=None)
        self.doc_matrix = None

    def load(self):
        self.docs = []
        self.sources = []

        for file_path in sorted(glob.glob(os.path.join(self.kb_dir, "*.md"))):
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
            chunks = split_chunks(text)
            for idx, chunk in enumerate(chunks):
                self.docs.append(chunk)
                self.sources.append(f"{os.path.basename(file_path)}#chunk-{idx + 1}")

        if not self.docs:
            self.docs = ["Không có dữ liệu KB."]
            self.sources = ["empty"]

        self.doc_matrix = self.vectorizer.fit_transform(self.docs)

    def retrieve(self, query, top_k=3):
        if self.doc_matrix is None:
            self.load()

        q = query.strip() if query else ""
        if not q:
            return [
                {"source": self.sources[i], "content": self.docs[i], "score": 0.0}
                for i in range(min(top_k, len(self.docs)))
            ]

        q_vec = self.vectorizer.transform([q])
        sims = cosine_similarity(q_vec, self.doc_matrix)[0]
        idx_sorted = sims.argsort()[::-1][:top_k]

        return [
            {
                "source": self.sources[i],
                "content": self.docs[i],
                "score": float(sims[i]),
            }
            for i in idx_sorted
        ]


def split_chunks(text, chunk_size=500):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    chunks = []
    current = []
    current_len = 0

    for line in lines:
        if current_len + len(line) > chunk_size and current:
            chunks.append(" ".join(current))
            current = [line]
            current_len = len(line)
        else:
            current.append(line)
            current_len += len(line)

    if current:
        chunks.append(" ".join(current))

    return chunks
