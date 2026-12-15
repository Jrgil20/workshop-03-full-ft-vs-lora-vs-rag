# EXP-03 Implementation (Cold Staging)

## Layout

- `configs/exp03.yaml` — single source of truth (model names/paths, LRs, LoRA r=16/alpha=32, batch, RAG, seeds, paths, run map C1..C6).
- `src/exp03_domain.py` — closed fictional Aetheris-V components (10), error codes (15), directives (10), Pydantic Eje B schemas.
- `src/aetheris_data.py` — deterministic manual renderer, split generators, alpaca-cleaned replay preparation.
- `src/graders.py` — Eje A deterministic key/code grader, Eje B strict JSON + Pydantic validator, Eje C canary graders (arithmetic, Python AST/exec sandbox, summary, instruction).
- `src/retrieval.py` — section-aware 300-token/50-overlap chunker, TF-IDF numpy fallback, transformers mean-pooled e5 embedder, FAISS or numpy index, optional reranker on `127.0.0.1:8103`.
- `src/train_core.py` — deterministic training loop (assistant-only `labels=-100` masking, cosine+5% warmup, grad clip, early stop on 2 eval_loss increases, telemetry).
- `src/01_generate_and_audit_data.py` — generate/audit corpus and splits (Gate 1/Gate 2/dedup/masking proof).
- `src/02_build_rag_index.py` — build `data/rag_index/` and check top-k=3 recall on Eje A.
- `src/03_train_lora.py` — C3 (`train_ab.jsonl`) / C6 (`train_format_only.jsonl`) LoRA all-linear.
- `src/04_train_full_ft.py` — C4 (`train_ab.jsonl`) / C5 (+15% replay) Full FT with `--optimizer bnb8bit|adafactor|adamw_torch` and auto fallback chain.
- `src/05_eval_suite.py` — deterministic `temp=0.0`/greedy `seed=42` evaluation of C1..C6 with TTFT/tok/s and peak CUDA/RSS logging; C1 hard gate (Eje A <= 2%, Eje C >= 75%).
- `src/06_extract_evidence.py` — metrics.json (C1..C6 schema), results_table.md, exactly 5 canary degradation cases (C1 vs C3 vs C4), exactly 10 real failures across C1..C6, env_snapshot.json.
- `src/build_tiny_fixture.py` + `src/run_cpu_dry_run.py` — tiny random Qwen3 CPU fixture and full dry-run report.
- `tests/test_exp03.py` — unit tests (graders, masking, early stopping, chunking, evidence extraction).

## Model resolution

`resolve_model_ref(cfg, override)` uses: `--model-path` flag → `configs/exp03.yaml` local dir `/home/ucab-spark1/models/qwen3-4b-instruct` if `config.json` exists → else `Qwen/Qwen3-4B-Instruct-2507` HF id with `local_files_only: true`.

Full FT optimizer fallback chain (config `full_ft.optimizer_fallbacks`, disable with `--no-auto-fallback`):
1. `--optimizer bnb8bit` on Qwen3-4B (default config)
2. `adafactor` on Qwen/Qwen3-4B-Instruct-2507
3. `adamw_torch` on Qwen/Qwen2.5-Coder-1.5B-Instruct

No code edits needed: `--optimizer ...` and `--model-path ...` override config.

## Spark burst commands (per plan)

```bash
cd ~/lab-ia-local/exp-03
source .venv/bin/activate
export PYTHONHASHSEED=42 CUBLAS_WORKSPACE_CONFIG=:4096:8

python src/01_generate_and_audit_data.py --config configs/exp03.yaml --audit-only
python src/02_build_rag_index.py --config configs/exp03.yaml
python src/05_eval_suite.py --config configs/exp03.yaml --run c1   # hard gate
python src/05_eval_suite.py --config configs/exp03.yaml --run c2
python src/03_train_lora.py --config configs/exp03.yaml --run c3
python src/05_eval_suite.py --config configs/exp03.yaml --run c3
python src/03_train_lora.py --config configs/exp03.yaml --run c6
python src/05_eval_suite.py --config configs/exp03.yaml --run c6
python src/04_train_full_ft.py --config configs/exp03.yaml --run c4
python src/05_eval_suite.py --config configs/exp03.yaml --run c4
python src/04_train_full_ft.py --config configs/exp03.yaml --run c5
python src/05_eval_suite.py --config configs/exp03.yaml --run c5
python src/06_extract_evidence.py --config configs/exp03.yaml --phase spark_burst
```

Optional reranker (only if using cached GGUF on authorized port):
```bash
~/llama.cpp/build/bin/llama-server -m ~/models/reranker/bge-reranker-v2-m3-Q4_K_M.gguf \
  --host 127.0.0.1 --port 8103 --reranking -ngl 99 -c 16384 -np 1
# then set rag.reranker.enabled: true in config or pass --rerank to 05_eval_suite.py
```

## CPU cold-staging dry-run

```bash
export HF_HOME=/tmp/opencode/hf-cache  # cache outside repo
/tmp/opencode/staging-venv/bin/python src/run_cpu_dry_run.py
```
Writes `results/dry_run_report.json` (all checks marked `dry_run: true`). Tiny fixture scores are code-path checks, not final metrics.
