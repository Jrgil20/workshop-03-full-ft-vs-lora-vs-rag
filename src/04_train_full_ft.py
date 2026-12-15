#!/usr/bin/env python3
"""Train EXP-03 Full Fine-Tuning configurations: C4 (train_ab) and C5 (+15% replay)."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import (  # noqa: E402
    WORKSPACE_ROOT as WS,
    PeakMemoryMonitor,
    assert_tiny_model_for_dry_run,
    ensure_dir,
    get_paths,
    load_causal_lm,
    load_config,
    load_tokenizer_robust,
    read_jsonl,
    resolve_model_ref,
    seed_everything,
    write_json,
)
from train_core import (  # noqa: E402
    canonical_optimizer,
    create_optimizer,
    run_training,
)


def resolve_fallback_ref(cfg: Dict[str, Any], model_name: str) -> str:
    if model_name == cfg["model"]["primary"]:
        return resolve_model_ref(cfg)
    if model_name == cfg["model"]["fallback"]:
        local = cfg["model"].get("fallback_local_dir") or ""
        if local:
            p = Path(local).expanduser()
            if (p / "config.json").exists():
                return str(p)
    return model_name


def preflight_optimizer(opt_name: str, lr: float) -> None:
    canonical = canonical_optimizer(opt_name)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if canonical == "bnb8bit" and device != "cuda":
        raise RuntimeError("bitsandbytes 8-bit AdamW requires CUDA on this host")
    torch.manual_seed(42)
    p = torch.nn.Parameter(torch.randn(64, 64, device=device))
    opt, _ = create_optimizer([p], canonical, lr)
    try:
        # Force one real optimizer step; catches missing/incompatible CUDA kernels early.
        (p * p).sum().backward()
        opt.step()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"{canonical} optimizer step preflight failed: {exc}") from exc
    finally:
        del opt, p


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--run", choices=["c4", "c5"], required=True)
    parser.add_argument("--model-path", default=None, help="Override model HF id or local directory")
    parser.add_argument("--optimizer", default=None, choices=["bnb8bit", "adafactor", "adamw_torch"])
    parser.add_argument("--no-auto-fallback", action="store_true", help="Disable pre-approved optimizer/model fallback chain")
    parser.add_argument("--lr", type=float, default=None, help="Full FT LR (asserted 2.0e-5 <= 5e-5)")
    parser.add_argument("--max-steps", type=int, default=None)
    parser.add_argument("--max-examples", type=int, default=None)
    parser.add_argument("--eval-max-examples", type=int, default=None)
    parser.add_argument("--per-device-batch-size", type=int, default=None)
    parser.add_argument("--grad-accum", type=int, default=None)
    parser.add_argument("--max-seq-length", type=int, default=None)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--no-gradient-checkpointing", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="CPU dry-run (tiny model required; outputs under results/dry_run)")
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed = int(args.seed if args.seed is not None else cfg["seed"])
    seed_everything(seed)

    run_cfg = cfg["runs"][args.run]
    if run_cfg.get("kind") != "full_ft":
        raise ValueError(f"Run {args.run} is not a full FT run")
    fcfg = cfg["full_ft"]
    lr = float(args.lr if args.lr is not None else fcfg["lr"])
    max_lr = float(fcfg.get("max_lr", 5.0e-5))
    assert lr <= max_lr + 1e-15, f"Full FT LR {lr} exceeds hard cap {max_lr}"
    assert abs(lr - 2.0e-5) <= 1e-12, f"Full FT LR must be 2.0e-5 (<=5e-5); got {lr}"

    paths = get_paths(cfg, dry_run=args.dry_run)
    reports_dir = WS / paths["reports_dir"]
    output_dir = Path(args.output_dir) if args.output_dir else WS / paths["checkpoints_dir"] / run_cfg["checkpoint"]
    ensure_dir(output_dir)
    ensure_dir(reports_dir)

    # Build primary + fallback candidate chain (config/CLI selectable, no code edits needed)
    requested_opt = canonical_optimizer(args.optimizer or fcfg.get("optimizer", "bnb8bit"))
    requested_model = resolve_model_ref(cfg, override=args.model_path)
    candidates: List[Tuple[str, str, bool]] = [(requested_opt, requested_model, True)]
    if fcfg.get("auto_fallback", True) and not args.no_auto_fallback and args.model_path is None:
        for fb in fcfg.get("optimizer_fallbacks", []):
            opt = canonical_optimizer(fb["optimizer"])
            ref = resolve_fallback_ref(cfg, fb["model"])
            if all((opt, ref) != (o, r) for o, r, _ in candidates):
                candidates.append((opt, ref, False))

    train_records = read_jsonl(WS / run_cfg["train_file"])
    replay_file = run_cfg.get("replay_file")
    if replay_file:
        replay_records = read_jsonl(WS / replay_file)
        train_records = train_records + replay_records
        random.Random(seed + 99).shuffle(train_records)
    if args.max_examples:
        train_records = train_records[: args.max_examples]
    val_records = []
    for vf in cfg["train"]["val_files"]:
        for rec in read_jsonl(WS / vf):
            target = str(rec.get("response", rec.get("expected", "")))
            val_records.append({
                **rec,
                "response": target,
                "messages": [
                    {"role": "user", "content": rec["prompt"]},
                    {"role": "assistant", "content": target},
                ],
            })
    eval_max_examples = args.eval_max_examples
    if args.dry_run and eval_max_examples is None:
        eval_max_examples = 2

    lof = bool(cfg["model"].get("local_files_only", True))
    monitor = PeakMemoryMonitor().start()
    fallback_attempts: List[Dict[str, str]] = []
    metrics: Optional[Dict[str, Any]] = None
    used_opt = ""
    used_model = ""
    used_tokenizer = None
    device_used = "cpu"
    last_exc: Optional[Exception] = None

    for cand_idx, (opt_name, ref, is_primary) in enumerate(candidates):
        if args.dry_run:
            assert_tiny_model_for_dry_run(ref)
        try:
            preflight_optimizer(opt_name, lr)
            tokenizer = load_tokenizer_robust(cfg, ref, local_files_only=lof)
            model, device, torch_dtype = load_causal_lm(
                ref,
                local_files_only=lof,
                torch_dtype=str(cfg["model"].get("dtype", "bfloat16")),
            )
            for p in model.parameters():
                p.requires_grad = True
            n_trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
            n_total = sum(p.numel() for p in model.parameters())
            assert n_trainable == n_total, "Full FT requires all parameters trainable"
            gc = False if args.no_gradient_checkpointing else None
            use_bf16 = (device == "cuda") and bool(cfg["train"].get("bf16", True))
            print(
                f"[{args.run}] model={ref} device={device} dtype={torch_dtype} optimizer={opt_name} "
                f"trainable={n_trainable}/{n_total} (100%)"
            )
            extra = {
                "run_kind": "full_ft",
                "architecture": "Full Fine-Tuning (100% parameters requires_grad)",
                "all_parameters_requires_grad": True,
                "train_dataset": run_cfg["train_file"],
                "replay_dataset": replay_file,
                "n_train_records": len(train_records),
                "lr_requested": lr,
                "lr_max_allowed": max_lr,
                "optimizer_requested": requested_opt,
                "model_requested": requested_model,
                "optimizer_used": opt_name,
                "model_used": ref,
                "fallback_used": not is_primary,
                "fallback_attempts": fallback_attempts,
            }
            metrics = run_training(
                cfg=cfg,
                run_name=args.run,
                model=model,
                tokenizer=tokenizer,
                train_records=train_records,
                val_records=val_records,
                output_dir=output_dir,
                reports_dir=reports_dir,
                lr=lr,
                optimizer_name=opt_name,
                device=device,
                use_bf16=use_bf16,
                is_lora=False,
                dry_run=args.dry_run,
                model_id=ref,
                seed=seed,
                max_steps=args.max_steps,
                epochs=args.epochs,
                per_device_batch_size=args.per_device_batch_size,
                grad_accum=args.grad_accum,
                max_seq_length=args.max_seq_length,
                gradient_checkpointing=gc,
                eval_max_examples=eval_max_examples,
                enable_thinking=cfg["model"].get("enable_thinking", False),
                extra_metrics=extra,
            )
            used_opt, used_model, used_tokenizer, device_used = opt_name, ref, tokenizer, device
            break
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            is_oom = isinstance(exc, torch.cuda.OutOfMemoryError) or "out of memory" in str(exc).lower()
            fallback_msg = {"candidate": f"{opt_name}@{ref}", "error": f"{type(exc).__name__}: {exc}"}
            fallback_attempts.append(fallback_msg)
            print(f"[{args.run}] candidate failed: {fallback_msg['error']}", file=sys.stderr)
            if is_oom:
                monitor.stop()
                raise
            if cand_idx + 1 < len(candidates) and not args.dry_run:
                print(f"[{args.run}] trying fallback candidate {candidates[cand_idx+1][0]}@{candidates[cand_idx+1][1]}", file=sys.stderr)
                continue
            monitor.stop()
            raise

    if metrics is None:
        monitor.stop()
        raise RuntimeError(f"All training candidates failed: {last_exc}")

    peak = monitor.stop()
    metrics.update(peak)
    write_json(output_dir / "train_metrics.json", metrics)
    write_json(reports_dir / f"{args.run}_train.json", metrics)
    print(json.dumps({
        "run": args.run,
        "dry_run": args.dry_run,
        "requested_optimizer": requested_opt,
        "requested_model": requested_model,
        "optimizer_used": used_opt,
        "model_used": used_model,
        "fallback_used": bool(metrics.get("fallback_used")),
        "fallback_attempts": fallback_attempts,
        "lr": lr,
        "global_steps": metrics["global_steps"],
        "train_loss_series": metrics["train_loss_series"],
        "eval_loss_series": metrics["eval_loss_series"],
        "train_wall_sec": metrics["train_wall_sec"],
        "peak_rss_gib": metrics["peak_rss_gib"],
        "peak_cuda_alloc_gib": metrics["peak_cuda_alloc_gib"],
        "masking_verified": metrics["masking_verification"]["verified"],
        "stop_reason": metrics["stop_reason"],
        "checkpoint_dir": str(output_dir),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
