import os
import json
import numpy as np
from typing import List, Dict, Any, Optional

try:
    import faiss
    from sentence_transformers import SentenceTransformer
    VECTOR_DEPS_AVAILABLE = True
except ImportError:
    VECTOR_DEPS_AVAILABLE = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "..", "models")
INDEX_PATH = os.path.join(MODELS_DIR, "rag_faiss.index")
CHUNKS_PATH = os.path.join(MODELS_DIR, "rag_chunks.json")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIM = 384


class VectorStoreService:
    """
    Phase 5 Core Deliverable:
    Dense Vector Database Service powered by FAISS and Sentence-Transformers (all-MiniLM-L6-v2).
    Provides sub-millisecond semantic retrieval with cosine similarity and hybrid lexical scoring.
    """

    _instance = None

    def __init__(self):
        self.model: Optional[SentenceTransformer] = None
        self.index: Optional[faiss.Index] = None
        self.chunks: List[Dict[str, Any]] = []
        self.is_ready = False
        self._initialize()

    @classmethod
    def get_instance(cls) -> "VectorStoreService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _initialize(self):
        """Load embedding model, FAISS index, and chunks metadata."""
        if not VECTOR_DEPS_AVAILABLE:
            print("[VectorStore] Warning: faiss or sentence_transformers not installed.")
            return

        try:
            # 1. Load chunks metadata
            if os.path.exists(CHUNKS_PATH):
                with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
                    self.chunks = json.load(f)
                print(f"[VectorStore] Loaded {len(self.chunks)} chunks from {CHUNKS_PATH}")
            else:
                print(f"[VectorStore] Notice: Chunks file not found at {CHUNKS_PATH}")

            # 2. Load FAISS Index
            if os.path.exists(INDEX_PATH):
                self.index = faiss.read_index(INDEX_PATH)
                print(f"[VectorStore] Loaded FAISS index from {INDEX_PATH} (total vectors: {self.index.ntotal})")
            else:
                print(f"[VectorStore] Notice: FAISS index file not found at {INDEX_PATH}")

            # 3. Load Embedding Model
            self.model = SentenceTransformer(EMBEDDING_MODEL_NAME)
            print(f"[VectorStore] SentenceTransformer '{EMBEDDING_MODEL_NAME}' initialized.")

            if self.index is not None and len(self.chunks) == self.index.ntotal:
                self.is_ready = True
        except Exception as e:
            print(f"[VectorStore] Initialization error: {e}")

    def build_and_save_index(self, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Embed all chunks, build FAISS IndexFlatIP (cosine similarity), and save to disk.
        """
        if not VECTOR_DEPS_AVAILABLE:
            raise RuntimeError("faiss or sentence_transformers not available for indexing.")

        if self.model is None:
            self.model = SentenceTransformer(EMBEDDING_MODEL_NAME)

        os.makedirs(MODELS_DIR, exist_ok=True)
        print(f"[VectorStore] Encoding {len(chunks)} chunks using {EMBEDDING_MODEL_NAME}...")

        # Prepare text representation for rich semantic representation
        texts_to_embed = [
            f"{c.get('title', '')} | {c.get('section', '')}: {c.get('text', '')}"
            for c in chunks
        ]

        embeddings = self.model.encode(
            texts_to_embed,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
        ).astype("float32")

        # L2-normalize vectors so Inner Product equals Cosine Similarity
        faiss.normalize_L2(embeddings)

        # Create FAISS IndexFlatIP
        index = faiss.IndexFlatIP(EMBEDDING_DIM)
        index.add(embeddings)

        # Persist index and chunks metadata
        faiss.write_index(index, INDEX_PATH)
        with open(CHUNKS_PATH, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2)

        self.index = index
        self.chunks = chunks
        self.is_ready = True

        stats = {
            "total_chunks": len(chunks),
            "vector_dimension": EMBEDDING_DIM,
            "index_type": "faiss.IndexFlatIP",
            "model": EMBEDDING_MODEL_NAME,
            "index_path": INDEX_PATH,
            "chunks_path": CHUNKS_PATH,
        }
        print(f"[VectorStore] Index successfully built and saved: {stats}")
        return stats

    def search(
        self,
        query: str,
        limit: int = 3,
        hybrid_alpha: float = 0.75,  # 0.75 dense semantic, 0.25 lexical boost
    ) -> List[Dict[str, Any]]:
        """
        Dense semantic search with cosine similarity and hybrid keyword boosting.
        Returns top relevant document chunks with similarity scores.
        """
        if not query.strip():
            return []

        # Fallback if vector store is not ready
        if not self.is_ready or self.index is None or self.model is None:
            return self._fallback_keyword_search(query, limit)

        # 1. Encode and normalize query vector
        query_vec = self.model.encode([query], convert_to_numpy=True).astype("float32")
        faiss.normalize_L2(query_vec)

        # 2. Search top candidates in FAISS
        k_search = min(len(self.chunks), max(limit * 4, 10))
        similarities, indices = self.index.search(query_vec, k_search)

        sim_scores = similarities[0]
        match_indices = indices[0]

        query_terms = set(query.lower().split())

        ranked_results = []
        seen_sections = set()

        for sim, idx in zip(sim_scores, match_indices):
            if idx < 0 or idx >= len(self.chunks):
                continue

            chunk = self.chunks[idx].copy()
            base_score = float(sim)

            # Lexical keyword bonus for exact technical tokens (ToD, BESS, 230V, duck curve, etc.)
            lexical_bonus = 0.0
            chunk_text_lower = f"{chunk.get('title', '')} {chunk.get('section', '')} {chunk.get('text', '')}".lower()
            for term in query_terms:
                if len(term) >= 3 and term in chunk_text_lower:
                    lexical_bonus += 0.05

            combined_score = (hybrid_alpha * base_score) + ((1.0 - hybrid_alpha) * min(0.3, lexical_bonus))
            chunk["similarity"] = round(base_score, 4)
            chunk["score"] = round(combined_score, 4)

            # De-duplicate near-identical sections from the same document
            sec_key = f"{chunk.get('parent_doc_id')}-{chunk.get('section')}"
            if sec_key in seen_sections:
                continue
            seen_sections.add(sec_key)

            ranked_results.append(chunk)

        ranked_results.sort(key=lambda x: x["score"], reverse=True)
        return ranked_results[:limit]

    def _fallback_keyword_search(self, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Graceful fallback if dense vector engine is unavailable."""
        q_lower = query.lower()
        scored = []
        for chunk in self.chunks:
            score = 0.0
            text_lower = f"{chunk.get('title', '')} {chunk.get('section', '')} {chunk.get('text', '')}".lower()
            for word in q_lower.split():
                if len(word) >= 3 and word in text_lower:
                    score += 1.0
            scored.append((score, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, ch in scored[:limit]:
            c = ch.copy()
            c["similarity"] = round(score / 5.0, 3)
            c["score"] = c["similarity"]
            results.append(c)
        return results

    def get_stats(self) -> Dict[str, Any]:
        """Return diagnostic metrics for the vector database."""
        unique_docs = len(set(c.get("parent_doc_id", "") for c in self.chunks))
        return {
            "status": "READY" if self.is_ready else "UNINITIALIZED",
            "engine": "FAISS",
            "index_type": "IndexFlatIP (Cosine Similarity)",
            "embedding_model": EMBEDDING_MODEL_NAME,
            "dimension": EMBEDDING_DIM,
            "total_chunks": len(self.chunks),
            "source_documents": unique_docs,
            "index_file_exists": os.path.exists(INDEX_PATH),
            "chunks_file_exists": os.path.exists(CHUNKS_PATH),
        }
