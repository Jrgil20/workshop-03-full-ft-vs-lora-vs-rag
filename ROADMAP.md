# Roadmap de Ejecución — EXP-03 — Full Fine-Tuning vs. LoRA vs. RAG y Olvido Catastrófico

> **Prioridad sugerida en la serie:** Alta (recomendado cerrar primero junto a EXP-05)  
> **Estado actual:** Cold Staging completado (`results/dry_run_report.json` presente). Pendiente de ejecución real en GPU (DGX Spark) y cierre de portafolio.  
> **Referencias:** [`STATUS.md`](STATUS.md) · [`spark-implementation-plan.md`](spark-implementation-plan.md)

## Checklist para salir de Cold Staging

- [ ] Resolver el smoke test pendiente de `bitsandbytes` (`Linear4bit` con `.cuda()`) antes de C4/C5.
- [ ] Ejecutar las corridas C1–C6 (incluyendo replay C5 con `alpaca-cleaned`) sobre Aetheris-V en DGX Spark.
- [ ] Generar tablas y gráficas comparativas de retención vs. olvido catastrófico en `results/`.
- [ ] Actualizar `STATUS.md` y `README.md` con conclusiones empíricas de portada para portafolio.
- [ ] Añadir archivo `LICENSE` en la raíz.
