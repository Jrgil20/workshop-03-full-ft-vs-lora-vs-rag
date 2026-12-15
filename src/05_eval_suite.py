#!/usr/bin/env python3
"""Deterministic evaluation suite for EXP-03 configurations C1..C6."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
from transformers import StoppingCriteria, StoppingCriteriaList

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import (  # noqa: E402
    WORKSPACE_ROOT as WS,
    PeakMemoryMonitor,
    apply_chat_template_safe,
    assert_tiny_model_for_dry_run,
    ensure_dir,
    get_paths,
    git_snapshot,
    load_causal_lm,
    load_config,
    load_tokenizer_robust,
    read_jsonl,
    resolve_model_ref,
    seed_everything,
    write_json,
)
from graders import grade_item  # noqa: E402
from retrieval import RetrievalEngine  # noqa: E402


class FirstTokenTimer(StoppingCriteria):
    def __init__(self) -> None:
        self.start_time: Optional[float] = None
        self.first_token_time: Optional[float] = None

    def __call__(self, input_ids, scores, **kwargs) -> bool:  # noqa: ANN001
        if self.first_token_time is None:
            self.first_token_time = time.perf_counter()
        return False


def load_adapter(base_model, adapter_dir: Path):
    from peft import PeftModel

    model = PeftModel.from_pretrained(base_model, str(adapter_dir))
    model.eval()
    return model


def generate_one(
    model,
    tokenizer,
    messages: List[Dict[str, str]],
    max_new_tokens: int,
    enable_thinking: Optional[bool],
    device: str,
) -> Tuple[str, Dict[str, float]]:
    prompt_ids = apply_chat_template_safe(
        tokenizer,
        messages,
        add_generation_prompt=True,
        enable_thinking=enable_thinking,
        tokenize=True,
    )
    if prompt_ids and isinstance(prompt_ids[0], list):
        prompt_ids = prompt_ids[0]
    input_ids = torch.tensor([prompt_ids], dtype=torch.long, device=device)
    attention_mask = torch.ones_like(input_ids)
    timer = FirstTokenTimer()
    timer.start_time = time.perf_counter()
    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
    gen_kwargs = dict(
        input_ids=input_ids,
        attention_mask=attention_mask,
        max_new_tokens=int(max_new_tokens),
        do_sample=False,
        top_p=1.0,
        pad_token_id=pad_id,
        eos_token_id=tokenizer.eos_token_id,
        stopping_criteria=StoppingCriteriaList([timer]),
    )
    with torch.inference_mode():
        out = model.generate(**gen_kwargs)
    elapsed = time.perf_counter() - (timer.start_time or time.perf_counter())
    new_ids = out[0, input_ids.shape[1] :]
    new_tokens = int(new_ids.shape[0])
    text = tokenizer.decode(new_ids, skip_special_tokens=True).strip()
    first_time = timer.first_token_time if timer.first_token_time is not None else (timer.start_time or time.perf_counter()) + elapsed
    ttft_sec = max(0.0, first_time - (timer.start_time or first_time))
    ttft_ms = ttft_sec * 1000.0
    decode_sec = max(elapsed - ttft_sec, 1e-6)
    if new_tokens > 1:
        decode_tok_s = (new_tokens - 1) / decode_sec
    else:
        decode_tok_s = new_tokens / max(elapsed, 1e-6)
    timing = {
        "ttft_ms": round(ttft_ms, 4),
        "decode_tok_s": round(decode_tok_s, 4),
        "wall_sec": round(elapsed, 4),
        "num_new_tokens": new_tokens,
        "prompt_tokens": int(input_ids.shape[1]),
    }
    return text, timing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--run", choices=["c1", "c2", "c3", "c4", "c5", "c6"], required=True)
    parser.add_argument("--model-path", default=None, help="Override base model id/path (or full-FT checkpoint path)")
    parser.add_argument("--adapter-path", default=None, help="Override LoRA adapter directory")
    parser.add_argument("--embedding-backend", default=None, choices=["auto", "transformers", "tfidf"])
    parser.add_argument("--rerank", action="store_true", default=None)
    parser.add_argument("--no-rerank", action="store_true", default=None)
    parser.add_argument("--dry-run", action="store_true", help="CPU dry-run on tiny fixture model (outputs under results/dry_run)")
    parser.add_argument("--limit-per-axis", type=int, default=None)
    parser.add_argument("--max-new-tokens", type=int, default=None)
    parser.add_argument("--output-dir", default=None, help="Override reports directory")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed = int(args.seed if args.seed is not None else cfg["eval"].get("seed", cfg["seed"]))
    seed_everything(seed)
    run_key = args.run
    run_cfg = cfg["runs"][run_key]
    paths = get_paths(cfg, dry_run=args.dry_run)
    checkpoints_dir = WS / paths["checkpoints_dir"]
    reports_dir = Path(args.output_dir) if args.output_dir else WS / paths["reports_dir"]
    ensure_dir(reports_dir)
    lof = bool(cfg["model"].get("local_files_only", True))
    kind = run_cfg.get("kind", "baseline")

    # Resolve base model / checkpoint / adapter
    adapter_dir: Optional[Path] = None
    checkpoint_used: Optional[str] = None
    base_ref = resolve_model_ref(cfg, override=args.model_path if kind != "full_ft" else None)
    model_id = base_ref
    if kind == "full_ft":
        if args.model_path:
            base_ref = args.model_path
        else:
            ckpt = checkpoints_dir / run_cfg["checkpoint"]
            base_ref = str(ckpt)
            checkpoint_used = str(ckpt)
        if not (Path(base_ref).expanduser() / "config.json").exists():
            raise FileNotFoundError(
                f"Full FT checkpoint not found at {base_ref}. Run 04_train_full_ft.py --run {run_key} first."
            )
        tm = Path(base_ref).expanduser() / "train_metrics.json"
        if tm.exists():
            try:
                model_id = json.loads(tm.read_text(encoding="utf-8")).get("model_id", base_ref)
            except Exception:
                model_id = base_ref
        else:
            model_id = base_ref
    if kind == "lora":
        adapter_dir = Path(args.adapter_path) if args.adapter_path else checkpoints_dir / run_cfg["adapter"]
        if not adapter_dir.exists():
            raise FileNotFoundError(
                f"LoRA adapter not found at {adapter_dir}. Run 03_train_lora.py --run {run_key} first."
            )
    if args.dry_run:
        assert_tiny_model_for_dry_run(base_ref)
        if adapter_dir is not None:
            # Adapter dir contains adapter_config.json only; base model guard above suffices.
            pass

    run_start = time.perf_counter()
    monitor = PeakMemoryMonitor().start()
    tokenizer_ref = base_ref if Path(base_ref).expanduser().exists() else resolve_model_ref(cfg, override=base_ref)
    tokenizer = load_tokenizer_robust(
        cfg,
        tokenizer_ref,
        local_files_only=lof,
    )
    model, device, torch_dtype = load_causal_lm(
        base_ref,
        local_files_only=lof,
        torch_dtype=str(cfg["model"].get("dtype", "bfloat16")),
    )
    if adapter_dir is not None:
        model = load_adapter(model, adapter_dir)
    model.eval()
    try:
        if hasattr(model, "config"):
            model.config.use_cache = True
    except Exception:
        pass

    # Retrieval engine only for RAG configs
    rag_enabled = bool(run_cfg.get("rag", False))
    engine: Optional[RetrievalEngine] = None
    rerank_flag = None
    if args.rerank:
        rerank_flag = True
    elif args.no_rerank:
        rerank_flag = False
    if rag_enabled:
        engine = RetrievalEngine(cfg, embedding_backend=args.embedding_backend, rerank=rerank_flag)

    # Load eval splits
    splits_dir = WS / cfg["paths"]["splits_dir"]
    eval_records: List[Dict[str, Any]] = []
    for axis_file in ["eval_axis_a.jsonl", "eval_axis_b.jsonl", "eval_axis_c.jsonl"]:
        rows = read_jsonl(splits_dir / axis_file)
        if args.limit_per_axis:
            rows = rows[: args.limit_per_axis]
        eval_records.extend(rows)

    max_new_tokens = int(args.max_new_tokens if args.max_new_tokens is not None else cfg["eval"]["max_new_tokens"])
    enable_thinking = cfg["model"].get("enable_thinking", False)
    items_out: List[Dict[str, Any]] = []
    axis_results: Dict[str, List[bool]] = {"A": [], "B": [], "C": []}
    ttft_values: List[float] = []
    toks_values: List[float] = []
    eval_t0 = time.perf_counter()

    for idx, rec in enumerate(eval_records):
        prompt = rec["prompt"]
        retrieved_ids: List[str] = []
        messages: List[Dict[str, str]] = []
        if rag_enabled and engine is not None:
            retrieved = engine.retrieve(prompt)
            retrieved_ids = [c["id"] for c in retrieved]
            context = engine.format_context(retrieved)
            messages = [
                {
                    "role": "system",
                    "content": "Responde en español usando el contexto recuperado del Manual Aetheris-V cuando sea relevante. Sigue exactamente el formato pedido por el usuario.",
                },
                {
                    "role": "user",
                    "content": f"Contexto recuperado del Manual Aetheris-V:\n{context}\n\nPregunta o tarea:\n{prompt}",
                },
            ]
        else:
            messages = [{"role": "user", "content": prompt}]
        try:
            text, timing = generate_one(
                model, tokenizer, messages, max_new_tokens=max_new_tokens,
                enable_thinking=enable_thinking, device=device,
            )
        except Exception as exc:  # noqa: BLE001
            text = ""
            timing = {"ttft_ms": 0.0, "decode_tok_s": 0.0, "wall_sec": 0.0, "num_new_tokens": 0, "prompt_tokens": 0, "error": f"{type(exc).__name__}: {exc}"}
        grade = grade_item(rec, text)
        passed = bool(grade.get("passed"))
        axis = rec["axis"]
        axis_results[axis].append(passed)
        ttft_values.append(timing["ttft_ms"])
        toks_values.append(timing["decode_tok_s"])
        item_out = {
            "id": rec["id"],
            "axis": axis,
            "category": rec.get("category"),
            "schema_type": rec.get("schema_type"),
            "prompt": prompt,
            "expected": rec.get("expected"),
            "output": text,
            "passed": passed,
            "grade_detail": grade.get("detail"),
            "failure_category": grade.get("failure_category"),
            "ttft_ms": timing["ttft_ms"],
            "decode_tok_s": timing["decode_tok_s"],
            "num_new_tokens": timing["num_new_tokens"],
            "prompt_tokens": timing["prompt_tokens"],
            "wall_sec": timing["wall_sec"],
        }
        if retrieved_ids:
            item_out["retrieved_chunk_ids"] = retrieved_ids
        if timing.get("error"):
            item_out["generation_error"] = timing["error"]
        items_out.append(item_out)
        if (idx + 1) % 25 == 0:
            print(f"[{run_key}] evaluated {idx+1}/{len(eval_records)} items")

    eval_wall_sec = time.perf_counter() - eval_t0
    peak = monitor.stop()

    def pct(results: List[bool]) -> float:
        return round(100.0 * sum(1 for x in results if x) / max(1, len(results)), 4) if results else 0.0

    axis_a = pct(axis_results["A"])
    axis_b = pct(axis_results["B"])
    axis_c = pct(axis_results["C"])
    gs = git_snapshot()
    report: Dict[str, Any] = {
        "run": run_key.upper(),
        "run_key": run_key,
        "dry_run": bool(args.dry_run),
        "model_id": model_id,
        "base_model_path": base_ref,
        "checkpoint_path": checkpoint_used,
        "adapter_path": str(adapter_dir) if adapter_dir else None,
        "rag_enabled": rag_enabled,
        "rag_backend": engine.backend if engine else None,
        "rerank_enabled": bool(engine.rerank) if engine else False,
        "seed": seed,
        "sampling": {
            "temperature": float(cfg["eval"].get("temperature", 0.0)),
            "top_p": float(cfg["eval"].get("top_p", 1.0)),
            "seed": seed,
            "do_sample": False,
            "max_new_tokens": max_new_tokens,
            "note": "temperature=0.0 implemented as greedy do_sample=False",
        },
        "eval_counts": {
            "A": len(axis_results["A"]),
            "B": len(axis_results["B"]),
            "C": len(axis_results["C"]),
        },
        "axis_a_acc_pct": axis_a,
        "axis_b_json_valid_pct": axis_b,
        "axis_c_canary_pct": axis_c,
        "eval_ttft_ms_mean": round(statistics.mean(ttft_values), 4) if ttft_values else 0.0,
        "eval_ttft_ms_median": round(statistics.median(ttft_values), 4) if ttft_values else 0.0,
        "eval_decode_tok_s_mean": round(statistics.mean(toks_values), 4) if toks_values else 0.0,
        "eval_decode_tok_s_median": round(statistics.median(toks_values), 4) if toks_values else 0.0,
        "eval_wall_sec": round(eval_wall_sec, 4),
        "run_wall_sec": round(time.perf_counter() - run_start, 4),
        "peak_cuda_alloc_gib": peak["peak_cuda_alloc_gib"],
        "peak_cuda_reserved_gib": peak["peak_cuda_reserved_gib"],
        "peak_rss_gib": peak["peak_rss_gib"],
        "git_commit": gs["git_commit"],
        "items": items_out,
    }
    if run_key == "c1":
        a_max = float(cfg["eval"].get("c1_gate_axis_a_max_pct", 2.0))
        c_min = float(cfg["eval"].get("c1_gate_axis_c_min_pct", 75.0))
        gate_passed = (axis_a <= a_max) and (axis_c >= c_min)
        report["c1_gate"] = {
            "axis_a_acc_pct": axis_a,
            "axis_c_canary_pct": axis_c,
            "axis_a_max_pct": a_max,
            "axis_c_min_pct": c_min,
            "passed": gate_passed,
            "enforced": not args.dry_run,
            "dry_run": bool(args.dry_run),
        }
    out_path = reports_dir / f"{run_key}_eval.json"
    write_json(out_path, report)
    if run_key == "c1" and not args.dry_run:
        # Sync measured C1 zero-contamination gate into data_audit files for H0 evidence.
        audit_paths = [
            WS / "artifacts" / "reports" / "data_audit.json",
            WS / "results" / "data_audit.json",
        ]
        for ap in audit_paths:
            if ap.exists():
                try:
                    audit_data = json.loads(ap.read_text(encoding="utf-8"))
                    audit_data["c1_zero_contamination_gate"] = {
                        "status": "measured",
                        "axis_a_acc_pct": axis_a,
                        "axis_c_canary_pct": axis_c,
                        "axis_a_max_pct": float(cfg["eval"].get("c1_gate_axis_a_max_pct", 2.0)),
                        "axis_c_min_pct": float(cfg["eval"].get("c1_gate_axis_c_min_pct", 75.0)),
                        "passed": bool(report["c1_gate"]["passed"]),
                    }
                    ap.write_text(json.dumps(audit_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                except Exception:
                    pass
    print(json.dumps({
        "run": run_key.upper(),
        "dry_run": args.dry_run,
        "model_id": model_id,
        "adapter": str(adapter_dir) if adapter_dir else None,
        "rag": rag_enabled,
        "axis_a_acc_pct": axis_a,
        "axis_b_json_valid_pct": axis_b,
        "axis_c_canary_pct": axis_c,
        "eval_ttft_ms_mean": report["eval_ttft_ms_mean"],
        "eval_decode_tok_s_mean": report["eval_decode_tok_s_mean"],
        "peak_rss_gib": report["peak_rss_gib"],
        "peak_cuda_alloc_gib": report["peak_cuda_alloc_gib"],
        "c1_gate": report.get("c1_gate"),
        "report_path": str(out_path),
    }, ensure_ascii=False, indent=2))
    if run_key == "c1" and not args.dry_run and not report["c1_gate"]["passed"]:
        print(
            f"[c1] HARD STOP GATE FAILED: Eje A={axis_a:.2f}% (max {a_max}%), "
            f"Eje C={axis_c:.2f}% (min {c_min}%) — regenerate corpus / check contamination before training.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
