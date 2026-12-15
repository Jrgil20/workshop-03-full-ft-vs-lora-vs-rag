#!/usr/bin/env python3
"""Execute the EXP-03 CPU cold-staging dry-run and write results/dry_run_report.json."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable


def run_step(name: str, cmd: List[str], timeout: int = 600) -> Dict[str, Any]:
    env = dict(os.environ)
    env.setdefault("PYTHONHASHSEED", "42")
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=str(WORKSPACE_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    elapsed = time.perf_counter() - t0
    stdout_lines = proc.stdout.strip().splitlines()
    stderr_lines = proc.stderr.strip().splitlines()
    return {
        "name": name,
        "command": " ".join(cmd),
        "command_argv": cmd,
        "exit_code": proc.returncode,
        "passed": proc.returncode == 0,
        "duration_sec": round(elapsed, 3),
        "stdout_tail": "\n".join(stdout_lines[-25:]),
        "stderr_tail": "\n".join(stderr_lines[-15:]),
    }


def main() -> int:
    steps: List[Dict[str, Any]] = []
    tiny_model = "results/dry_run/tiny_qwen3_model"

    steps.append(run_step(
        "build_tiny_fixture",
        [PYTHON, "src/build_tiny_fixture.py", "--config", "configs/exp03.yaml"],
    ))
    steps.append(run_step(
        "data_audit_real",
        [PYTHON, "src/01_generate_and_audit_data.py", "--config", "configs/exp03.yaml", "--audit-only"],
    ))
    steps.append(run_step(
        "build_rag_index_cpu_tfidf",
        [PYTHON, "src/02_build_rag_index.py", "--config", "configs/exp03.yaml", "--dry-run", "--embedding-backend", "tfidf"],
    ))
    steps.append(run_step(
        "unit_tests",
        [PYTHON, "-m", "unittest", "discover", "-s", "tests", "-v"],
    ))
    common_train_args = [
        "--config", "configs/exp03.yaml",
        "--dry-run",
        "--model-path", tiny_model,
        "--optimizer", "adamw_torch",
        "--epochs", "1",
        "--max-steps", "2",
        "--per-device-batch-size", "1",
        "--grad-accum", "1",
        "--max-seq-length", "512",
        "--max-examples", "4",
        "--eval-max-examples", "2",
    ]
    steps.append(run_step(
        "tiny_lora_train_step",
        [PYTHON, "src/03_train_lora.py", "--run", "c3"] + common_train_args,
    ))
    steps.append(run_step(
        "tiny_full_ft_train_step",
        [PYTHON, "src/04_train_full_ft.py", "--run", "c4"] + common_train_args,
    ))
    steps.append(run_step(
        "tiny_eval_c1_fixture",
        [PYTHON, "src/05_eval_suite.py", "--config", "configs/exp03.yaml", "--run", "c1", "--dry-run",
         "--model-path", tiny_model, "--limit-per-axis", "2", "--max-new-tokens", "8"],
    ))
    steps.append(run_step(
        "tiny_eval_c2_rag_fixture",
        [PYTHON, "src/05_eval_suite.py", "--config", "configs/exp03.yaml", "--run", "c2", "--dry-run",
         "--model-path", tiny_model, "--limit-per-axis", "1", "--max-new-tokens", "4"],
    ))
    steps.append(run_step(
        "tiny_eval_c3_lora_adapter_fixture",
        [PYTHON, "src/05_eval_suite.py", "--config", "configs/exp03.yaml", "--run", "c3", "--dry-run",
         "--model-path", tiny_model, "--limit-per-axis", "1", "--max-new-tokens", "4"],
    ))
    steps.append(run_step(
        "tiny_eval_c4_full_ft_checkpoint_fixture",
        [PYTHON, "src/05_eval_suite.py", "--config", "configs/exp03.yaml", "--run", "c4", "--dry-run",
         "--limit-per-axis", "1", "--max-new-tokens", "4"],
    ))
    steps.append(run_step(
        "env_snapshot_dry_run",
        [PYTHON, "src/06_extract_evidence.py", "--config", "configs/exp03.yaml", "--dry-run",
         "--snapshot-only", "--phase", "cold_staging"],
    ))

    def read_json_if_exists(rel: str) -> Any:
        p = WORKSPACE_ROOT / rel
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    audit = read_json_if_exists("results/data_audit.json") or {}
    rag = read_json_if_exists("results/rag_recall_report.json") or {}
    c3_train = read_json_if_exists("results/dry_run/checkpoints/c3_lora/train_metrics.json") or {}
    c4_train = read_json_if_exists("results/dry_run/checkpoints/c4_full_ft/train_metrics.json") or {}
    c1_eval = read_json_if_exists("results/dry_run/artifacts/reports/c1_eval.json") or {}
    c2_eval = read_json_if_exists("results/dry_run/artifacts/reports/c2_eval.json") or {}
    c3_eval = read_json_if_exists("results/dry_run/artifacts/reports/c3_eval.json") or {}
    c4_eval = read_json_if_exists("results/dry_run/artifacts/reports/c4_eval.json") or {}
    env_snap = read_json_if_exists("results/dry_run/artifacts/reports/env_snapshot.json") or {}
    unit_step = next((s for s in steps if s["name"] == "unit_tests"), {})
    unit_match = re.search(r"Ran (\d+) tests", unit_step.get("stderr_tail", "") + "\n" + unit_step.get("stdout_tail", ""))

    checks: Dict[str, Any] = {
        "all_steps_exit_zero": all(s["exit_code"] == 0 for s in steps),
        "data_audit_pass": bool(audit.get("pass", False)),
        "gate1_top3_prefix_train_ab_pct": audit.get("gate1_top3_prefix", {}).get("train_ab", {}).get("top3_prefix_pct"),
        "gate1_pass": audit.get("gate1_top3_prefix", {}).get("pass"),
        "gate2_pass": audit.get("gate2_diversity_length", {}).get("pass"),
        "gate2_train_ab_length_tokens": audit.get("gate2_diversity_length", {}).get("train_ab", {}).get("length_tokens"),
        "gate2_train_ab_multi_turn_pct": audit.get("gate2_diversity_length", {}).get("train_ab", {}).get("multi_turn_pct"),
        "dedup_pass": audit.get("dedup_train_intersect_val", {}).get("pass"),
        "dedup_exact_prompt_dups": audit.get("dedup_train_intersect_val", {}).get("train_vs_val_exact_prompt_duplicates"),
        "dedup_exact_full_dups": audit.get("dedup_train_intersect_val", {}).get("train_vs_val_exact_full_duplicates"),
        "dedup_near_prompt_ge_threshold": audit.get("dedup_train_intersect_val", {}).get("near_dup_prompt", {}).get("pairs_ge_threshold"),
        "dedup_near_full_ge_threshold": audit.get("dedup_train_intersect_val", {}).get("near_dup_full_record", {}).get("pairs_ge_threshold"),
        "loss_masking_verified": audit.get("loss_masking", {}).get("verified"),
        "rag_recall_at_k_pct": rag.get("recall_at_k_pct"),
        "rag_hits_at_k": rag.get("hits_at_k"),
        "rag_n_queries": rag.get("n_queries"),
        "rag_embedding_backend": rag.get("embedding_backend"),
        "rag_index_type": rag.get("index_type"),
        "rag_n_chunks": rag.get("n_chunks"),
        "rag_passed": rag.get("passed"),
        "unit_tests_count": int(unit_match.group(1)) if unit_match else None,
        "unit_tests_passed": bool(unit_step.get("exit_code") == 0),
        "lora_train_dry_run": {
            "global_steps": c3_train.get("global_steps"),
            "lr": c3_train.get("lr"),
            "alpha_over_r": c3_train.get("alpha_over_r"),
            "train_loss_series": c3_train.get("train_loss_series"),
            "eval_loss_series": c3_train.get("eval_loss_series"),
            "peak_rss_gib": c3_train.get("peak_rss_gib"),
            "peak_cuda_alloc_gib": c3_train.get("peak_cuda_alloc_gib"),
            "masking_verified": c3_train.get("masking_verification", {}).get("verified"),
            "gradient_checkpointing": c3_train.get("gradient_checkpointing"),
        },
        "full_ft_train_dry_run": {
            "global_steps": c4_train.get("global_steps"),
            "lr": c4_train.get("lr"),
            "optimizer": c4_train.get("optimizer"),
            "train_loss_series": c4_train.get("train_loss_series"),
            "eval_loss_series": c4_train.get("eval_loss_series"),
            "peak_rss_gib": c4_train.get("peak_rss_gib"),
            "peak_cuda_alloc_gib": c4_train.get("peak_cuda_alloc_gib"),
            "masking_verified": c4_train.get("masking_verification", {}).get("verified"),
            "trainable_pct": c4_train.get("trainable_pct"),
            "fallback_used": c4_train.get("fallback_used"),
            "gradient_checkpointing": c4_train.get("gradient_checkpointing"),
        },
        "tiny_eval_dry_run": {
            "c1": {
                "dry_run": c1_eval.get("dry_run"),
                "axis_a_acc_pct": c1_eval.get("axis_a_acc_pct"),
                "axis_b_json_valid_pct": c1_eval.get("axis_b_json_valid_pct"),
                "axis_c_canary_pct": c1_eval.get("axis_c_canary_pct"),
                "eval_ttft_ms_mean": c1_eval.get("eval_ttft_ms_mean"),
                "eval_decode_tok_s_mean": c1_eval.get("eval_decode_tok_s_mean"),
                "peak_rss_gib": c1_eval.get("peak_rss_gib"),
                "c1_gate": c1_eval.get("c1_gate"),
            },
            "c2": {
                "dry_run": c2_eval.get("dry_run"),
                "rag_enabled": c2_eval.get("rag_enabled"),
                "rag_backend": c2_eval.get("rag_backend"),
                "peak_rss_gib": c2_eval.get("peak_rss_gib"),
                "dry_run_items": len(c2_eval.get("items", [])),
            },
            "c3": {
                "dry_run": c3_eval.get("dry_run"),
                "adapter_path": c3_eval.get("adapter_path"),
                "peak_rss_gib": c3_eval.get("peak_rss_gib"),
                "dry_run_items": len(c3_eval.get("items", [])),
            },
            "c4": {
                "dry_run": c4_eval.get("dry_run"),
                "checkpoint_path": c4_eval.get("checkpoint_path"),
                "peak_rss_gib": c4_eval.get("peak_rss_gib"),
                "dry_run_items": len(c4_eval.get("items", [])),
            },
        },
        "env_snapshot_dry_run": {
            "phase": env_snap.get("phase"),
            "python": env_snap.get("python"),
            "torch_version": env_snap.get("torch_version"),
            "cuda_available": env_snap.get("cuda_available"),
            "memory": env_snap.get("memory"),
        },
    }
    report = {
        "experiment": "EXP-03",
        "phase": "FASE 1 COLD STAGING (laptop CPU only, no SSH)",
        "dry_run": True,
        "note": (
            "All checks below ran on CPU with the tiny randomly initialized Qwen3 fixture "
            "(9,780,928 params) or deterministic graders. Tiny-model scores and losses validate code paths only; "
            "they are NOT final experiment metrics. Final metrics.json/evidence artifacts are produced on Spark by 06_extract_evidence.py."
        ),
        "python_executable": PYTHON,
        "hf_home": os.environ.get("HF_HOME"),
        "steps": steps,
        "observed_checks": checks,
    }
    out_path = WORKSPACE_ROOT / "results" / "dry_run_report.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"dry_run_report": str(out_path), "all_steps_exit_zero": checks["all_steps_exit_zero"], "checks_keys": list(checks.keys())}, indent=2))
    return 0 if checks["all_steps_exit_zero"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
