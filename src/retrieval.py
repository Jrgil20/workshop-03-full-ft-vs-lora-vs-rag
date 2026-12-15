"""Chunking, embeddings, vector index and retrieval helpers for EXP-03 RAG."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from exp03_common import (
    WORKSPACE_ROOT,
    load_tokenizer_robust,
    normalize_text,
    read_json,
    read_jsonl,
    resolve_model_ref,
    write_json,
    write_jsonl,
)
from exp03_domain import COMPONENT_IDS, DIRECTIVE_CODES, ERROR_CODES


# ---------------------------------------------------------------------------
# Token spans / chunking
# ---------------------------------------------------------------------------

def get_token_spans(text: str, tokenizer=None) -> Tuple[List[Tuple[int, int]], str]:
    if tokenizer is not None:
        try:
            enc = tokenizer(
                text,
                add_special_tokens=False,
                return_offsets_mapping=True,
                truncation=False,
            )
            spans = [(int(s), int(e)) for s, e in enc["offset_mapping"] if int(e) > int(s)]
            if spans:
                return spans, "hf_tokenizer"
        except Exception:
            pass
    spans = [
        (m.start(), m.end())
        for m in re.finditer(r"\w+|[^\w\s]", text, flags=re.UNICODE)
    ]
    return spans, "regex_approx"


def extract_anchors(text: str) -> List[str]:
    found: List[str] = []
    patterns = [
        r"ERR-AETH-\d{4}",
        r"PROTO-AV-\d{2}",
        r"MIT-\d{4}-[A-Z]",
        r"[A-Z]{2,5}\d-[A-Z]{2,3}-ARR-\d{2}",
        r"[A-Z]{4}\d-[A-Z]{2}",
        r"KRYO\d-ARR-\d{2}",
        r"THT\d-BC",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text):
            if m.group(0) not in found:
                found.append(m.group(0))
    return found


def chunk_manual(
    text: str,
    chunk_tokens: int = 300,
    overlap: int = 50,
    tokenizer=None,
) -> List[Dict[str, Any]]:
    """Section-aware chunking: every markdown section stays intact when <= chunk_tokens.

    Large sections are split with a sliding window (chunk_tokens, overlap) and small
    sections prepend up to `overlap` tokens from the previous chunk tail when the
    combined chunk stays within chunk_tokens. Chunks never exceed chunk_tokens.
    """
    stride = max(1, chunk_tokens - overlap)
    spans, counter = get_token_spans(text, tokenizer=tokenizer)
    if not spans:
        return []
    # Markdown sections at #, ##, ### headings (preamble included as its own section)
    matches = list(re.finditer(r"(?m)^#{1,3} ", text))
    bounds: List[Tuple[int, int]] = []
    if matches:
        if matches[0].start() > 0:
            bounds.append((0, matches[0].start()))
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            bounds.append((m.start(), end))
    else:
        bounds = [(0, len(text))]

    headings: List[Tuple[int, str]] = []
    for line_match in re.finditer(r"(?m)^#{1,3} .+$", text):
        headings.append((line_match.start(), line_match.group(0).lstrip("# ").strip()))

    chunks: List[Dict[str, Any]] = []
    global_tok_offset = 0
    prev_tail_spans: List[Tuple[int, int]] = []  # char spans of last <= overlap tokens of previous chunk

    def add_chunk(c_start: int, c_end: int, tok_start: int, tok_end: int, section_heading: str) -> Dict[str, Any]:
        chunk_text = text[c_start:c_end]
        local_spans, _ = get_token_spans(chunk_text, tokenizer=tokenizer)
        n_tok = len(local_spans)
        chunk_headings = []
        for h_start, h_text in headings:
            if c_start <= h_start < c_end or h_text in chunk_text:
                chunk_headings.append(h_text)
        if section_heading and section_heading not in chunk_headings:
            chunk_headings.insert(0, section_heading)
        rec = {
            "id": f"chunk_{len(chunks)+1:04d}",
            "text": chunk_text,
            "token_start": tok_start,
            "token_end": tok_end,
            "n_tokens": n_tok,
            "char_start": c_start,
            "char_end": c_end,
            "headings": chunk_headings[:5],
            "anchors": extract_anchors(chunk_text),
            "token_counter": counter,
        }
        chunks.append(rec)
        return rec

    for sec_start, sec_end in bounds:
        section_text = text[sec_start:sec_end]
        if not section_text.strip():
            continue
        sec_spans_local, _ = get_token_spans(section_text, tokenizer=tokenizer)
        if not sec_spans_local:
            continue
        n = len(sec_spans_local)
        sec_spans = [(sec_start + s, sec_start + e) for s, e in sec_spans_local]
        heading = section_text.strip().splitlines()[0].lstrip("# ").strip() if section_text.strip() else ""
        if n <= chunk_tokens:
            prepend = prev_tail_spans if (len(prev_tail_spans) + n <= chunk_tokens) else []
            if prepend:
                c_start = prepend[0][0]
                c_end = sec_end
                tok_start = max(0, global_tok_offset - len(prepend))
                tok_end = global_tok_offset + n
            else:
                c_start = sec_spans[0][0]
                c_end = sec_spans[-1][1]
                tok_start = global_tok_offset
                tok_end = global_tok_offset + n
            rec = add_chunk(c_start, c_end, tok_start, tok_end, heading)
            # compute tail char spans of this chunk (last <= overlap tokens)
            chunk_spans, _ = get_token_spans(rec["text"], tokenizer=tokenizer)
            tail = chunk_spans[-overlap:] if overlap > 0 else []
            prev_tail_spans = [(rec["char_start"] + s, rec["char_start"] + e) for s, e in tail]
            global_tok_offset += n
        else:
            start = 0
            while start < n:
                end = min(start + chunk_tokens, n)
                c_start = sec_spans[start][0]
                c_end = sec_spans[end - 1][1]
                rec = add_chunk(c_start, c_end, global_tok_offset + start, global_tok_offset + end, heading)
                chunk_spans, _ = get_token_spans(rec["text"], tokenizer=tokenizer)
                tail = chunk_spans[-overlap:] if overlap > 0 else []
                prev_tail_spans = [(rec["char_start"] + s, rec["char_start"] + e) for s, e in tail]
                if end >= n:
                    break
                start += stride
            global_tok_offset += n
    return chunks


# ---------------------------------------------------------------------------
# TF-IDF numpy fallback embedder (offline, deterministic)
# ---------------------------------------------------------------------------

class TfidfEmbedder:
    def __init__(self):
        self.vocab: Dict[str, int] = {}
        self.idf: Optional[np.ndarray] = None
        self.dim = 0

    @staticmethod
    def _features(text: str) -> List[str]:
        norm = normalize_text(text)
        words = re.findall(r"[a-z0-9]+", norm)
        feats: List[str] = []
        for w in words:
            feats.append("w:" + w)
            feats.append("w:" + w)  # modest unigram boost
        for a, b in zip(words, words[1:]):
            feats.append("b:" + a + "_" + b)
        joined = " ".join(words)
        for i in range(len(joined) - 3):
            g = joined[i : i + 4]
            if " " not in g:
                feats.append("c:" + g)
        return feats

    def fit(self, texts: List[str]) -> "TfidfEmbedder":
        df: Counter = Counter()
        doc_feats: List[Counter] = []
        for text in texts:
            c = Counter(self._features(text))
            doc_feats.append(c)
            for f in c:
                df[f] += 1
        # Keep features appearing at least once; vocabulary for ~40 chunks is small.
        self.vocab = {f: i for i, f in enumerate(sorted(df.keys()))}
        self.dim = len(self.vocab)
        n_docs = len(texts)
        idf = np.zeros(self.dim, dtype=np.float32)
        for f, idx in self.vocab.items():
            idf[idx] = math.log((1.0 + n_docs) / (1.0 + df[f])) + 1.0
        self.idf = idf
        return self

    def encode(self, texts: List[str]) -> np.ndarray:
        assert self.idf is not None
        mat = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            counts = Counter(self._features(text))
            for f, cnt in counts.items():
                idx = self.vocab.get(f)
                if idx is not None:
                    mat[row, idx] = (1.0 + math.log(cnt)) * self.idf[idx]
            norm = np.linalg.norm(mat[row])
            if norm > 0:
                mat[row] /= norm
        return mat

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        state = {"vocab": self.vocab, "idf": self.idf.tolist() if self.idf is not None else []}
        write_json(directory / "tfidf_state.json", state)

    @classmethod
    def load(cls, directory: Path) -> "TfidfEmbedder":
        state = read_json(Path(directory) / "tfidf_state.json")
        emb = cls()
        emb.vocab = {k: int(v) for k, v in state["vocab"].items()}
        emb.idf = np.asarray(state["idf"], dtype=np.float32)
        emb.dim = len(emb.vocab)
        return emb


class TransformersEmbedder:
    """Mean-pooled e5-style dense embedder using transformers AutoModel + AutoTokenizer."""

    def __init__(self, model_id: str, local_files_only: bool = True):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.model_id = model_id
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_id, local_files_only=local_files_only
        )
        self.model = AutoModel.from_pretrained(
            model_id, local_files_only=local_files_only
        )
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)
        self.model.eval()
        self.dim = int(self.model.config.hidden_size)

    def encode_queries(self, texts: List[str]) -> np.ndarray:
        return self._encode(["query: " + t for t in texts])

    def encode_passages(self, texts: List[str]) -> np.ndarray:
        return self._encode(["passage: " + t for t in texts])

    def _encode(self, texts: List[str], batch_size: int = 16) -> np.ndarray:
        torch = self.torch
        outputs: List[np.ndarray] = []
        with torch.inference_mode():
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                enc = self.tokenizer(
                    batch,
                    padding=True,
                    truncation=True,
                    max_length=512,
                    return_tensors="pt",
                )
                enc = {k: v.to(self.device) for k, v in enc.items()}
                out = self.model(**enc)
                last = out.last_hidden_state
                mask = enc["attention_mask"].unsqueeze(-1).to(last.dtype)
                summed = (last * mask).sum(dim=1)
                counts = mask.sum(dim=1).clamp(min=1.0)
                mean = summed / counts
                mean = torch.nn.functional.normalize(mean, p=2, dim=1)
                outputs.append(mean.cpu().float().numpy())
        return np.vstack(outputs).astype(np.float32) if outputs else np.zeros((0, self.dim), dtype=np.float32)


# ---------------------------------------------------------------------------
# Optional llama-server reranker (127.0.0.1:8103 only)
# ---------------------------------------------------------------------------

def rerank_via_llama_server(
    query: str,
    documents: List[str],
    host: str = "127.0.0.1",
    port: int = 8103,
    timeout_s: float = 3.0,
) -> Optional[List[int]]:
    if host != "127.0.0.1" or port != 8103:
        raise ValueError("EXP-03 only authorizes reranker on 127.0.0.1:8103")
    payload = json.dumps({
        "model": "bge-reranker",
        "query": query,
        "documents": documents,
    }).encode("utf-8")
    for endpoint in ("/v1/rerank", "/rerank"):
        req = urllib.request.Request(
            f"http://{host}:{port}{endpoint}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results") or data.get("data") or []
            if not results:
                continue
            scored = []
            for item in results:
                idx = item.get("index")
                score = item.get("relevance_score", item.get("score", 0.0))
                if idx is not None:
                    scored.append((int(idx), float(score)))
            if scored:
                scored.sort(key=lambda x: x[1], reverse=True)
                return [idx for idx, _ in scored]
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# Build index + recall check
# ---------------------------------------------------------------------------

def _load_tokenizer_optional(cfg: Dict[str, Any], override_model: Optional[str] = None):
    ref = resolve_model_ref(cfg, override=override_model)
    try:
        return load_tokenizer_robust(
            cfg, ref, local_files_only=bool(cfg["model"].get("local_files_only", True))
        )
    except Exception:
        return None


def build_rag_index(
    cfg: Dict[str, Any],
    embedding_backend: str = "auto",
    dry_run: bool = False,
    model_override: Optional[str] = None,
) -> Dict[str, Any]:
    corpus_path = WORKSPACE_ROOT / cfg["rag"]["corpus_path"]
    index_dir = WORKSPACE_ROOT / cfg["rag"]["index_dir"]
    index_dir.mkdir(parents=True, exist_ok=True)
    text = corpus_path.read_text(encoding="utf-8")
    tokenizer = _load_tokenizer_optional(cfg, override_model=model_override)
    counter_name = "hf_tokenizer" if tokenizer is not None else "regex_approx"
    chunks = chunk_manual(
        text,
        chunk_tokens=int(cfg["rag"]["chunk_tokens"]),
        overlap=int(cfg["rag"]["chunk_overlap"]),
        tokenizer=tokenizer,
    )
    if tokenizer is not None:
        counter_name = chunks[0]["token_counter"] if chunks else counter_name
    write_jsonl(index_dir / "chunks.jsonl", chunks)

    backend_actual = embedding_backend
    embedder = None
    embedder_meta: Dict[str, Any] = {}
    chunk_texts = [c["text"] for c in chunks]
    if embedding_backend in ("auto", "transformers"):
        try:
            emb_model_id = cfg["rag"]["embedder"]
            emb = TransformersEmbedder(emb_model_id, local_files_only=True)
            embeddings = emb.encode_passages(chunk_texts)
            if embeddings.shape[0] != len(chunks):
                raise RuntimeError("embedding count mismatch")
            backend_actual = "transformers"
            embedder = emb
            embedder_meta = {"embedder_model": emb_model_id, "pooling": "mean", "normalized": True}
            del emb  # weights are no longer needed after encoding chunks
        except Exception as exc:  # noqa: BLE001
            if embedding_backend == "transformers":
                raise
            print(f"[rag] transformers embedder unavailable ({type(exc).__name__}: {exc}); falling back to tfidf")
            backend_actual = "tfidf"
    if backend_actual == "tfidf":
        tfidf = TfidfEmbedder().fit(chunk_texts)
        embeddings = tfidf.encode(chunk_texts)
        tfidf.save(index_dir)
        embedder = tfidf
        embedder_meta = {"embedder_model": "tfidf_numpy_fallback", "normalized": True}
    elif backend_actual != "transformers":
        raise ValueError(f"Unknown embedding backend: {embedding_backend}")

    embeddings = np.asarray(embeddings, dtype=np.float32)
    np.save(index_dir / "embeddings.npy", embeddings)

    index_type = "numpy_exact_ip"
    index_file = "numpy_index.npy"
    try:
        import faiss  # type: ignore

        index = faiss.IndexFlatIP(int(embeddings.shape[1]))
        index.add(embeddings)
        faiss.write_index(index, str(index_dir / "faiss.index"))
        index_type = "faiss_flat_ip"
        index_file = "faiss.index"
    except Exception:
        index_type = "numpy_exact_ip"
        np.save(index_dir / "numpy_index.npy", embeddings)

    meta = {
        "corpus_path": cfg["rag"]["corpus_path"],
        "corpus_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "corpus_words": len(text.split()),
        "chunk_tokens": int(cfg["rag"]["chunk_tokens"]),
        "chunk_overlap": int(cfg["rag"]["chunk_overlap"]),
        "token_counter": counter_name,
        "n_chunks": len(chunks),
        "max_chunk_tokens": max(c["n_tokens"] for c in chunks) if chunks else 0,
        "embedding_backend": backend_actual,
        "embedding_dim": int(embeddings.shape[1]),
        "index_type": index_type,
        "index_file": index_file,
        "dense_metric": "inner_product_on_l2_normalized_vectors",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "dry_run_cpu_build": bool(dry_run),
        **embedder_meta,
    }
    write_json(index_dir / "index_meta.json", meta)

    # Recall check against eval_axis_a gold anchors
    recall_report = evaluate_rag_recall(cfg, meta, chunks, embeddings, embedder, tokenizer)
    recall_report["embedding_backend"] = backend_actual
    recall_report["index_type"] = index_type
    recall_report["dry_run_cpu_build"] = bool(dry_run)
    recall_report["n_chunks"] = len(chunks)
    recall_report["token_counter"] = counter_name
    results_path = WORKSPACE_ROOT / "results" / "rag_recall_report.json"
    write_json(results_path, recall_report)
    if dry_run:
        dry_dir = WORKSPACE_ROOT / "results" / "dry_run"
        dry_dir.mkdir(parents=True, exist_ok=True)
        write_json(dry_dir / "rag_recall_report.json", recall_report)
    return {"meta": meta, "recall": recall_report}


def evaluate_rag_recall(
    cfg: Dict[str, Any],
    meta: Dict[str, Any],
    chunks: List[Dict[str, Any]],
    embeddings: np.ndarray,
    embedder,
    tokenizer=None,
) -> Dict[str, Any]:
    eval_a = read_jsonl(WORKSPACE_ROOT / cfg["paths"]["splits_dir"] / "eval_axis_a.jsonl")
    k = int(cfg["rag"].get("top_k", 3))
    backend = meta["embedding_backend"]

    def encode_queries(texts: List[str]) -> np.ndarray:
        if backend == "tfidf":
            return embedder.encode(texts)
        return embedder.encode_queries(texts)

    queries = [r["prompt"] for r in eval_a]
    qmat = encode_queries(queries)
    hits = 0
    details = []
    missing_gold: List[str] = []
    for rec, qvec in zip(eval_a, qmat):
        anchor = rec.get("source_anchor", "")
        gold_ids = [c["id"] for c in chunks if anchor and anchor in c["text"]]
        if not gold_ids:
            missing_gold.append(f"{rec['id']}:{anchor}")
            details.append({"id": rec["id"], "anchor": anchor, "hit": False, "gold_ids": []})
            continue
        if meta.get("index_type") == "faiss_flat_ip":
            import faiss  # type: ignore

            index = faiss.read_index(str(WORKSPACE_ROOT / cfg["rag"]["index_dir"] / "faiss.index"))
            _, idxs = index.search(qvec.reshape(1, -1).astype(np.float32), k)
            ranked = [int(i) for i in idxs[0]]
        else:
            scores = embeddings @ qvec.reshape(-1)
            ranked = list(np.argsort(-scores)[:k])
        top_ids = [chunks[i]["id"] for i in ranked if 0 <= i < len(chunks)]
        hit = any(cid in gold_ids for cid in top_ids)
        hits += int(hit)
        details.append({
            "id": rec["id"],
            "anchor": anchor,
            "hit": hit,
            "gold_ids": gold_ids,
            "top_ids": top_ids,
        })
    recall = 100.0 * hits / max(1, len(eval_a))
    return {
        "evaluation_set": "eval_axis_a.jsonl",
        "n_queries": len(eval_a),
        "top_k": k,
        "hits_at_k": hits,
        "recall_at_k_pct": round(recall, 4),
        "threshold_pct": 95.0,
        "passed": recall >= 95.0 and not missing_gold,
        "missing_gold_anchors": missing_gold,
        "per_query": details,
    }


# ---------------------------------------------------------------------------
# Runtime retrieval engine
# ---------------------------------------------------------------------------

class RetrievalEngine:
    def __init__(
        self,
        cfg: Dict[str, Any],
        embedding_backend: Optional[str] = None,
        rerank: Optional[bool] = None,
        allow_large_embedder: bool = True,
    ):
        self.cfg = cfg
        self.index_dir = WORKSPACE_ROOT / cfg["rag"]["index_dir"]
        self.meta = read_json(self.index_dir / "index_meta.json")
        self.chunks = read_jsonl(self.index_dir / "chunks.jsonl")
        self.backend = self.meta["embedding_backend"]
        if embedding_backend and embedding_backend != "auto" and embedding_backend != self.backend:
            raise ValueError(
                f"Index backend is {self.backend}, requested runtime backend {embedding_backend}"
            )
        self.embeddings = np.load(self.index_dir / "embeddings.npy")
        self.faiss_index = None
        if self.meta.get("index_type") == "faiss_flat_ip":
            try:
                import faiss  # type: ignore

                self.faiss_index = faiss.read_index(str(self.index_dir / "faiss.index"))
            except Exception:
                self.faiss_index = None
        self.embedder = None
        if self.backend == "tfidf":
            self.embedder = TfidfEmbedder.load(self.index_dir)
        elif self.backend == "transformers":
            if not allow_large_embedder:
                # CPU dry-run without the dense embedder: use deterministic lexical fallback
                raise RuntimeError("transformers embedder requested on dry-run")
            self.embedder = TransformersEmbedder(
                self.meta["embedder_model"], local_files_only=True
            )
        self.top_k = int(cfg["rag"]["top_k"])
        self.top_k_retrieve = int(cfg["rag"].get("top_k_retrieve", max(self.top_k, 6)))
        if rerank is None:
            rerank = bool(cfg["rag"].get("reranker", {}).get("enabled", False))
        self.rerank = bool(rerank)
        self.reranker_cfg = cfg["rag"].get("reranker", {})

    def _encode_query(self, query: str) -> np.ndarray:
        if self.backend == "tfidf":
            return self.embedder.encode([query])[0]
        return self.embedder.encode_queries([query])[0]

    def retrieve_dense(self, query: str, k: int) -> List[Dict[str, Any]]:
        qvec = self._encode_query(query)
        if self.faiss_index is not None:
            _, idxs = self.faiss_index.search(qvec.reshape(1, -1), k)
            ranked = [int(i) for i in idxs[0] if 0 <= int(i) < len(self.chunks)]
            scores = [float(np.dot(self.embeddings[i], qvec)) for i in ranked]
        else:
            scores_all = self.embeddings @ qvec
            ranked = list(np.argsort(-scores_all)[:k])
            scores = [float(scores_all[i]) for i in ranked]
        out = []
        for rank, (idx, score) in enumerate(zip(ranked, scores), 1):
            item = dict(self.chunks[idx])
            item["dense_rank"] = rank
            item["dense_score"] = score
            item["score"] = score
            out.append(item)
        return out

    def retrieve(self, query: str, k: Optional[int] = None, retrieve_k: Optional[int] = None) -> List[Dict[str, Any]]:
        top_k = k or self.top_k
        ret_k = retrieve_k or max(top_k, self.top_k_retrieve)
        candidates = self.retrieve_dense(query, ret_k)
        reranked = False
        if self.rerank and len(candidates) > 1:
            rc = self.reranker_cfg
            order = rerank_via_llama_server(
                query,
                [c["text"] for c in candidates],
                host=rc.get("host", "127.0.0.1"),
                port=int(rc.get("port", 8103)),
                timeout_s=float(rc.get("timeout_s", 3.0)),
            )
            if order:
                reordered = []
                for new_rank, idx in enumerate(order, 1):
                    if 0 <= idx < len(candidates):
                        item = dict(candidates[idx])
                        item["rerank_rank"] = new_rank
                        reordered.append(item)
                # append any missing candidates
                seen = {id(c) for c in reordered}
                for c in candidates:
                    if id(c) not in seen:
                        reordered.append(c)
                candidates = reordered
                reranked = True
        selected = candidates[:top_k]
        for i, item in enumerate(selected, 1):
            item["final_rank"] = i
            item["reranked"] = reranked
        return selected

    @staticmethod
    def format_context(chunks: List[Dict[str, Any]]) -> str:
        blocks = []
        for i, c in enumerate(chunks, 1):
            anchors = ", ".join(c.get("anchors", [])[:4])
            head = f"[Fragmento {i} | {c['id']}" + (f" | {anchors}" if anchors else "") + "]"
            blocks.append(f"{head}\n{c['text']}")
        return "\n\n---\n\n".join(blocks)
