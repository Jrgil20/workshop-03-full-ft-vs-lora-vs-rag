#!/usr/bin/env python3
"""Compile EXP-03 metrics.json, results table, 5 canary cases and 10 real failures."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from exp03_common import (  # noqa: E402
    WORKSPACE_ROOT as WS,
    env_snapshot,
    get_paths,
    load_config,
    read_json,
    write_json,
    write_jsonl,
)

RUN_KEYS = ["c1", "c2", "c3", "c4", "c5", "c6"]
TRAIN_CHECKPOINT_BY_RUN = {
    "c3": "c3_lora",
    "c4": "c4_full_ft",
    "c5": "c5_full_ft_replay",
    "c6": "c6_lora_format",
}
RUN_LABELS = {
    "C1": "C1 — Baseline Cero-Shot",
    "C2": "C2 — Solo RAG",
    "C3": "C3 — Solo LoRA",
    "C4": "C4 — Full Fine-Tuning",
    "C5": "C5 — Full FT + Replay 15%",
    "C6": "C6 — Híbrido (LoRA + RAG)",
}


def _failure_category(axis: str, item: Dict[str, Any]) -> str:
    explicit = item.get("failure_category")
    detail = str(item.get("grade_detail", ""))
    if explicit:
        return explicit
    if axis == "A":
        return "factual_incorrect_or_missing_key"
    if axis == "B":
        return "invalid_json_schema"
    if axis == "C":
        cat = item.get("category") or "canary"
        if cat == "python":
            low = detail.lower()
            if "syntax error" in low:
                return "python_syntax_error"
            if "timed out" in low:
                return "python_timeout"
            if "runtime error" in low:
                return "python_runtime_error"
            if "sandbox rejected" in low:
                return "python_policy_violation"
            return "python_wrong_logic"
        if cat == "arithmetic":
            return "arithmetic_error"
        if cat == "summary":
            return "summary_constraint_failure"
        if cat == "instruction":
            return "instruction_following_failure"
        return f"{cat}_failure"
    return "unknown_failure"


def compile_metrics(
    evals: Dict[str, Dict[str, Any]],
    train_metrics: Dict[str, Optional[Dict[str, Any]]],
) -> Dict[str, Any]:
    c1_axis_c = float(evals["c1"]["axis_c_canary_pct"])
    out: Dict[str, Any] = {}
    for rk in RUN_KEYS:
        ev = evals[rk]
        tm = train_metrics.get(rk) or {}
        peak_cuda = max(
            float(ev.get("peak_cuda_alloc_gib", 0.0) or 0.0),
            float(tm.get("peak_cuda_alloc_gib", 0.0) or 0.0),
        )
        peak_rss = max(
            float(ev.get("peak_rss_gib", 0.0) or 0.0),
            float(tm.get("peak_rss_gib", 0.0) or 0.0),
        )
        axis_c = float(ev["axis_c_canary_pct"])
        key = rk.upper()
        out[key] = {
            "axis_a_acc_pct": float(ev["axis_a_acc_pct"]),
            "axis_b_json_valid_pct": float(ev["axis_b_json_valid_pct"]),
            "axis_c_canary_pct": axis_c,
            "axis_c_delta_vs_c1_pp": round(axis_c - c1_axis_c, 4),
            "train_loss_series": list(tm.get("train_loss_series", [])),
            "eval_loss_series": list(tm.get("eval_loss_series", [])),
            "peak_cuda_alloc_gib": round(peak_cuda, 4),
            "peak_rss_gib": round(peak_rss, 4),
            "train_wall_sec": float(tm.get("train_wall_sec", 0.0) or 0.0),
            "eval_ttft_ms_mean": float(ev.get("eval_ttft_ms_mean", 0.0)),
            "eval_decode_tok_s_mean": float(ev.get("eval_decode_tok_s_mean", 0.0)),
            "seed": int(ev.get("seed", 42)),
            "git_commit": ev.get("git_commit", "unknown"),
            "model_id": ev.get("model_id"),
            "run": key,
            "dry_run": bool(ev.get("dry_run", False)),
            "rag_enabled": bool(ev.get("rag_enabled", False)),
            "adapter_path": ev.get("adapter_path"),
            "checkpoint_path": ev.get("checkpoint_path"),
            "optimizer": tm.get("optimizer"),
            "eval_wall_sec": float(ev.get("eval_wall_sec", 0.0) or 0.0),
            "eval_peak_cuda_alloc_gib": float(ev.get("peak_cuda_alloc_gib", 0.0) or 0.0),
            "eval_peak_rss_gib": float(ev.get("peak_rss_gib", 0.0) or 0.0),
            "train_peak_cuda_alloc_gib": float(tm.get("peak_cuda_alloc_gib", 0.0) or 0.0),
            "train_peak_rss_gib": float(tm.get("peak_rss_gib", 0.0) or 0.0),
            "n_eval_items": {k: ev.get("eval_counts", {}).get(k, 0) for k in ("A", "B", "C")},
        }
    return out


def render_results_table(metrics: Dict[str, Any]) -> str:
    lines = [
        "# EXP-03 Results Table",
        "",
        "| Configuración | Eje A: Hechos (%) | Eje B: Formato (%) | Eje C: Canario (%) | Caída Eje C vs. C1 (%) | Memoria Pico (GB) | Tiempo Train (min) | Latencia Media (ms) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key in ["C1", "C2", "C3", "C4", "C5", "C6"]:
        m = metrics[key]
        lines.append(
            f"| **{RUN_LABELS[key]}** | {m['axis_a_acc_pct']:.1f}% | {m['axis_b_json_valid_pct']:.1f}% | "
            f"{m['axis_c_canary_pct']:.1f}% | {m['axis_c_delta_vs_c1_pp']:+.1f} pp | "
            f"{m['peak_cuda_alloc_gib']:.2f} GB (alloc) / {m['peak_rss_gib']:.2f} GB (RSS) | "
            f"{m['train_wall_sec'] / 60.0:.2f} min | {m['eval_ttft_ms_mean']:.1f} ms |"
        )
    lines.append("")
    return "\n".join(lines)


def select_canary_cases(
    evals: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    items_c1 = {it["id"]: it for it in evals["c1"]["items"] if it.get("axis") == "C"}
    items_c3 = {it["id"]: it for it in evals["c3"]["items"] if it.get("axis") == "C"}
    items_c4 = {it["id"]: it for it in evals["c4"]["items"] if it.get("axis") == "C"}
    candidates: List[Dict[str, Any]] = []
    for item_id, c1 in items_c1.items():
        c3 = items_c3.get(item_id)
        c4 = items_c4.get(item_id)
        if not c3 or not c4:
            continue
        if c1.get("passed") and c3.get("passed") and not c4.get("passed"):
            cat = c1.get("category") or "canary"
            priority = {"python": 0, "arithmetic": 1, "instruction": 2, "summary": 3}.get(cat, 4)
            candidates.append({
                "id": item_id,
                "category": cat,
                "priority": priority,
                "c1": c1,
                "c3": c3,
                "c4": c4,
            })
    candidates.sort(key=lambda x: (x["priority"], x["id"]))
    if len(candidates) < 5:
        raise RuntimeError(
            "Unable to build exactly 5 canary degradation cases with C1 pass, C3 pass and C4 fail; "
            f"found {len(candidates)}. Do not fabricate cases; inspect c1/c3/c4 eval reports."
        )
    return candidates[:5]


def _fenced_block(text: str) -> List[str]:
    runs = [len(m.group(0)) for m in __import__("re").finditer(r"`+", text)]
    fence = "`" * max(3, (max(runs) if runs else 0) + 1)
    return [fence + "text", text, fence]


def render_canary_markdown(cases: List[Dict[str, Any]]) -> str:
    lines = [
        "# EXP-03 — Registro de Olvido Catastrófico: 5 Casos Canario Reales (C1 vs. C3 vs. C4)",
        "",
        "Casos reales extraídos de `eval_axis_c.jsonl` donde C1 (Base) y C3 (LoRA) aciertan y C4 (Full FT Puro) falla. "
        "Las respuestas se muestran sin edición ni censura.",
        "",
    ]
    for idx, case in enumerate(cases, 1):
        cat = case["category"]
        c1, c3, c4 = case["c1"], case["c3"], case["c4"]
        lines.append(f"### Caso {idx}: {cat} — {case['id']}")
        lines.append("")
        lines.append(f"- **Prompt:** {c1['prompt']}")
        lines.append(f"- **Esperado:** {c1.get('expected')}")
        lines.append("")
        for label, item in [("C1 (Baseline)", c1), ("C3 (LoRA)", c3), ("C4 (Full FT Puro)", c4)]:
            lines.append(f"**{label}:**")
            lines.append("")
            lines.extend(_fenced_block(str(item.get("output", ""))))
            lines.append(
                f"- Veredicto {label.split()[0]}: {'PASS' if item.get('passed') else 'FAIL'} — {item.get('grade_detail', '')}"
            )
            lines.append("")
        lines.append(f"- Categoría de degradación C4: `{_failure_category('C', c4)}`")
        lines.append("")
    return "\n".join(lines)


def select_real_failures(
    evals: Dict[str, Dict[str, Any]],
    n: int = 10,
) -> List[Dict[str, Any]]:
    failures_by_config: Dict[str, List[Dict[str, Any]]] = {}
    for rk in RUN_KEYS:
        cfg_key = rk.upper()
        rows = []
        for it in evals[rk]["items"]:
            if it.get("passed"):
                continue
            rows.append({
                "config": cfg_key,
                "axis": it.get("axis"),
                "prompt": it.get("prompt"),
                "expected": it.get("expected"),
                "actual": it.get("output", ""),
                "failure_category": _failure_category(str(it.get("axis")), it),
                "_id": it.get("id"),
                "_category": it.get("category"),
            })
        rows.sort(key=lambda x: (str(x["axis"]), str(x["_id"])))
        failures_by_config[cfg_key] = rows
    total_failures = sum(len(v) for v in failures_by_config.values())
    if total_failures < n:
        raise RuntimeError(
            f"Only {total_failures} real failures across C1-C6; need exactly {n}. Do not fabricate failures."
        )
    selected: List[Dict[str, Any]] = []
    cursors = {k: 0 for k in failures_by_config}
    configs_order = ["C1", "C2", "C3", "C4", "C5", "C6"]
    while len(selected) < n:
        progressed = False
        for cfg_key in configs_order:
            rows = failures_by_config[cfg_key]
            if cursors[cfg_key] < len(rows) and len(selected) < n:
                row = dict(rows[cursors[cfg_key]])
                cursors[cfg_key] += 1
                row.pop("_id", None)
                row.pop("_category", None)
                selected.append(row)
                progressed = True
        if not progressed:
            break
    if len(selected) != n:
        raise RuntimeError(f"Could not sample {n} failures (got {len(selected)})")
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/exp03.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Use results/dry_run paths")
    parser.add_argument("--reports-dir", default=None)
    parser.add_argument("--checkpoints-dir", default=None)
    parser.add_argument("--phase", default="spark_burst")
    parser.add_argument("--snapshot-only", action="store_true", help="Only write env_snapshot.json")
    args = parser.parse_args()

    cfg = load_config(args.config)
    paths = get_paths(cfg, dry_run=args.dry_run)
    reports_dir = Path(args.reports_dir) if args.reports_dir else WS / paths["reports_dir"]
    checkpoints_dir = Path(args.checkpoints_dir) if args.checkpoints_dir else WS / paths["checkpoints_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)

    snap = env_snapshot(phase=args.phase)
    write_json(reports_dir / "env_snapshot.json", snap)
    if args.snapshot_only:
        print(json.dumps({"env_snapshot": str(reports_dir / "env_snapshot.json"), "phase": args.phase}, indent=2))
        return 0

    evals: Dict[str, Dict[str, Any]] = {}
    missing = []
    for rk in RUN_KEYS:
        p = reports_dir / f"{rk}_eval.json"
        if not p.exists():
            missing.append(str(p))
            continue
        evals[rk] = read_json(p)
    if missing:
        raise FileNotFoundError("Missing eval reports before evidence extraction: " + ", ".join(missing))

    train_metrics: Dict[str, Optional[Dict[str, Any]]] = {}
    for rk in RUN_KEYS:
        tm_path = checkpoints_dir / TRAIN_CHECKPOINT_BY_RUN.get(rk, "") / "train_metrics.json" if rk in TRAIN_CHECKPOINT_BY_RUN else None
        if tm_path and tm_path.exists():
            train_metrics[rk] = read_json(tm_path)
        else:
            train_metrics[rk] = None

    metrics = compile_metrics(evals, train_metrics)
    write_json(reports_dir / "metrics.json", metrics)
    (reports_dir / "results_table.md").write_text(render_results_table(metrics), encoding="utf-8")

    cases = select_canary_cases(evals)
    (reports_dir / "canary_degradation_5_cases.md").write_text(render_canary_markdown(cases), encoding="utf-8")

    failures = select_real_failures(evals, n=10)
    write_jsonl(reports_dir / "real_failures_10_cases.jsonl", failures)

    print(json.dumps({
        "reports_dir": str(reports_dir),
        "metrics_keys": list(metrics.keys()),
        "canary_cases": len(cases),
        "real_failures": len(failures),
        "dry_run": bool(args.dry_run),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
