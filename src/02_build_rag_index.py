#!/usr/bin/env python3
"""Chunk Aetheris-V manual, build dense retrieval index, and check top-k recall."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import load_config, seed_everything  # noqa: E402
from retrieval import build_rag_index  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--embedding-backend", choices=["auto", "transformers", "tfidf"], default=None,
                        help="Override rag.embedding_backend from config")
    parser.add_argument("--dry-run", action="store_true", help="CPU cold-staging dry-run (mark report)")
    parser.add_argument("--model-path", default=None, help="Tokenizer resolution override / local model dir")
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed_everything(int(cfg["seed"]))
    backend = args.embedding_backend or cfg["rag"].get("embedding_backend", "auto")
    result = build_rag_index(cfg, embedding_backend=backend, dry_run=args.dry_run, model_override=args.model_path)
    meta = result["meta"]
    recall = result["recall"]
    summary = {
        "n_chunks": meta["n_chunks"],
        "embedding_backend": meta["embedding_backend"],
        "index_type": meta["index_type"],
        "chunk_tokens": meta["chunk_tokens"],
        "chunk_overlap": meta["chunk_overlap"],
        "token_counter": meta["token_counter"],
        "recall_at_k_pct": recall["recall_at_k_pct"],
        "hits_at_k": recall["hits_at_k"],
        "n_queries": recall["n_queries"],
        "top_k": recall["top_k"],
        "passed": recall["passed"],
        "missing_gold_anchors": recall["missing_gold_anchors"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if recall["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
