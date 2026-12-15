"""Shared deterministic training core for EXP-03 LoRA and Full FT runs."""

from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import torch
from torch.optim import AdamW
from torch.optim.lr_scheduler import LambdaLR

from exp03_common import (
    WORKSPACE_ROOT,
    build_training_example,
    collate_training_examples,
    ensure_dir,
    git_snapshot,
    record_to_chat_messages,
    verify_prompt_loss_masking,
    write_json,
)


OPTIMIZER_ALIASES = {
    "bnb8bit": "bnb8bit",
    "adamw_bnb_8bit": "bnb8bit",
    "paged_adamw_8bit": "bnb8bit",
    "adafactor": "adafactor",
    "adamw_torch": "adamw_torch",
    "adamw": "adamw_torch",
}


def canonical_optimizer(name: str) -> str:
    key = (name or "").strip().lower()
    if key not in OPTIMIZER_ALIASES:
        raise ValueError(f"Unsupported optimizer '{name}'. Use bnb8bit | adafactor | adamw_torch")
    return OPTIMIZER_ALIASES[key]


def create_optimizer(params: List[torch.nn.Parameter], optimizer_name: str, lr: float):
    canonical = canonical_optimizer(optimizer_name)
    if canonical == "adamw_torch":
        return AdamW(params, lr=lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.0), canonical
    if canonical == "adafactor":
        try:
            from transformers.optimization import Adafactor
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Adafactor unavailable: {exc}") from exc
        return (
            Adafactor(
                params,
                lr=lr,
                eps=(1e-30, 1e-3),
                clip_threshold=1.0,
                decay_rate=-0.8,
                beta1=None,
                weight_decay=0.0,
                scale_parameter=False,
                relative_step=False,
                warmup_init=False,
            ),
            canonical,
        )
    # bnb8bit
    try:
        import bitsandbytes as bnb  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "bitsandbytes is not available/importable; 8-bit AdamW cannot be used on this host"
        ) from exc
    try:
        opt = bnb.optim.AdamW8bit(params, lr=lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.0)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"bitsandbytes AdamW8bit initialization failed: {exc}") from exc
    return opt, canonical


def make_cosine_scheduler(optimizer, total_steps: int, warmup_ratio: float):
    total_steps = max(1, int(total_steps))
    warmup_steps = max(1, int(round(total_steps * float(warmup_ratio))))
    warmup_steps = min(warmup_steps, total_steps)

    def lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return float(step + 1) / float(warmup_steps)
        progress = float(step - warmup_steps) / float(max(1, total_steps - warmup_steps))
        progress = min(max(progress, 0.0), 1.0)
        return 0.5 * (1.0 + math.cos(math.pi * progress))

    return LambdaLR(optimizer, lr_lambda)


def early_stop_triggered(history: List[float], patience: int = 2) -> bool:
    if patience <= 0 or len(history) <= patience:
        return False
    tail = history[-(patience + 1) :]
    return all(tail[i + 1] > tail[i] for i in range(patience))


def evaluate_loss(
    model,
    tokenizer,
    records: List[Dict[str, Any]],
    max_seq_length: int,
    device: str,
    use_bf16: bool = False,
    max_examples: Optional[int] = None,
    enable_thinking: Optional[bool] = False,
) -> Tuple[float, int, int]:
    was_training = model.training
    model.eval()
    use_records = records[:max_examples] if max_examples else records
    total_loss = 0.0
    total_labels = 0
    n_examples = 0
    with torch.no_grad():
        for rec in use_records:
            messages = record_to_chat_messages(rec)
            try:
                ex = build_training_example(
                    tokenizer, messages, max_seq_length=max_seq_length, enable_thinking=enable_thinking
                )
            except ValueError:
                continue
            batch = collate_training_examples(tokenizer, [ex])
            batch = {k: v.to(device) for k, v in batch.items()}
            n_labels = int((batch["labels"] != -100).sum().item())
            if n_labels == 0:
                continue
            if use_bf16 and device == "cuda":
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    out = model(**batch)
            else:
                out = model(**batch)
            loss = out.loss.float()
            total_loss += float(loss.item()) * n_labels
            total_labels += n_labels
            n_examples += 1
    if was_training:
        model.train()
    if total_labels == 0:
        return float("nan"), 0, 0
    return total_loss / total_labels, n_examples, total_labels


def save_checkpoint(model, tokenizer, output_dir: Path, is_lora: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(output_dir))
    try:
        tokenizer.save_pretrained(str(output_dir))
    except Exception:
        pass


