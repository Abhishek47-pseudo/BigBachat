"""
BigBachat Energy Intelligence Platform
Phase 5: Knowledge Base Indexing & FAISS Vector Store Builder
----------------------------------------------------------------
Chunks official energy regulatory documentation (SERC, NLDC, CEA, POSOCO, BIS),
generates dense 384-dimensional embeddings via SentenceTransformers ('all-MiniLM-L6-v2'),
and builds a persistent FAISS cosine-similarity index for RAG.
"""

import os
import sys
import time

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# Add backend directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from services.document_ingestion import load_all_knowledge_base_chunks
from services.vector_store import VectorStoreService, INDEX_PATH, CHUNKS_PATH


def main():
    print("=" * 70)
    print("[*] BigBachat Energy Intelligence: Phase 5 Vector Store Builder")
    print("=" * 70)

    kb_dir = os.path.join(os.path.dirname(__file__), "knowledge_base")
    if not os.path.exists(kb_dir):
        print(f"[ERROR] Knowledge base directory not found at: {kb_dir}")
        return

    # 1. Ingest & Chunk Documents
    print(f"\n[Step 1/3] Ingesting documents from: {kb_dir}")
    start_time = time.time()
    chunks = load_all_knowledge_base_chunks(kb_dir)
    print(f" -> Extracted {len(chunks)} semantic chunks across regulatory files.")

    # Group by parent document
    docs_summary = {}
    for c in chunks:
        doc_id = c.get("parent_doc_id", "unknown")
        if doc_id not in docs_summary:
            docs_summary[doc_id] = {
                "title": c.get("title", ""),
                "chunks": 0,
                "sections": set(),
            }
        docs_summary[doc_id]["chunks"] += 1
        docs_summary[doc_id]["sections"].add(c.get("section", ""))

    print("\nCurated Regulatory Document Inventory:")
    for doc_id, info in docs_summary.items():
        print(f" - [{doc_id}] {info['title'][:50]}: {info['chunks']} chunks ({len(info['sections'])} sections)")

    # 2. Build FAISS Vector Index
    print(f"\n[Step 2/3] Embedding chunks & compiling FAISS index (all-MiniLM-L6-v2, dim=384)...")
    vector_service = VectorStoreService.get_instance()
    stats = vector_service.build_and_save_index(chunks)

    index_time = round(time.time() - start_time, 2)
    index_size_kb = os.path.getsize(INDEX_PATH) / 1024
    chunks_size_kb = os.path.getsize(CHUNKS_PATH) / 1024

    print(f" -> Indexing completed in {index_time}s.")
    print(f" -> FAISS Index size: {index_size_kb:.1f} KB at {INDEX_PATH}")
    print(f" -> Chunks Metadata size: {chunks_size_kb:.1f} KB at {CHUNKS_PATH}")

    # 3. Validation & Semantic Retrieval Benchmark Queries
    print(f"\n[Step 3/3] Validating Semantic Cosine Similarity Retrieval:")
    test_queries = [
        "What happens during rapid evening solar duck curve ramp?",
        "When do peaker units ramp at Western Substation?",
        "What are the penalties for low power factor or reactive power?",
        "Why was there an unexpected industrial load spike at 14:00 yesterday?",
        "What constitutes meter tampering or phase bypass under CEA code?",
    ]

    for q in test_queries:
        print(f"\nQuery: \"{q}\"")
        results = vector_service.search(q, limit=2)
        for rank, res in enumerate(results, 1):
            print(f"  [{rank}] Score: {res['score']:.4f} (Sim: {res['similarity']:.4f}) | "
                  f"[{res['parent_doc_id']}] {res['title'][:35]} | {res['section']}")
            print(f"      Snippet: \"{res['excerpt'][:120]}...\"")

    print("\n" + "=" * 70)
    print("✅ Phase 5 Vector Database indexing successfully complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()
