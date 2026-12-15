# STATUS — EXP-03 (`workshop-03-full-ft-vs-lora-vs-rag`)

Fecha: 2026-12-15. Estado: **pausado en Cold Staging; NO ejecutado en DGX Spark; sin dry-run final.**

## Objetivo
Full fine-tuning vs LoRA vs RAG y olvido catastrófico sobre corpus ficticio cerrado Aetheris-V, con C1–C6 y replay C5 (300 pares `alpaca-cleaned`).

## Contenido preservado en este repo
- `README.md`, `spark-implementation-plan.md`, `configs/exp03.yaml`
- `src/exp03_common.py`, `src/exp03_domain.py`, `src/aetheris_data.py`, `src/graders.py`
- Pendientes: manual `aetheris_v_manual.md` y splits JSONL (2,000 train_ab; 1,200 format; eval 100+100+50), replay 300 `alpaca-cleaned`, índice RAG, scripts 01–06 de entrenamiento/evaluación/evidencia, dry-runs CPU, `requirements.lock`.

## Decisiones pre-aprobadas
- Replay C5: 300 pares de `alpaca-cleaned` preparados localmente.
- Fallback si `bitsandbytes` 8-bit AdamW falla: `adafactor` en Qwen3-4B → `Qwen2.5-Coder-1.5B-Instruct` + `adamw_torch`.
- Puerta C1: Eje A ≤ 2.0% y Eje C ≥ 75.0% antes de entrenar.

## Hallazgos del entorno (Spark)
- Spark sin Internet; pesos BF16 de Qwen3-4B en `/home/ucab-spark1/models/qwen3-4b-instruct`; Qwen2.5-Coder-1.5B cacheado.
- `llama-server` en `~/llama.cpp/build/bin/llama-server`; reranker GGUF cacheado en `~/models/reranker/bge-reranker-v2-m3-Q4_K_M.gguf`.
- El wheelhouse offline aún no incluye `faiss-cpu` ni `sentence-transformers` (usar fallback numpy/TF-IDF o agregarlos luego).
- Smoke test `bitsandbytes` quedó **inconcluso** (error de inicialización de `Linear4bit`; reintentar con `.cuda()`).
- Puerto asignado: `127.0.0.1:8103`.

## Próximos pasos
1. Generar manual y splits Aetheris-V; descargar/preparar 300 pares replay; auditar G1/G2 y fuga.
2. Implementar scripts 01–06 y probar graders + RAG + masking en CPU.
3. Fijar `requirements.lock` y validar smoke 8-bit antes de C4/C5.

## Actualización (cierre Cold Staging)

Cold Staging completado: scripts, datasets auditados, `requirements.lock` y `results/dry_run_report.json` presentes. Dry-run CPU/mock ejecutado; NO hubo ejecución real en Spark. Próximo paso: Hot Burst en `dgx-spark` cuando se retome.
