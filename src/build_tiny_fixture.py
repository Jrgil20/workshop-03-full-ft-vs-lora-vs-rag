#!/usr/bin/env python3
"""Build a tiny randomly initialized Qwen3-style fixture (tokenizer + tiny config) for CPU dry-runs.

This script NEVER downloads or loads the Qwen3-4B weights. It only reuses the
official Qwen3-4B tokenizer/config template (small text files) to build a tiny
random Qwen3 model (~10M params) under results/dry_run/tiny_qwen3_model.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import load_config, resolve_model_ref, seed_everything  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--out-dir", default="results/dry_run/tiny_qwen3_model")
    parser.add_argument("--tokenizer-ref", default=None)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    cfg = load_config(args.config)
    seed_everything(args.seed)
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = WORKSPACE_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    from transformers import AutoTokenizer, Qwen3Config, Qwen3ForCausalLM

    if args.tokenizer_ref:
        tok_ref = args.tokenizer_ref
        local_only = Path(tok_ref).expanduser().exists()
    else:
        tok_ref = resolve_model_ref(cfg)
        local_only = bool(cfg["model"].get("local_files_only", True))
    tokenizer = AutoTokenizer.from_pretrained(tok_ref, local_files_only=local_only, use_fast=True)
    tokenizer.padding_side = "right"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    config = Qwen3Config(
        vocab_size=len(tokenizer),
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=16,
        max_position_embeddings=2048,
        rms_norm_eps=1e-6,
        attention_bias=False,
        tie_word_embeddings=True,
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    )
    model = Qwen3ForCausalLM(config)
    n_params = sum(p.numel() for p in model.parameters())
    model.save_pretrained(out_dir, safe_serialization=True)
    tokenizer.save_pretrained(out_dir)
    meta = {
        "kind": "tiny_random_qwen3_fixture",
        "note": "Randomly initialized Qwen3Config tiny model for CPU dry-runs only; no Qwen3-4B weights loaded.",
        "tokenizer_source": tok_ref,
        "config": {
            "vocab_size": config.vocab_size,
            "hidden_size": config.hidden_size,
            "intermediate_size": config.intermediate_size,
            "num_hidden_layers": config.num_hidden_layers,
            "num_attention_heads": config.num_attention_heads,
            "num_key_value_heads": config.num_key_value_heads,
            "head_dim": config.head_dim,
            "max_position_embeddings": config.max_position_embeddings,
        },
        "n_params": n_params,
        "seed": args.seed,
        "out_dir": str(out_dir),
    }
    (out_dir / "fixture_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