def run_training(
    cfg: Dict[str, Any],
    run_name: str,
    model,
    tokenizer,
    train_records: List[Dict[str, Any]],
    val_records: List[Dict[str, Any]],
    output_dir: Path,
    reports_dir: Path,
    lr: float,
    optimizer_name: str,
    device: str,
    use_bf16: bool,
    is_lora: bool,
    dry_run: bool,
    model_id: str,
    seed: int,
    max_steps: Optional[int] = None,
    epochs: Optional[int] = None,
    per_device_batch_size: Optional[int] = None,
    grad_accum: Optional[int] = None,
    max_seq_length: Optional[int] = None,
    gradient_checkpointing: Optional[bool] = None,
    eval_max_examples: Optional[int] = None,
    enable_thinking: Optional[bool] = False,
    extra_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    tcfg = cfg["train"]
    epochs = int(epochs if epochs is not None else tcfg["epochs"])
    per_device_batch_size = int(per_device_batch_size or tcfg["per_device_train_batch_size"])
    grad_accum = int(grad_accum or tcfg["gradient_accumulation_steps"])
    max_seq_length = int(max_seq_length or cfg["model"]["max_seq_length"])
    if gradient_checkpointing is None:
        gradient_checkpointing = bool(tcfg.get("gradient_checkpointing", True))
    if device == "cpu" and gradient_checkpointing:
        print(f"[{run_name}] disabling gradient checkpointing on CPU")
        gradient_checkpointing = False
    if gradient_checkpointing:
        try:
            if hasattr(model, "config"):
                model.config.use_cache = False
            if hasattr(model, "gradient_checkpointing_enable"):
                model.gradient_checkpointing_enable()
            if hasattr(model, "enable_input_require_grads"):
                model.enable_input_require_grads()
            elif hasattr(model, "base_model") and hasattr(model.base_model, "model"):
                model.base_model.model.enable_input_require_grads()
        except Exception as exc:  # noqa: BLE001
            print(f"[{run_name}] warning: gradient checkpointing setup: {exc}")

    trainable_params = [p for p in model.parameters() if p.requires_grad]
    if not trainable_params:
        raise RuntimeError("No trainable parameters found")
    total_params = sum(p.numel() for p in model.parameters())
    trainable_num = sum(p.numel() for p in trainable_params)

    # Prompt loss masking proof on this dataset before training
    sample_records = train_records[:8]
    masking_proof = verify_prompt_loss_masking(
        tokenizer,
        sample_records,
        max_seq_length=max_seq_length,
        enable_thinking=enable_thinking,
    )

    n_batches_per_epoch = math.ceil(len(train_records) / max(1, per_device_batch_size))
    steps_per_epoch = math.ceil(n_batches_per_epoch / max(1, grad_accum))
    planned_steps = max_steps if max_steps else steps_per_epoch * epochs
    optimizer, canonical_opt = create_optimizer(trainable_params, optimizer_name, lr)
    scheduler = make_cosine_scheduler(optimizer, planned_steps, float(tcfg.get("warmup_ratio", 0.05)))
    max_grad_norm = float(tcfg.get("max_grad_norm", 1.0))
    patience = int(tcfg.get("early_stop_patience", 2))
    logging_steps = int(tcfg.get("logging_steps", 10))
    save_every_steps = int(tcfg.get("save_every_steps", 50))

    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    model.train()
    rng = random.Random(seed)
    train_loss_series: List[float] = []
    eval_loss_series: List[float] = []
    step_times: List[float] = []
    global_step = 0
    stop_reason = "completed_epochs"
    t0 = time.perf_counter()
    last_eval_step: Optional[int] = None
    stop_training = False

    for epoch in range(epochs):
        if stop_training:
            break
        order = list(range(len(train_records)))
        rng.shuffle(order)
        optimizer.zero_grad()
        accum_losses: List[float] = []
        micro_in_accum = 0
        for b_start in range(0, len(order), per_device_batch_size):
            batch_indices = order[b_start : b_start + per_device_batch_size]
            examples = []
            for idx in batch_indices:
                rec = train_records[idx]
                try:
                    ex = build_training_example(
                        tokenizer,
                        record_to_chat_messages(rec),
                        max_seq_length=max_seq_length,
                        enable_thinking=enable_thinking,
                    )
                    examples.append(ex)
                except ValueError:
                    continue
            if not examples:
                continue
            batch = collate_training_examples(tokenizer, examples)
            batch = {k: v.to(device) for k, v in batch.items()}
            if use_bf16 and device == "cuda":
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    out = model(**batch)
                    loss = out.loss
            else:
                out = model(**batch)
                loss = out.loss
            (loss / float(grad_accum)).backward()
            accum_losses.append(float(loss.detach().float().item()))
            micro_in_accum += 1
            if micro_in_accum >= grad_accum or b_start + per_device_batch_size >= len(order):
                torch.nn.utils.clip_grad_norm_(trainable_params, max_grad_norm)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
                global_step += 1
                step_times.append(time.perf_counter())
                mean_loss = sum(accum_losses) / max(1, len(accum_losses))
                train_loss_series.append(round(mean_loss, 6))
                if global_step % logging_steps == 0 or global_step <= 5:
                    print(f"[{run_name}] epoch={epoch+1} step={global_step}/{planned_steps} train_loss={mean_loss:.6f} lr={scheduler.get_last_lr()[0]:.3e}")
                accum_losses = []
                micro_in_accum = 0
                if max_steps and global_step >= max_steps:
                    stop_training = True
                    stop_reason = "max_steps"
                    break
                if save_every_steps > 0 and global_step % save_every_steps == 0 and not dry_run:
                    ckpt_dir = output_dir / f"checkpoint-{global_step}"
                    print(f"[{run_name}] saving intermediate checkpoint {ckpt_dir}")
                    save_checkpoint(model, tokenizer, ckpt_dir, is_lora=is_lora)
        # Evaluation at end of epoch (or after max_steps termination)
        eval_loss, eval_n, eval_tokens = evaluate_loss(
            model,
            tokenizer,
            val_records,
            max_seq_length=max_seq_length,
            device=device,
            use_bf16=use_bf16,
            max_examples=eval_max_examples,
            enable_thinking=enable_thinking,
        )
        model.train()
        eval_loss_series.append(round(eval_loss, 6) if not math.isnan(eval_loss) else eval_loss)
        last_eval_step = global_step
        print(f"[{run_name}] epoch={epoch+1} eval_loss={eval_loss:.6f} eval_examples={eval_n} eval_tokens={eval_tokens}")
        if early_stop_triggered(eval_loss_series, patience=patience):
            stop_reason = "early_stopping_eval_loss_increased"
            stop_training = True
            break
        if stop_training:
            break

    if last_eval_step != global_step:
        eval_loss, _, _ = evaluate_loss(
            model, tokenizer, val_records, max_seq_length=max_seq_length, device=device,
            use_bf16=use_bf16, max_examples=eval_max_examples, enable_thinking=enable_thinking,
        )
        eval_loss_series.append(round(eval_loss, 6) if not math.isnan(eval_loss) else eval_loss)

    train_wall_sec = time.perf_counter() - t0
    save_checkpoint(model, tokenizer, output_dir, is_lora=is_lora)
    gs = git_snapshot()
    metrics: Dict[str, Any] = {
        "run": run_name,
        "dry_run": bool(dry_run),
        "model_id": model_id,
        "seed": seed,
        "git_commit": gs["git_commit"],
        "optimizer": canonical_opt,
        "lr": lr,
        "epochs_planned": epochs,
        "max_steps": max_steps,
        "per_device_train_batch_size": per_device_batch_size,
        "gradient_accumulation_steps": grad_accum,
        "effective_batch_size": per_device_batch_size * grad_accum,
        "planned_steps": planned_steps,
        "global_steps": global_step,
        "max_seq_length": max_seq_length,
        "gradient_checkpointing": bool(gradient_checkpointing),
        "bf16": bool(use_bf16),
        "warmup_ratio": float(tcfg.get("warmup_ratio", 0.05)),
        "max_grad_norm": max_grad_norm,
        "early_stop_patience": patience,
        "early_stopped": stop_reason == "early_stopping_eval_loss_increased",
        "stop_reason": stop_reason,
        "total_params": total_params,
        "trainable_params": trainable_num,
        "trainable_pct": round(100.0 * trainable_num / max(1, total_params), 4),
        "train_loss_series": train_loss_series,
        "eval_loss_series": eval_loss_series,
        "train_wall_sec": round(train_wall_sec, 4),
        "masking_verification": masking_proof,
        "checkpoint_dir": str(output_dir),
    }
    if extra_metrics:
        metrics.update(extra_metrics)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(output_dir / "train_metrics.json", metrics)
    reports_dir.mkdir(parents=True, exist_ok=True)
    write_json(reports_dir / f"{run_name}_train.json", metrics)
    return metrics
