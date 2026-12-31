"""Local semantic query matching using sentence-transformers (all-MiniLM-L6-v2)
with automatic TF-IDF cosine-similarity fallback when weights are unavailable.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MODEL_NAME = os.getenv(
    "SEMANTIC_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"
)

INTENT_EXAMPLES: list[tuple[str, str]] = [
    # English
    ("Show monthly crime trends over time", "months"),
    ("Monthly breakdown of incidents by month", "months"),
    ("Compare crimes across years 2017 and 2018", "years"),
    ("Annual crime trend and year over year change", "years"),
    ("Compare crime counts across Karnataka districts", "districts"),
    ("Which district has the highest number of crimes", "districts"),
    ("Show available crime categories breakdown", "categories"),
    ("Most frequent crime types in the dataset", "categories"),
    ("What is the data source and provenance", "source"),
    ("Where do these crime statistics come from", "source"),
    ("Summarize selected records and total count", "total"),
    # Kannada
    ("ತಿಂಗಳ ಅಪರಾಧ ಪ್ರವೃತ್ತಿ ತೋರಿಸಿ", "months"),
    ("ವಾರ್ಷಿಕ ಅಪರಾಧ ಹೋಲಿಕೆ ತೋರಿಸಿ", "years"),
    ("ಜಿಲ್ಲೆಗಳ ಪ್ರಕಾರ ಅಪರಾಧ ಸಂಖ್ಯೆ", "districts"),
    ("ಲಭ್ಯವಿರುವ ಅಪರಾಧ ವರ್ಗಗಳು", "categories"),
    ("ಈ ದತ್ತಾಂಶದ ಮೂಲ ಯಾವುದು", "source"),
    # Hindi
    ("मासिक अपराध के आंकड़े दिखाएं", "months"),
    ("सालाना अपराध तुलना दिखाएं", "years"),
    ("जिलों के अनुसार अपराध की संख्या", "districts"),
    ("उपलब्ध अपराध श्रेणियां दिखाएं", "categories"),
    ("इन आंकड़ों का स्रोत क्या है", "source"),
]


class _SemanticEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loaded = False
        self._backend = "uninitialized"
        self._st_model = None
        self._st_embs = None
        self._tfidf = None
        self._tfidf_matrix = None
        self._load_ms = 0.0

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            t0 = time.perf_counter()
            texts = [t for t, _ in INTENT_EXAMPLES]
            use_st = os.getenv("DISABLE_SENTENCE_TRANSFORMERS", "").lower() not in ("1", "true")
            if use_st:
                try:
                    from sentence_transformers import SentenceTransformer

                    model = SentenceTransformer(MODEL_NAME)
                    self._st_embs = model.encode(texts, normalize_embeddings=True)
                    self._st_model = model
                    self._backend = f"sentence-transformers:{MODEL_NAME}"
                    self._load_ms = round((time.perf_counter() - t0) * 1000, 2)
                    self._loaded = True
                    return
                except Exception:
                    pass

            # Lightweight offline fallback: char_wb + word TF-IDF cosine similarity
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
            self._tfidf_matrix = vec.fit_transform(texts)
            self._tfidf = vec
            self._backend = "tfidf-char-fallback"
            self._load_ms = round((time.perf_counter() - t0) * 1000, 2)
            self._loaded = True

    def status(self) -> dict[str, Any]:
        return {
            "loaded": self._loaded,
            "backend": self._backend,
            "model_name": MODEL_NAME,
            "load_ms": self._load_ms,
        }

    def match_intent(self, query: str, threshold: float = 0.25) -> tuple[str | None, float]:
        self._ensure_loaded()
        q = (query or "").strip()
        if not q:
            return None, 0.0
        if self._st_model is not None and self._st_embs is not None:
            q_emb = self._st_model.encode([q], normalize_embeddings=True)
            sims = (q_emb @ self._st_embs.T)[0]
        else:
            q_vec = self._tfidf.transform([q])
            sims = cosine_similarity(q_vec, self._tfidf_matrix)[0]
        best_idx = int(np.argmax(sims))
        best_score = float(sims[best_idx])
        if best_score < threshold:
            return None, best_score
        return INTENT_EXAMPLES[best_idx][1], best_score


semantic_engine = _SemanticEngine()
