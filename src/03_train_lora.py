#!/usr/bin/env python3
"""Train EXP-03 LoRA configurations: C3 (train_ab) and C6 (train_format_only)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import (  # noqa: E402
    WORKSPACE_ROOT as WS,
    PeakMemoryMonitor,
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
from train_core import run_training  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--run", choices=["c3", "c6"], required=True)
    parser.add_argument("--model-path", default=None, help="Override model HF id or local directory")
    parser.add_argument("--optimizer", default="adamw_torch", choices=["bnb8bit", "adafactor", "adamw_torch"])
    parser.add_argument("--lr", type=float, default=None, help="LoRA LR (asserted == 1.5e-4)")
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
    if run_cfg.get("kind") != "lora":
        raise ValueError(f"Run {args.run} is not a LoRA run")
    lcfg = cfg["lora"]
    r = int(lcfg["r"])
    alpha = int(lcfg["alpha"])
    alpha_over_r = alpha / float(r)
    lr = float(args.lr if args.lr is not None else lcfg["lr"])
    assert r == 16, f"LoRA r must be 16 (got {r})"
    assert alpha == 32, f"LoRA alpha must be 32 (got {alpha})"
    assert abs(alpha_over_r - 2.0) <= 1e-9, f"LoRA alpha/r must be 2.0 (got {alpha_over_r})"
    assert abs(lr - 1.5e-4) <= 1e-12, f"LoRA LR must be 1.5e-4 (got {lr})"
    target_modules = list(lcfg["target_modules"])
    required_modules = {
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj",
    }
    missing = required_modules - set(target_modules)
    assert not missing, f"LoRA all-linear target_modules missing: {sorted(missing)}"

    paths = get_paths(cfg, dry_run=args.dry_run)
    ref = resolve_model_ref(cfg, override=args.model_path)
    if args.dry_run:
        assert_tiny_model_for_dry_run(ref)
    lof = bool(cfg["model"].get("local_files_only", True))

    output_dir = Path(args.output_dir) if args.output_dir else WS / paths["checkpoints_dir"] / run_cfg["checkpoint"]
    reports_dir = WS / paths["reports_dir"]
    ensure_dir(output_dir)
    ensure_dir(reports_dir)

    monitor = PeakMemoryMonitor().start()
    tokenizer = load_tokenizer_robust(cfg, ref, local_files_only=lof)
    model, device, torch_dtype = load_causal_lm(
        ref,
        local_files_only=lof,
        torch_dtype=str(cfg["model"].get("dtype", "bfloat16")),
    )
    from peft import LoraConfig, TaskType, get_peft_model

    lora_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=r,
        lora_alpha=alpha,
        lora_dropout=float(lcfg.get("dropout", 0.05)),
        target_modules=target_modules,
        bias="none",
        inference_mode=False,
    )
    model = get_peft_model(model, lora_config)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"[{args.run}] model={ref} device={device} dtype={torch_dtype} trainable={trainable} ({100*trainable/max(1,total):.3f}%)")

    train_records = read_jsonl(WS / run_cfg["train_file"])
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

    gc = None
    if args.no_gradient_checkpointing:
        gc = False
    use_bf16 = (device == "cuda") and bool(cfg["train"].get("bf16", True))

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
        optimizer_name=args.optimizer,
        device=device,
        use_bf16=use_bf16,
        is_lora=True,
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
        extra_metrics={
            "run_kind": "lora",
            "r": r,
            "lora_alpha": alpha,
            "alpha_over_r": alpha_over_r,
            "lora_dropout": float(lcfg.get("dropout", 0.05)),
            "target_modules": target_modules,
            "train_dataset": run_cfg["train_file"],
            "n_train_records": len(train_records),
            "architecture": "LoRA all-linear PEFT",
        },
    )
    peak = monitor.stop()
    metrics.update(peak)
    write_json(output_dir / "train_metrics.json", metrics)
    write_json(reports_dir / f"{args.run}_train.json", metrics)
    print(json.dumps({
        "run": args.run,
        "dry_run": args.dry_run,
        "model_id": ref,
        "optimizer": metrics["optimizer"],
        "lr": lr,
        "r": r,
        "alpha": alpha,
        "alpha_over_r": alpha_over_r,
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
