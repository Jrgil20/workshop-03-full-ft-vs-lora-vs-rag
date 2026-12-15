# EXP-03 Implementation Plan — NVIDIA DGX Spark (`dgx-spark`)

**Experiment:** Full Fine-Tuning vs. LoRA vs. RAG & Catastrophic Forgetting (`EXP-03`)  
**Target Host:** `dgx-spark` (`spark-0fbc`, NVIDIA GB10 Grace Blackwell, CUDA 13.0, `aarch64`)  
**Memory Ceiling:** `<= 60 GiB` peak unified memory (`67 GiB` measured available while shared with active tenant)  
**Assigned Local Port:** `127.0.0.1:8103` (off-limits: `8080`, `8084`, `8085`, `8086`, `8090`)

---

## 1. Summary & Feasibility Verdict

| Dimension | Assessment |
| :--- | :--- |
| **Verdict** | **FEASIBLE WITH DOWNSCALE** (original 7B–8B Full FT spec is **INFEASIBLE** while shared; downscaled 4B Full FT with 8-bit AdamW + gradient checkpointing fits cleanly at `~34 GiB`) |
| **Blocking Constraint** | Live `dgx-spark` survey (`2026-12-15`) shows `67 GiB` available RAM (`~47.2 GiB` used by another tenant's `lora_venv` job, `0 GiB` swap). Safe ceiling is **`<= 60 GiB`**. |
| **Why Original 7B–8B Fails** | 7B–8B Full FT in BF16 + FP32 AdamW consumes `~88 GiB` (spec template itself estimates `68.2–71.0 GiB` for C4/C5) — guaranteed OOM under the `67 GiB` available ceiling. |
| **Primary Adaptation** | Use cached **`Qwen/Qwen3-4B-Instruct-2507`** (4.0B params, already in `~/.cache/huggingface/hub/`, inside the spec's 3B–8B SLM range) + `gradient_checkpointing=True` + 8-bit AdamW (`adamw_bnb_8bit` / `torchao` fallback). Peak memory across C1–C6: **`12–36 GiB`**. |
| **Contingency Fallback** | If 8-bit optimizer wheels fail on `aarch64` + CUDA 13.0 or tenant usage rises further, fall back to cached **`Qwen/Qwen2.5-Coder-1.5B-Instruct`** with standard `adamw_torch` + gradient checkpointing (`~28 GiB` peak for Full FT). |
| **Runtime Stack** | Native `python3 -m venv` (`~/lab-ia-local/exp-03/.venv`) + PyTorch CUDA `aarch64` + `transformers`/`peft`/`trl` + `faiss-cpu`. Zero Docker (permission denied on `docker.sock`). |

---

## 2. Scale Adjustments vs. Spec

| Parameter | Original Spec | Spark Plan Adjustment | Technical Rationale |
| :--- | :--- | :--- | :--- |
| **Base Model** | 7B–8B (Qwen 2.5 7B / Llama 3.1 8B) or 3B–4B on constrained HW | **`Qwen/Qwen3-4B-Instruct-2507`** (cached on disk); fallback **`Qwen/Qwen2.5-Coder-1.5B-Instruct`** (cached) | Eliminates multi-GB download; stays inside 3B–8B SLM band; keeps C4/C5 Full FT `< 36 GiB` (`<= 60 GiB` ceiling). |
| **C4 / C5 Optimizer** | Standard FP32 `AdamW` (~16–18 B/param -> ~72 GiB on 4B) | **8-bit AdamW** (`adamw_bnb_8bit`; fallback `torchao` `AdamW8bit` or `adafactor`) + **`gradient_checkpointing=True`** | Cuts optimizer state from `~32 GiB` to `~8.5 GiB` on 4B, dropping Full FT peak from `~72 GiB` to **`~34 GiB`** with equivalent convergence. |
| **Micro-Batch & Seq Len** | Effective batch = 16, BF16 | `per_device_train_batch_size=1`, `gradient_accumulation_steps=16` (eff. batch = 16), `max_seq_length=1024`, BF16 | Preserves exact effective batch size (16) while capping activation memory to `~3–4 GiB`. |
| **Learning Rates & Schedule** | C3: `1.5e-4`; C4/C5: `2.0e-5` (hard cap `<= 5e-5`), cosine, 5% warmup, 3 epochs | **Unchanged** (`1.5e-4` LoRA, `2.0e-5` Full FT, cosine, 5% warmup, 3 epochs, `max_grad_norm=1.0`, early stop on 2 consecutive `eval_loss` increases) | Preserves scientific validity of Full FT vs. LoRA comparison; enforces QLoRA Guardrails Gate 3 (`alpha/r = 32/16 = 2.0 <= 2.0`). |
| **Inference Engine** | vLLM / SGLang | **Native PyTorch `transformers`** (`bfloat16`, SDPA, static KV cache, `do_sample=False`, `temperature=0.0`, `top_p=1.0`, `seed=42`) | Avoids `aarch64` + CUDA 13.0 vLLM build issues and extra memory overhead; guarantees 100% tokenization/template parity across C1–C6. |
| **RAG Index & Reranker (C2, C6)** | Dense retrieval (`top-k=3`, cosine) via FAISS / ChromaDB | **`faiss-cpu`** (`IndexFlatIP` on L2-normalized embeddings) + lightweight `sentence-transformers` embedder (`intfloat/multilingual-e5-small` or `all-MiniLM-L6-v2`), retrieving `top-k=6` -> optional rerank to `top-k=3` via cached **`~/models/reranker/bge-reranker-v2-m3-Q4_K_M.gguf`** served by `~/llama.cpp/build/bin/llama-server` on `127.0.0.1:8103` | Reuses cached local reranker GGUF (`~0.6 GiB`); keeps RAG overhead `< 2.5 GiB` while remaining faithful to dense `top-k=3` injection. |
| **Dataset Splits** | 2,000 train (A+B), +300 replay (C5), 100 Eje A, 100 Eje B, 50 Eje C | **Unchanged** (2,000 train = 1,000 A + 1,000 B; C5 = 2,000 + 300 OpenHermes/Alpaca replay; C6 = 1,000 B + 200 context-grounded format pairs; eval = 100 A + 100 B + 50 C) | Matches spec statistical power; adds QLoRA Gate 1 (`top-3-word prefix <= 10%`), Gate 2 (multi-turn cadence / length variance 20–250 tokens), and strict `train ∩ val = ∅` dedup. |

---

## 3. Environment Setup

- **Workspace Root:** `~/lab-ia-local/exp-03/` (strictly isolated; never touch `~/lora_venv` or other tenant folders).
- **Python Environment:** Native `/usr/bin/python3` (`3.12.3`) -> `python3 -m venv ~/lab-ia-local/exp-03/.venv` (no Docker, no `conda`, no `uv`).
- **CUDA Path:** Prepend `/usr/local/cuda-13.0/bin` to `PATH` and `/usr/local/cuda-13.0/lib64` to `LD_LIBRARY_PATH` in session shell.
- **Core Packages (pinned via `pip freeze > requirements.lock` after smoke check):**
  - `torch` (`aarch64` CUDA 12.8+/13.0 wheel verified via `torch.cuda.is_available()` and `torch.cuda.is_bf16_supported()`)
  - `transformers>=4.51.0` (required for `Qwen3` architecture support), `accelerate`, `peft`, `trl`, `datasets`, `pydantic>=2.0`
  - `bitsandbytes` (verify `adamw_bnb_8bit` on `aarch64` GB10; if unsupported, install `torchao` or fall back to `adafactor` / 1.5B)
  - `faiss-cpu`, `sentence-transformers`, `datasketch` (MinHash dedup), `psutil`, `pynvml`
- **Determinism Configuration (shared across every script):**
  - `PYTHONHASHSEED=42`, `CUBLAS_WORKSPACE_CONFIG=:4096:8`
  - `random.seed(42)`, `np.random.seed(42)`, `torch.manual_seed(42)`, `torch.cuda.manual_seed_all(42)`, `transformers.set_seed(42)`
  - Canonical chat template via `tokenizer.apply_chat_template(..., tokenize=False, add_generation_prompt=True)` kept identical across training and evaluation; prompt tokens masked with `labels = -100` (`assistant_only_loss=True`).

---

## 4. Directory Layout & Scripts

All paths relative to `~/lab-ia-local/exp-03/`:

| Path | Single Responsibility |
| :--- | :--- |
| `.venv/` | Isolated Python 3.12 virtualenv for EXP-03 only. |
| `requirements.lock` | Frozen `pip freeze` output captured before the first Spark run. |
| `configs/exp03.yaml` | Single source of truth for model ID, seeds, LRs, LoRA `r`/`alpha`, batch sizes, paths, and port `8103`. |
| `data/corpus/aetheris_v_manual.md` | Closed synthetic 15-page equivalent manual (10 fictional components, 15 `ERR-AETH-*` codes, mitigations; zero real-world entities). |
| `data/splits/` | Immutable JSONL files: `train_ab.jsonl` (2,000), `train_replay.jsonl` (300), `train_format_only.jsonl` (1,200), `eval_axis_a.jsonl` (100), `eval_axis_b.jsonl` (100), `eval_axis_c.jsonl` (50). |
| `data/rag_index/` | Serialized `faiss.index` + `chunks.jsonl` (chunked `aetheris_v_manual.md`, 300 tokens, 50-token overlap). |
| `scripts/01_generate_and_audit_data.py` | Generates/validates Aetheris-V corpus & JSONL splits; enforces Gate 1 (`top-3 prefix <= 10%`), Gate 2 (length/turn diversity), and `train ∩ val = ∅` dedup. |
| `scripts/02_build_rag_index.py` | Chunks corpus, computes dense embeddings, builds `faiss-cpu` `IndexFlatIP`, and runs top-k=3 retrieval sanity checks (optionally calling `127.0.0.1:8103` reranker). |
| `scripts/03_train_lora.py` | Trains C3 (all-linear LoRA on `train_ab.jsonl`) and C6 (all-linear LoRA on `train_format_only.jsonl`) with assistant-only loss masking, eval-loss early stopping, and peak RAM telemetry. |
| `scripts/04_train_full_ft.py` | Trains C4 (`train_ab.jsonl`) and C5 (`train_ab.jsonl` + 15% `train_replay.jsonl`) in BF16 with 8-bit AdamW + gradient checkpointing, `lr=2e-5`, and peak RAM telemetry. |
| `scripts/05_eval_suite.py` | Runs deterministic (`temp=0.0`, `seed=42`) evaluation of C1–C6 across Eje A (exact factual key/code match), Eje B (Pydantic JSON validation), and Eje C (canary grading + Python AST/exec sandbox), logging TTFT and tok/s. |
| `scripts/06_extract_evidence.py` | Compiles `metrics.json`, summary Markdown table, **5 side-by-side canary degradation cases** (C1 vs. C3 vs. C4), and **10 uncensored real failure cases**. |
| `artifacts/checkpoints/` | Saved LoRA adapters (`c3_lora`, `c6_lora_format`) and Full FT weights (`c4_full_ft`, `c5_full_ft_replay`). |
| `artifacts/reports/` | `metrics.json`, `results_table.md`, `canary_degradation_5_cases.md`, `real_failures_10_cases.jsonl`, `env_snapshot.json`. |

---

## 5. Run Matrix

All runs use **`Qwen/Qwen3-4B-Instruct-2507`** (BF16, `max_seq_len=1024`, effective batch = 16, `seed=42`). Peak memory budgets include weights, gradients, optimizer states, activations, KV cache, and PyTorch allocator overhead, strictly **`<= 60 GiB`**.

| Run ID | Config | Train Data (Steps) | Precision / Optimizer | Est. Peak Unified Mem | Est. Wall Time (Dedicated / Shared*) | Output Artifact |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **C1** | Baseline Zero-Shot | None (0 steps) | BF16 inference | `~12 GiB` | `10 min / 18 min` | `c1_eval.json` |
| **C2** | RAG Only (`top-k=3`) | Index build only | BF16 + `faiss-cpu` (+ optional `bge-reranker` Q4 on `:8103`) | `~15 GiB` | `12 min / 22 min` | `c2_eval.json` |
| **C3** | LoRA Only (`r=16, α=32`, all-linear) | 2,000 A+B (375 steps) | BF16 + `adamw_torch` (adapters) + grad ckpt | `~18 GiB` | `25 min / 45 min` | `c3_lora/`, `c3_eval.json` |
| **C4** | Full Fine-Tuning (Pure) | 2,000 A+B (375 steps) | BF16 + `adamw_bnb_8bit` + grad ckpt (`lr=2e-5`) | **`~34 GiB`** | `55 min / 95 min` | `c4_full_ft/`, `c4_eval.json` |
| **C5** | Full FT + 15% Data Replay | 2,300 A+B+Replay (432 steps) | BF16 + `adamw_bnb_8bit` + grad ckpt (`lr=2e-5`) | **`~35 GiB`** | `65 min / 110 min` | `c5_full_ft_replay/`, `c5_eval.json` |
| **C6** | Hybrid (LoRA Format + RAG) | 1,200 Format (225 steps) + RAG | BF16 + `adamw_torch` (adapters) + `faiss-cpu` | `~18 GiB` (train) / `~16 GiB` (eval) | `25 min / 45 min` | `c6_lora_format/`, `c6_eval.json` |

*\*Shared estimate assumes active tenant GPU contention (~96% util observed at survey time). Total Spark burst time: ~3.2 h dedicated / ~5.6 h shared — split into three `<= 2 h` sessions.*

---

## 6. Execution Order (Cold Staging, Hot Burst)

### Phase 0 — Cold Staging (Local Laptop, CPU-Only, Offline)
1. Author `configs/exp03.yaml` and all 6 scripts locally; run unit tests on Pydantic Eje B validators, Eje A deterministic grader, Eje C Python AST/unit-test grader, and `assistant_only_loss` masking on dummy tensors.
2. Generate `aetheris_v_manual.md` and all JSONL splits (`data/splits/`); run `01_generate_and_audit_data.py` until Gate 1 (`top-3 prefix <= 10%`), Gate 2 (diversity), and `train ∩ val = ∅` pass with exit code `0`.
3. Dry-run `02_build_rag_index.py` on CPU to verify chunking and `top-k=3` retrieval recall (`>= 95%` gold-chunk hit rate on Eje A).
4. Commit clean staging snapshot to git and record commit hash.

### Phase 1 — Hot Burst on `dgx-spark` (Split into <= 2 h Sessions)
- **Session 1 (~1.5–2.0 h): Setup + Fast Configs (C1, C2, C3, C6)**
  1. Check live headroom (`free -h`, `nvidia-smi`); abort/defer if available RAM `< 45 GiB`.
  2. Create `~/lab-ia-local/exp-03/.venv`, install pinned deps, verify `torch.cuda`, `Qwen3-4B` local cache hit, and 8-bit optimizer smoke test (10 steps); export `requirements.lock`.
  3. Run `C1` eval first — **HARD STOP GATE**: verify `Eje A <= 2.0%` (zero contamination) and `Eje C >= 75.0%` before spending training compute.
  4. Build RAG index (`02_build_rag_index.py`) and evaluate `C2`.
  5. Train & evaluate `C3` (LoRA) and `C6` (LoRA-format + RAG).
- **Session 2 (~1.5–2.0 h): Full Fine-Tuning Pure (C4)**
  1. Re-verify `free -h` (`>= 45 GiB` available).
  2. Run `04_train_full_ft.py --config c4` with 50-step checkpointing and continuous memory logging; evaluate `C4` (`05_eval_suite.py`).
  3. Verify Eje C canary degradation appears cleanly (not NaN/gibberish collapse from LR bug).
- **Session 3 (~1.5–2.0 h): Full FT + Data Replay (C5) + Packaging**
  1. Re-verify `free -h` (`>= 45 GiB` available).
  2. Run `04_train_full_ft.py --config c5` and evaluate `C5`.
  3. Run `06_extract_evidence.py` to compile `metrics.json`, 5 side-by-side canary degradation cases, and 10 real failure cases.
  4. Shut down any temporary `llama-server` on `127.0.0.1:8103` cleanly (normal process exit / `SIGINT` on own PID only) and pull `artifacts/reports/` back to laptop.

### Phase 2 — Post-Lab Offline Audit (Local Laptop)
1. Execute the 5-minute Human Audit Checklist from the Master Guide (loss curves, loss masking proof, zero leakage, canary degradation authenticity, template consistency, memory bounds).
2. Answer the 4 architectural decision questions in EXP-03 §6 backed strictly by measured `metrics.json` values.

---

## 7. Telemetry & Artifacts (Delegation Contract)

Every artifact below is mandatory for acceptance under Master Guide §6 and EXP-03 §4:

| Artifact | Required Schema / Content |
| :--- | :--- |
| `artifacts/reports/metrics.json` | Per-config (`C1..C6`): `axis_a_acc_pct`, `axis_b_json_valid_pct`, `axis_c_canary_pct`, `axis_c_delta_vs_c1_pp`, `train_loss_series`, `eval_loss_series`, `peak_cuda_alloc_gib`, `peak_rss_gib`, `train_wall_sec`, `eval_ttft_ms_mean`, `eval_decode_tok_s_mean`, `seed`, `git_commit`, `model_id`. |
| `artifacts/reports/canary_degradation_5_cases.md` | **Exactly 5 real side-by-side canary responses** (`C1` vs. `C3` vs. `C4`) from Eje C showing concrete C4 degradation (broken Python syntax, elementary arithmetic/logic error, or unprompted Aetheris-V leakage) while C1/C3 succeed. |
| `artifacts/reports/real_failures_10_cases.jsonl` | **Exactly 10 uncensored real failure records** sampled across C1–C6 (`config`, `axis`, `prompt`, `expected`, `actual`, `failure_category`). |
| `artifacts/reports/data_audit.json` | Gate 1 top-3-word prefix %, Gate 2 length distribution & multi-turn %, MinHash/exact `train ∩ val = 0` proof, and C1 zero-contamination check. |
| `requirements.lock` + `env_snapshot.json` | Exact `pip freeze`, `git rev-parse HEAD`, PyTorch/CUDA/driver version, and pre-run `free -h` snapshot. |

---

## 8. Acceptance Checks Mapped to Hypotheses

| Hypothesis | Operational Definition | Exact Pass Threshold | Fail / Invalidate Condition |
| :--- | :--- | :--- | :--- |
| **H0 (Corpus Control)** | Closed Aetheris-V corpus has zero pretraining leakage; base model is competent. | `C1 Eje A <= 2.0%` (target `0.0%`) **AND** `C1 Eje C >= 75.0%` **AND** `train ∩ val = 0`. | `C1 Eje A > 2.0%` -> corpus contaminated; halt and regenerate corpus before training. |
| **H1 (Functional Dissociation: C2 vs. C3)** | RAG dominates new facts (Eje A); LoRA dominates strict schema adherence (Eje B). | `(C2_A - C3_A) >= +20.0 pp` **AND** `(C3_B - C2_B) >= +30.0 pp`. | Neither separation holds -> audit RAG chunk recall or LoRA loss masking. |
| **H2 (LoRA Implicit Regularization: C3 vs. C4)** | Full FT induces severe catastrophic forgetting on Eje C; LoRA preserves base skills. | `(C4_C - C1_C) <= -20.0 pp` **AND** `|C3_C - C1_C| <= 8.0 pp` **AND** `5/5` verified C4 canary degradation cases (not NaN/empty output). | `C4` outputs gibberish/NaN -> LR too high or grad clip missing; `C4` drop `< 5 pp` -> verify all weights were unfrozen (`requires_grad=True`). |
| **H3 (Data Replay Mitigation: C5 vs. C4)** | 15% general replay restores majority of Eje C retention without breaking Eje B. | `C5` recovers `>= 60%` of C4's Eje C loss (`|C5_C - C1_C| <= 15.0 pp`) **AND** `C5_B >= 90.0%` **AND** `|C5_A - C4_A| <= 5.0 pp`. | `C5` fails to recover Eje C -> verify replay data diversity and loss masking on replay samples. |
| **H4 (Hybrid Dominance: C6)** | LoRA (format) + RAG (facts) achieves best joint `(A, B, C)` tradeoff within SLM budget. | `C6_A >= 85.0%` **AND** `C6_B >= 92.0%` **AND** `|C6_C - C1_C| <= 8.0 pp` **AND** `peak_mem <= 20 GiB`. | `C6_A < C2_A - 5 pp` -> LoRA overfit to ignore retrieved context; verify C6 training includes context-grounded format pairs. |
| **HW & Guardrail Gate** | Safe execution on shared Spark + QLoRA guardrails. | Every run `peak_unified_mem <= 60 GiB`; `top3_prefix <= 10.0%`; `alpha/r <= 2.0`; `eval_loss` early-stop active; 5-turn E2E sanity check passes on C3/C6. | Any OOM, >60 GiB spike, or guardrail violation invalidates run. |

---

## 9. Risks & Mitigations

| Risk | Severity | Trigger / Detection | Concrete Mitigation |
| :--- | :--- | :--- | :--- |
| **Shared-Tenant Memory Contention (OOM)** | High | Another tenant spikes RAM above `60 GiB` used (`free -h` available `< 45 GiB`) during C4/C5. | Pre-flight `free -h` gate before every run; use 8-bit AdamW + gradient checkpointing (`~34 GiB` peak vs. `60 GiB` ceiling); save checkpoints every 50 steps; fall back to cached `Qwen2.5-Coder-1.5B-Instruct` (`~28 GiB`) if needed. |
| **Full FT LR Divergence / Trivial Collapse** | High | `train_loss` spikes or outputs degenerate to repeated tokens / NaNs in C4/C5. | Hard-code `lr=2.0e-5` (assert `lr <= 5e-5`), `warmup_ratio=0.05`, `max_grad_norm=1.0`, BF16 (never FP16), and early stopping if `eval_loss` rises for 2 consecutive eval checkpoints. |
| **8-bit Optimizer Wheel Incompatibility (`aarch64` + CUDA 13.0)** | Medium | `bitsandbytes` fails CUDA kernel load on GB10 during smoke test. | Test 10-step Full FT smoke run in Session 1 before launching C4; fallback chain: (1) `torchao` `AdamW8bit`, (2) `adafactor` (zero momentum buffers, `~22 GiB`), (3) `Qwen2.5-Coder-1.5B-Instruct` with `adamw_torch`. |
| **Corpus Contamination (Eje A Leakage)** | High | `C1 Eje A > 2.0%` because synthetic generator reused real-world terms. | Enforce strict fictional taxonomy (`Aetheris-V`, `ERR-AETH-*`), ban real tech terms in generator prompt, and enforce `C1 Eje A <= 2.0%` as a blocking gate prior to any training. |
| **Synthetic Dataset Mode Collapse ("Disco Rayado")** | Medium | Top-3-word prefix `> 10%` or uniform monologue lengths (`qlora-fine-tuning-guardrails` G1/G2). | Generate with dynamic 3-shot sampling (`temp=0.9`, `top_p=0.92`), enforce 20–250 token length variance and `>= 35%` multi-turn pairs where applicable, and run automated audit gate before training. |
| **Prompt/Template Mismatch or Missing Loss Masking** | High | `eval_loss` diverges or model echoes prompt headers during eval. | Use `tokenizer.apply_chat_template` identically in train/eval; assert `labels == -100` for 100% of prompt tokens on batch 0 unit test; verify `enable_thinking=False` (or non-thinking template) for `Qwen3-4B-Instruct-2507`. |

---

## 10. Commands Cheat-Sheet

> **Safety Rules:** Never use `sudo`, `kill`, `pkill`, or `fuser -k`. Never touch `~/lora_venv`. Never bind to off-limits ports (`8080`, `8084`, `8085`, `8086`, `8090`). Only `127.0.0.1:8103` is authorized for EXP-03.

### 1. Pre-Flight Check & Isolated Venv Setup (on `dgx-spark`)
```bash
# Check available unified memory (require >= 45 GiB available before C4/C5)
free -h && nvidia-smi --query-gpu=name,memory.used,utilization.gpu --format=csv

# Create isolated workspace & virtualenv (zero Docker)
mkdir -p ~/lab-ia-local/exp-03/{configs,data/{corpus,splits,rag_index},scripts,artifacts/{checkpoints,reports}}
export PATH="/usr/local/cuda-13.0/bin:$PATH"
export LD_LIBRARY_PATH="/usr/local/cuda-13.0/lib64:${LD_LIBRARY_PATH:-}"
python3 -m venv ~/lab-ia-local/exp-03/.venv
source ~/lab-ia-local/exp-03/.venv/bin/activate

# Install dependencies & lock environment
pip install --upgrade pip
pip install torch transformers accelerate peft trl datasets pydantic bitsandbytes faiss-cpu sentence-transformers datasketch psutil nvidia-ml-py
pip freeze > ~/lab-ia-local/exp-03/requirements.lock

# Verify CUDA, BF16, and cached Qwen3-4B hit
python -c "import torch, transformers; print(torch.__version__, torch.cuda.is_available(), torch.cuda.is_bf16_supported())"
```

### 2. Data Audit & RAG Index Build
```bash
cd ~/lab-ia-local/exp-03
source .venv/bin/activate
export PYTHONHASHSEED=42

# Gate 1 (prefix <= 10%), Gate 2 (diversity), and train ∩ val = ∅ verification
python scripts/01_generate_and_audit_data.py --config configs/exp03.yaml --audit-only

# Build FAISS CPU index over Aetheris-V manual
python scripts/02_build_rag_index.py --config configs/exp03.yaml
```

### 3. Optional Local Reranker Server (Only if Using Cached `bge-reranker-v2-m3` GGUF)
```bash
# Foreground in a dedicated tmux pane (stop cleanly with Ctrl+C when C2/C6 eval finishes)
~/llama.cpp/build/bin/llama-server \
  -m ~/models/reranker/bge-reranker-v2-m3-Q4_K_M.gguf \
  --host 127.0.0.1 \
  --port 8103 \
  --reranking \
  -ngl 99 \
  -c 16384 \
  -np 1
```

### 4. Execution Sequence (C1 -> C2 -> C3 -> C6 -> C4 -> C5 -> Evidence)
```bash
cd ~/lab-ia-local/exp-03
source .venv/bin/activate
export PYTHONHASHSEED=42 CUBLAS_WORKSPACE_CONFIG=:4096:8

# Session 1: Baseline gate (verify Eje A <= 2.0%), RAG, LoRA, Hybrid
python scripts/05_eval_suite.py --config configs/exp03.yaml --run c1
python scripts/05_eval_suite.py --config configs/exp03.yaml --run c2
python scripts/03_train_lora.py --config configs/exp03.yaml --run c3
python scripts/05_eval_suite.py --config configs/exp03.yaml --run c3
python scripts/03_train_lora.py --config configs/exp03.yaml --run c6
python scripts/05_eval_suite.py --config configs/exp03.yaml --run c6

# Session 2: Full FT Pure (C4) — confirm free -h >= 45 GiB first
free -h
python scripts/04_train_full_ft.py --config configs/exp03.yaml --run c4
python scripts/05_eval_suite.py --config configs/exp03.yaml --run c4

# Session 3: Full FT + 15% Replay (C5) & Final Evidence Bundle
free -h
python scripts/04_train_full_ft.py --config configs/exp03.yaml --run c5
python scripts/05_eval_suite.py --config configs/exp03.yaml --run c5
python scripts/06_extract_evidence.py --config configs/exp03.yaml
```
