#!/usr/bin/env python3
"""Generate and audit EXP-03 Aetheris-V corpus, splits and replay data."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import (  # noqa: E402
    WORKSPACE_ROOT as WS,
    approx_token_count,
    build_training_example,
    ensure_dir,
    load_config,
    load_tokenizer,
    load_tokenizer_robust,
    normalize_text,
    read_jsonl,
    resolve_model_ref,
    seed_everything,
    verify_prompt_loss_masking,
    word_tokens,
    write_json,
    write_jsonl,
)
from exp03_domain import (  # noqa: E402
    COMPONENTS,
    DIRECTIVES,
    ERRORS,
)
import aetheris_data as ad  # noqa: E402


REQUIRED_SPLITS = {
    "train_ab.jsonl": 2000,
    "train_replay.jsonl": 300,
    "train_format_only.jsonl": 1200,
    "eval_axis_a.jsonl": 100,
    "eval_axis_b.jsonl": 100,
    "eval_axis_c.jsonl": 50,
}

BANNED_REAL_TERMS = [
    "kubernetes", "docker", "wikipedia", "python", "tensorflow", "pytorch",
    "lambda", "aws", "azure", "gcp", "linux", "windows", "nvidia", "cuda",
    "qwen", "llama", "gpt", "sql", "http", "tcp", "json", "rest api",
    "kubernetes", "supabase", "postgres", "redis", "kafka",
]


def _flatten_messages(rec: Dict[str, Any]) -> List[str]:
    if rec.get("messages"):
        return [m["content"] for m in rec["messages"] if m.get("role") == "assistant"]
    return [rec.get("response", "")]


def _final_response(rec: Dict[str, Any]) -> str:
    if rec.get("messages"):
        for m in reversed(rec["messages"]):
            if m.get("role") == "assistant":
                return m["content"]
    return rec.get("response", "")


def _text_for_dedup(rec: Dict[str, Any], include_response: bool = False) -> str:
    if include_response:
        if rec.get("messages"):
            parts = []
            for m in rec["messages"]:
                if m.get("role") == "user":
                    parts.append(m["content"])
                elif m.get("role") == "assistant":
                    parts.append(m["content"])
            return normalize_text(" ".join(parts))
        return normalize_text((rec.get("prompt", "") + " " + rec.get("response", "")))
    return normalize_text(rec.get("prompt", ""))


def _shingles(text: str, n: int = 3) -> set:
    toks = re.findall(r"[a-z0-9]+", text)
    if len(toks) < n:
        return {" ".join(toks)} if toks else set()
    return {" ".join(toks[i : i + n]) for i in range(len(toks) - n + 1)}


def _jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / (len(a) + len(b) - inter)


def _near_dup_check(
    train_sets: List[Tuple[str, int, set]],
    val_sets: List[Tuple[str, int, set]],
    threshold: float = 0.8,
) -> Dict[str, Any]:
    """MinHashLSH candidate generation + exact shingle Jaccard verification."""
    use_lsh = False
    lsh = None
    minhash_by_val: Dict[Tuple[str, int], Any] = {}
    try:
        from datasketch import MinHash, MinHashLSH

        lsh = MinHashLSH(threshold=threshold, num_perm=128)
        for tag, idx, shset in train_sets:
            m = MinHash(num_perm=128)
            for sh in sorted(shset):
                m.update(sh.encode("utf-8"))
            lsh.insert(f"{tag}:{idx}", m)
        for tag, idx, shset in val_sets:
            m = MinHash(num_perm=128)
            for sh in sorted(shset):
                m.update(sh.encode("utf-8"))
            minhash_by_val[(tag, idx)] = m
        use_lsh = True
    except Exception:
        use_lsh = False

    # inverted index fallback / supplementary candidate search
    inverted: Dict[str, List[int]] = {}
    for pos, (_tag, _idx, shset) in enumerate(train_sets):
        for sh in shset:
            inverted.setdefault(sh, []).append(pos)
    val_by_key = {(t, i): sh for t, i, sh in val_sets}
    train_by_key = {(t, i): sh for t, i, sh in train_sets}

    pairs_ge = []
    max_j = 0.0
    max_pair = None
    checked_pairs = 0
    seen_pairs = set()
    for tag, idx, vsh in val_sets:
        candidates = set()
        if use_lsh:
            for key in lsh.query(minhash_by_val[(tag, idx)]):
                if key.startswith("train_"):
                    ttag, tidx = key.rsplit(":", 1)
                    candidates.add((ttag, int(tidx)))
        # Always add inverted-index candidates sharing rare shingles (cheap safety net)
        for sh in vsh:
            post = inverted.get(sh)
            if post and len(post) <= 64:
                for pos in post:
                    ttag, tidx, _ = train_sets[pos]
                    candidates.add((ttag, tidx))
        for ttag, tidx in candidates:
            pair_key = (ttag, tidx, tag, idx)
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            tsh = train_by_key.get((ttag, tidx))
            if tsh is None:
                continue
            checked_pairs += 1
            j = _jaccard(tsh, vsh)
            if j > max_j:
                max_j = j
                max_pair = {"train": f"{ttag}:{tidx}", "val": f"{tag}:{idx}", "jaccard": round(j, 4)}
            if j >= threshold:
                pairs_ge.append({"train": f"{ttag}:{tidx}", "val": f"{tag}:{idx}", "jaccard": round(j, 4)})
    return {
        "method": "MinHashLSH(128 perm) + inverted shingle index + exact 3-word-shingle Jaccard",
        "lsh_used": use_lsh,
        "threshold": threshold,
        "candidate_pairs_checked": checked_pairs,
        "pairs_ge_threshold": len(pairs_ge),
        "pairs": pairs_ge[:20],
        "max_candidate_jaccard": round(max_j, 4),
        "max_candidate_pair": max_pair,
    }


def audit_data(cfg: Dict[str, Any], tokenizer=None) -> Dict[str, Any]:
    splits_dir = WORKSPACE_ROOT / cfg["paths"]["splits_dir"]
    corpus_path = WORKSPACE_ROOT / cfg["data"]["corpus_path"]
    if not corpus_path.exists():
        raise FileNotFoundError(f"Missing corpus: {corpus_path}")
    manual = corpus_path.read_text(encoding="utf-8")

    splits: Dict[str, List[Dict[str, Any]]] = {}
    counts: Dict[str, Any] = {}
    for fname, expected in REQUIRED_SPLITS.items():
        path = splits_dir / fname
        if not path.exists():
            raise FileNotFoundError(f"Missing split: {path}")
        rows = read_jsonl(path)
        splits[fname] = rows
        counts[fname] = {"rows": len(rows), "expected": expected, "pass": len(rows) == expected}

    train_ab = splits["train_ab.jsonl"]
    train_replay = splits["train_replay.jsonl"]
    train_format = splits["train_format_only.jsonl"]
    eval_a = splits["eval_axis_a.jsonl"]
    eval_b = splits["eval_axis_b.jsonl"]
    eval_c = splits["eval_axis_c.jsonl"]

    counts["train_ab_axis"] = dict(Counter(r.get("axis") for r in train_ab))
    counts["train_format_breakdown"] = {
        "context_grounded": sum(1 for r in train_format if r.get("meta", {}).get("context_grounded")),
        "reused_b": sum(1 for r in train_format if r.get("meta", {}).get("reused_from")),
        "multi_turn": sum(1 for r in train_format if r.get("meta", {}).get("multi_turn")),
    }
    counts["split_counts_pass"] = all(v["pass"] for v in counts.values() if isinstance(v, dict) and "pass" in v)

    # Corpus scope
    comp_ids_found = sorted(set(re.findall(r"\b[A-Z]{2,5}\d-[A-Z]{2,3}\b", manual)))
    err_codes_found = sorted(set(re.findall(r"ERR-AETH-\d{4}", manual)))
    proto_codes_found = sorted(set(re.findall(r"PROTO-AV-\d{2}", manual)))
    mit_codes_found = sorted(set(re.findall(r"MIT-\d{4}-[A-Z]", manual)))
    missing_components = [c["id"] for c in COMPONENTS if c["id"] not in manual]
    missing_errors = [e["code"] for e in ERRORS if e["code"] not in manual]
    missing_mitigations = [
        m.split(":")[0] for e in ERRORS for m in e["mitigations"] if m.split(":")[0] not in manual
    ]
    missing_directives = [d["code"] for d in DIRECTIVES if d["code"] not in manual]
    norm_manual = normalize_text(manual)
    banned_found = [t for t in BANNED_REAL_TERMS if normalize_text(t) in norm_manual]
    corpus_audit = {
        "path": cfg["data"]["corpus_path"],
        "chars": len(manual),
        "words": len(manual.split()),
        "estimated_pages_450w": round(len(manual.split()) / 450.0, 2),
        "components_expected": len(COMPONENTS),
        "components_present": len(comp_ids_found),
        "component_ids_missing": missing_components,
        "error_codes_expected": len(ERRORS),
        "error_codes_distinct_in_manual": len(err_codes_found),
        "error_codes_missing": missing_errors,
        "mitigation_codes_expected": 45,
        "mitigation_codes_distinct_in_manual": len(mit_codes_found),
        "mitigation_codes_missing": missing_mitigations,
        "directives_expected": len(DIRECTIVES),
        "directives_present": len(proto_codes_found),
        "directives_missing": missing_directives,
        "banned_terms_checked": BANNED_REAL_TERMS,
        "banned_terms_found": banned_found,
        "pass": (
            len(missing_components) == 0
            and len(missing_errors) == 0
            and len(missing_mitigations) == 0
            and len(missing_directives) == 0
            and len(banned_found) == 0
            and len(manual.split()) >= 4500
        ),
    }

    # Tokenizer for length / masking measurement (optional fallback)
    tokenizer_used = tokenizer is not None
    def tok_len(text: str) -> int:
        if tokenizer is not None:
            try:
                return len(tokenizer(text, add_special_tokens=False)["input_ids"])
            except Exception:
                pass
        return approx_token_count(text)

    # Gate 1: top-3-word prefix <= 10%
    def gate1(rows: List[Dict[str, Any]], use_all_assistant: bool = False) -> Dict[str, Any]:
        texts: List[str] = []
        for r in rows:
            if use_all_assistant:
                texts.extend(_flatten_messages(r))
            else:
                texts.append(_final_response(r))
        prefixes = []
        for t in texts:
            words = normalize_text(t).split()
            prefixes.append(" ".join(words[:3]) if words else "")
        c = Counter(prefixes)
        top, top_n = c.most_common(1)[0] if c else ("", 0)
        pct = 100.0 * top_n / max(1, len(prefixes))
        return {
            "n_responses": len(prefixes),
            "distinct_prefixes": len(c),
            "top_prefix": top,
            "top_prefix_count": top_n,
            "top3_prefix_pct": round(pct, 4),
            "threshold_pct": 10.0,
            "pass": pct <= 10.0,
        }

    gate1_report = {
        "train_ab": gate1(train_ab),
        "train_ab_all_assistant_turns": gate1(train_ab, use_all_assistant=True),
        "train_replay": gate1(train_replay),
        "train_format_only": gate1(train_format),
        "all_train": gate1(train_ab + train_replay + train_format),
    }
    gate1_report["pass"] = all(v["pass"] for v in gate1_report.values() if isinstance(v, dict))

    # Gate 2: length distribution (20-250 tokens), multi-turn cadence >= 35%, diversity
    def gate2(rows: List[Dict[str, Any]], require_multi_turn: bool = True) -> Dict[str, Any]:
        lens = [tok_len(_final_response(r)) for r in rows]
        all_assistant_lens = []
        for r in rows:
            msgs = [m["content"] for m in (r.get("messages") or []) if m.get("role") == "assistant"]
            all_assistant_lens.append(sum(tok_len(x) for x in msgs) if msgs else tok_len(r.get("response", "")))
        multi = sum(1 for r in rows if r.get("meta", {}).get("multi_turn") or len(r.get("messages") or []) > 2)
        multi_pct = 100.0 * multi / max(1, len(rows))
        in_range = sum(1 for x in lens if 20 <= x <= 250)
        in_range_pct = 100.0 * in_range / max(1, len(lens))
        unique_resp = len({normalize_text(_final_response(r)) for r in rows})
        s_lens = sorted(lens)
        def pct(p: float) -> float:
            if not s_lens:
                return 0.0
            k = min(len(s_lens) - 1, max(0, int(round(p * (len(s_lens) - 1)))))
            return float(s_lens[k])
        return {
            "n": len(rows),
            "tokenizer_used": tokenizer_used,
            "length_tokens": {
                "min": int(min(lens)) if lens else 0,
                "p10": pct(0.10),
                "median": float(median(lens)) if lens else 0.0,
                "mean": round(mean(lens), 2) if lens else 0.0,
                "p90": pct(0.90),
                "max": int(max(lens)) if lens else 0,
                "std": round(pstdev(lens), 2) if len(lens) > 1 else 0.0,
                "target_range": [20, 250],
                "in_range_count": in_range,
                "in_range_pct": round(in_range_pct, 4),
            },
            "multi_turn_count": multi,
            "multi_turn_pct": round(multi_pct, 4),
            "unique_final_responses": unique_resp,
            "unique_final_response_pct": round(100.0 * unique_resp / max(1, len(rows)), 4),
            "multi_turn_required": require_multi_turn,
            "criteria": {
                "min_in_range_pct": 95.0,
                "min_multi_turn_pct": 35.0 if require_multi_turn else None,
                "min_length_std": 10.0,
                "min_unique_response_pct": 20.0,
            },
            "pass": (
                in_range_pct >= 95.0
                and ((not require_multi_turn) or multi_pct >= 35.0)
                and (pstdev(lens) if len(lens) > 1 else 0.0) >= 10.0
                and unique_resp / max(1, len(rows)) >= 0.20
            ),
        }

    gate2_report = {
        "train_ab": gate2(train_ab),
        "train_replay": gate2(train_replay, require_multi_turn=False),
        "train_format_only": gate2(train_format),
        "all_train": gate2(train_ab + train_replay + train_format, require_multi_turn=False),
    }
    # Replay rows are single-turn legitimate general replay; gate multi-turn on train_ab & train_format.
    gate2_report["pass"] = (
        gate2_report["train_ab"]["pass"]
        and gate2_report["train_format_only"]["pass"]
        and gate2_report["all_train"]["length_tokens"]["in_range_pct"] >= 95.0
        and gate2_report["all_train"]["unique_final_response_pct"] >= 20.0
    )

    # Dedup: exact + near-dedup between all train splits and all eval splits
    train_names = [("train_ab", train_ab), ("train_replay", train_replay), ("train_format_only", train_format)]
    val_names = [("eval_axis_a", eval_a), ("eval_axis_b", eval_b), ("eval_axis_c", eval_c)]
    train_rows = [(name, r) for name, rows in train_names for r in rows]
    val_rows = [(name, r) for name, rows in val_names for r in rows]

    prompt_train_set = {_text_for_dedup(r, False): (name, r.get("id")) for name, r in train_rows}
    prompt_val_set = {_text_for_dedup(r, False): (name, r.get("id")) for name, r in val_rows}
    exact_prompt_overlap = sorted(set(prompt_train_set) & set(prompt_val_set))
    full_train_set = {_text_for_dedup(r, True): (name, r.get("id")) for name, r in train_rows}
    full_val_set = {_text_for_dedup(r, True): (name, r.get("id")) for name, r in val_rows}
    exact_full_overlap = sorted(set(full_train_set) & set(full_val_set))

    prompt_train_sets = [(n, i, _shingles(_text_for_dedup(r, False))) for i, (n, r) in enumerate(train_rows)]
    prompt_val_sets = [(n, i, _shingles(_text_for_dedup(r, False))) for i, (n, r) in enumerate(val_rows)]
    near_prompt = _near_dup_check(prompt_train_sets, prompt_val_sets, cfg["data"]["near_dedup_jaccard_threshold"])
    full_train_sets = [(n, i, _shingles(_text_for_dedup(r, True))) for i, (n, r) in enumerate(train_rows)]
    full_val_sets = [(n, i, _shingles(_text_for_dedup(r, True))) for i, (n, r) in enumerate(val_rows)]
    near_full = _near_dup_check(full_train_sets, full_val_sets, cfg["data"]["near_dedup_jaccard_threshold"])
    # Map indices back to ids for readability of worst pair
    def enrich(pair: Optional[Dict[str, Any]], train_rows, val_rows) -> Optional[Dict[str, Any]]:
        if not pair:
            return None
        out = dict(pair)
        try:
            ttag, tidx = pair["train"].rsplit(":", 1)
            vtag, vidx = pair["val"].rsplit(":", 1)
            out["train_id"] = train_rows[int(tidx)][1].get("id")
            out["val_id"] = val_rows[int(vidx)][1].get("id")
        except Exception:
            pass
        return out
    near_prompt["max_candidate_pair"] = enrich(near_prompt.get("max_candidate_pair"), train_rows, val_rows)
    near_full["max_candidate_pair"] = enrich(near_full.get("max_candidate_pair"), train_rows, val_rows)

    dedup_report = {
        "train_vs_val_exact_prompt_duplicates": len(exact_prompt_overlap),
        "train_vs_val_exact_full_duplicates": len(exact_full_overlap),
        "exact_prompt_examples": exact_prompt_overlap[:5],
        "exact_full_examples": exact_full_overlap[:5],
        "near_dup_prompt": near_prompt,
        "near_dup_full_record": near_full,
        "pass": (
            len(exact_prompt_overlap) == 0
            and len(exact_full_overlap) == 0
            and near_prompt["pairs_ge_threshold"] == 0
            and near_full["pairs_ge_threshold"] == 0
        ),
    }

    # Replay provenance
    replay_meta_path = splits_dir / "train_replay_meta.json"
    replay_meta = json.loads(replay_meta_path.read_text(encoding="utf-8")) if replay_meta_path.exists() else {}
    replay_audit = {
        "rows": len(train_replay),
        "source": replay_meta.get("source", "yahma/alpaca-cleaned"),
        "source_url": replay_meta.get("source_url", ad.ALPACA_URL),
        "license": replay_meta.get("license", "cc-by-4.0"),
        "seed": replay_meta.get("seed", 42),
        "disjoint_from_aetheris": not any(
            "aetheris" in json.dumps(r, ensure_ascii=False).lower() for r in train_replay
        ),
        "meta": replay_meta,
    }

    # Prompt loss masking verification (labels=-100 on all prompt tokens) on a deterministic sample
    masking_report: Dict[str, Any] = {"status": "skipped_no_tokenizer", "verified": False}
    if tokenizer is not None:
        sample = []
        for name, rows in train_names:
            sample.extend(rows[:10])
        for name, rows in val_names:
            for r in rows[:5]:
                sample.append({
                    "id": r.get("id"),
                    "messages": [
                        {"role": "user", "content": r.get("prompt", "")},
                        {"role": "assistant", "content": str(r.get("expected", "") or "{}")},
                    ],
                })
        try:
            masking = verify_prompt_loss_masking(
                tokenizer,
                sample,
                max_seq_length=int(cfg["model"]["max_seq_length"]),
                enable_thinking=cfg["model"].get("enable_thinking", False),
            )
            masking["sample_size"] = len(sample)
            masking["status"] = "verified"
            masking_report = masking
        except Exception as exc:  # noqa: BLE001
            masking_report = {
                "status": "failed",
                "verified": False,
                "error": f"{type(exc).__name__}: {exc}",
            }

    # C1 gate (read eval result if it already exists; otherwise pending)
    c1_gate = {
        "status": "pending_c1_eval",
        "axis_a_max_pct": cfg["eval"]["c1_gate_axis_a_max_pct"],
        "axis_c_min_pct": cfg["eval"]["c1_gate_axis_c_min_pct"],
        "note": "C1 hard gate is enforced by 05_eval_suite.py --run c1 on Spark.",
    }
    c1_eval_path = WORKSPACE_ROOT / cfg["paths"]["reports_dir"] / "c1_eval.json"
    if c1_eval_path.exists():
        try:
            c1 = json.loads(c1_eval_path.read_text(encoding="utf-8"))
            c1_gate.update({
                "status": "measured",
                "axis_a_acc_pct": c1.get("axis_a_acc_pct"),
                "axis_c_canary_pct": c1.get("axis_c_canary_pct"),
                "passed": bool(c1.get("c1_gate", {}).get("passed")),
            })
        except Exception:
            pass

    audit = {
        "experiment": cfg["experiment"],
        "generated_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": cfg["seed"],
        "tokenizer_used": tokenizer_used,
        "split_counts": counts,
        "corpus": corpus_audit,
        "gate1_top3_prefix": gate1_report,
        "gate2_diversity_length": gate2_report,
        "dedup_train_intersect_val": dedup_report,
        "replay": replay_audit,
        "loss_masking": masking_report,
        "c1_zero_contamination_gate": c1_gate,
    }
    audit["pass"] = (
        counts["split_counts_pass"]
        and corpus_audit["pass"]
        and gate1_report["pass"]
        and gate2_report["pass"]
        and dedup_report["pass"]
        and masking_report.get("verified", False)
    )
    return audit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--audit-only", action="store_true", help="Do not regenerate splits; only audit existing data")
    parser.add_argument("--regenerate", action="store_true", help="Regenerate splits even if audit-only is not set")
    parser.add_argument("--replay-cache-dir", default=None, help="Directory caching alpaca_data_cleaned.json outside repo")
    parser.add_argument("--no-replay-generate", action="store_true", help="Reuse existing train_replay.jsonl without touching alpaca cache")
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed_everything(int(cfg["seed"]))
    splits_dir = ensure_dir(WORKSPACE_ROOT / cfg["paths"]["splits_dir"])
    corpus_path = WORKSPACE_ROOT / cfg["data"]["corpus_path"]
    corpus_path.parent.mkdir(parents=True, exist_ok=True)

    # Optional tokenizer: real Qwen tokenizer if cached/locally available; otherwise regex fallback
    tokenizer = None
    try:
        ref = resolve_model_ref(cfg)
        tokenizer = load_tokenizer_robust(
            cfg,
            ref,
            local_files_only=bool(cfg["model"].get("local_files_only", True)),
        )
        print(f"[01] tokenizer loaded for: {ref}")
    except Exception as exc:  # noqa: BLE001
        print(f"[01] tokenizer unavailable ({type(exc).__name__}: {exc}); using regex token approximation")

    if not args.audit_only:
        existing = all((splits_dir / f).exists() for f in REQUIRED_SPLITS)
        if args.regenerate or not existing:
            print("[01] generating corpus and splits...")
            manual = ad.render_manual()
            corpus_path.write_text(manual, encoding="utf-8")
            seed = int(cfg["seed"])
            train_a = ad.generate_train_a(random.Random(seed + 1), count=int(cfg["data"]["counts"]["train_a"]))
            train_b = ad.generate_train_b(random.Random(seed + 2), count=int(cfg["data"]["counts"]["train_b"]))
            train_ab = train_a + train_b
            random.Random(seed + 3).shuffle(train_ab)
            for i, rec in enumerate(train_ab):
                rec["meta"]["order"] = i
            eval_a = ad.generate_eval_a(random.Random(seed + 4))
            eval_b = ad.generate_eval_b(random.Random(seed + 5), count=int(cfg["data"]["counts"]["eval_axis_b"]))
            eval_c = ad.generate_eval_c(random.Random(seed + 6))
            train_format = ad.generate_train_format_only(
                random.Random(seed + 7),
                train_b,
                count_b=int(cfg["data"]["counts"]["train_format_b"]),
                count_ctx=int(cfg["data"]["counts"]["train_format_context"]),
            )
            write_jsonl(splits_dir / "train_ab.jsonl", train_ab)
            write_jsonl(splits_dir / "train_format_only.jsonl", train_format)
            write_jsonl(splits_dir / "eval_axis_a.jsonl", eval_a)
            write_jsonl(splits_dir / "eval_axis_b.jsonl", eval_b)
            write_jsonl(splits_dir / "eval_axis_c.jsonl", eval_c)
            if args.no_replay_generate and (splits_dir / "train_replay.jsonl").exists():
                print("[01] reusing existing train_replay.jsonl")
            else:
                cache_dir = Path(args.replay_cache_dir).expanduser() if args.replay_cache_dir else Path.home() / ".cache" / "exp03-cold-staging" / "alpaca-cleaned"
                cache_path = cache_dir / "alpaca_data_cleaned.json"
                result = ad.prepare_replay(
                    cache_path,
                    splits_dir / "train_replay.jsonl",
                    n=int(cfg["data"]["counts"]["train_replay"]),
                    seed=int(cfg["data"]["replay_seed"]),
                    tokenizer=tokenizer,
                )
                print(f"[01] replay prepared: {result['meta']['rows_selected']} rows from {result['meta']['source']} ({result['meta']['license']})")
        else:
            print("[01] splits already exist; skipping generation (use --regenerate to rebuild)")

    audit = audit_data(cfg, tokenizer=tokenizer)
    write_json(WORKSPACE_ROOT / "results" / "data_audit.json", audit)
    write_json(WORKSPACE_ROOT / cfg["paths"]["reports_dir"] / "data_audit.json", audit)
    dry_dir = WORKSPACE_ROOT / "results" / "dry_run"
    dry_dir.mkdir(parents=True, exist_ok=True)
    write_json(dry_dir / "data_audit.json", audit)

    print(json.dumps({
        "pass": audit["pass"],
        "split_counts_pass": audit["split_counts"]["split_counts_pass"],
        "corpus_pass": audit["corpus"]["pass"],
        "gate1_pass": audit["gate1_top3_prefix"]["pass"],
        "gate1_train_ab_top_pct": audit["gate1_top3_prefix"]["train_ab"]["top3_prefix_pct"],
        "gate2_pass": audit["gate2_diversity_length"]["pass"],
        "gate2_train_ab": audit["gate2_diversity_length"]["train_ab"],
        "dedup_pass": audit["dedup_train_intersect_val"]["pass"],
        "exact_prompt_dups": audit["dedup_train_intersect_val"]["train_vs_val_exact_prompt_duplicates"],
        "exact_full_dups": audit["dedup_train_intersect_val"]["train_vs_val_exact_full_duplicates"],
        "near_prompt_ge": audit["dedup_train_intersect_val"]["near_dup_prompt"]["pairs_ge_threshold"],
        "near_full_ge": audit["dedup_train_intersect_val"]["near_dup_full_record"]["pairs_ge_threshold"],
        "masking_verified": audit["loss_masking"].get("verified"),
    }, ensure_ascii=False, indent=2))
    return 0 if audit["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
