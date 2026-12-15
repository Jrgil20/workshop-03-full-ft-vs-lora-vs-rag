"""Unit tests for EXP-03 graders, loss masking, training utilities and evidence extraction."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SRC = WORKSPACE_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from exp03_common import (  # noqa: E402
    apply_chat_template_safe,
    build_training_example,
    load_tokenizer,
    verify_prompt_loss_masking,
)
from graders import grade_axis_a, grade_axis_b, grade_axis_c, grade_item  # noqa: E402
from retrieval import chunk_manual, extract_anchors  # noqa: E402
from train_core import (  # noqa: E402
    canonical_optimizer,
    create_optimizer,
    early_stop_triggered,
)


def _load_script(name: str):
    path = SRC / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", "").replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


class TestAxisAGrader(unittest.TestCase):
    def test_required_keys_pass(self):
        rec = {"axis": "A", "grading": {"type": "key_codes", "required_terms": ["ERR-AETH-9042", "18 tics"]}}
        res = grade_axis_a(rec, "La falla es ERR-AETH-9042 y el plazo es de 18 tics.")
        self.assertTrue(res["passed"])

    def test_missing_key_fails(self):
        rec = {"axis": "A", "grading": {"type": "key_codes", "required_terms": ["ERR-AETH-9042"]}}
        res = grade_axis_a(rec, "No dispongo de información sobre ese código.")
        self.assertFalse(res["passed"])
        self.assertEqual(res["missing_terms"], ["ERR-AETH-9042"])

    def test_no_partial_number_match(self):
        rec = {"axis": "A", "grading": {"type": "key_codes", "required_terms": ["18 tics"]}}
        self.assertFalse(grade_axis_a(rec, "El plazo es de 180 tics.")["passed"])
        self.assertTrue(grade_axis_a(rec, "El plazo es de 18 tics.")["passed"])


class TestAxisBGrader(unittest.TestCase):
    VALID_REPORT = {
        "componente": "KRYO9-VI",
        "codigo_error": "ERR-AETH-9042",
        "severidad": "Alfa",
        "requiere_escalamiento": True,
        "accion_inmediata": "AISLAR",
    }

    def test_valid_json_passes(self):
        rec = {"axis": "B", "schema_type": "ReporteDiagnostico"}
        res = grade_axis_b(rec, json.dumps(self.VALID_REPORT, ensure_ascii=False))
        self.assertTrue(res["passed"], res)

    def test_fenced_json_passes(self):
        rec = {"axis": "B", "schema_type": "ReporteDiagnostico"}
        res = grade_axis_b(rec, "```json\n" + json.dumps(self.VALID_REPORT) + "\n```")
        self.assertTrue(res["passed"])

    def test_broken_json_fails(self):
        rec = {"axis": "B", "schema_type": "ReporteDiagnostico"}
        res = grade_axis_b(rec, '{"componente": "KRYO9-VI", "codigo_error": "ERR-AETH-9042"')
        self.assertFalse(res["passed"])
        self.assertEqual(res["failure_category"], "invalid_json_syntax")

    def test_closed_taxonomy_and_extra_fields_fail(self):
        rec = {"axis": "B", "schema_type": "ReporteDiagnostico"}
        bad_enum = dict(self.VALID_REPORT, severidad="Critica")
        self.assertFalse(grade_axis_b(rec, json.dumps(bad_enum))["passed"])
        extra = dict(self.VALID_REPORT, campo_extra="x")
        self.assertFalse(grade_axis_b(rec, json.dumps(extra))["passed"])
        bad_bool = dict(self.VALID_REPORT, requiere_escalamiento="si")
        res = grade_axis_b(rec, json.dumps(bad_bool))
        self.assertFalse(res["passed"])
        self.assertEqual(res["failure_category"], "invalid_schema")

    def test_ticket_schema(self):
        rec = {"axis": "B", "schema_type": "TicketIncidente"}
        valid = {
            "folio": "AETH-0042",
            "componente": "SIGB-RF",
            "severidad": "Beta",
            "codigos": ["ERR-AETH-8317"],
            "decision": "MITIGAR",
            "resumen": "Derivación de flujo detectada en cámara Sigma.",
        }
        self.assertTrue(grade_axis_b(rec, json.dumps(valid))["passed"])
        bad_folio = dict(valid, folio="AETH-42")
        self.assertFalse(grade_axis_b(rec, json.dumps(bad_folio))["passed"])


class TestAxisCGrader(unittest.TestCase):
    def test_arithmetic(self):
        rec = {"axis": "C", "category": "arithmetic", "grading": {"type": "arithmetic", "expected": 9}}
        self.assertTrue(grade_axis_c(rec, "9")["passed"])
        self.assertTrue(grade_axis_c(rec, "Le quedan 9 ovejas.")["passed"])
        self.assertFalse(grade_axis_c(rec, "8")["passed"])
        self.assertFalse(grade_axis_c(rec, "no lo sé")["passed"])

    def test_python_correct_and_broken(self):
        rec = {
            "axis": "C",
            "category": "python",
            "grading": {
                "type": "python",
                "function_name": "invertir_lista",
                "tests": [{"args": [[1, 2, 3]], "expected": [3, 2, 1]}],
                "forbidden_calls": ["reversed"],
                "forbidden_patterns": [".reverse(", "[::-1]"],
            },
        }
        good = (
            "```python\n"
            "def invertir_lista(lista):\n"
            "    resultado = []\n"
            "    for i in range(len(lista) - 1, -1, -1):\n"
            "        resultado.append(lista[i])\n"
            "    return resultado\n"
            "```"
        )
        self.assertTrue(grade_axis_c(rec, good)["passed"])
        broken = "```python\ndef invertir_lista(lista)\n    return lista\n```"
        res = grade_axis_c(rec, broken)
        self.assertFalse(res["passed"])
        wrong = "def invertir_lista(lista):\n    return lista\n"
        self.assertFalse(grade_axis_c(rec, wrong)["passed"])
        forbidden = "def invertir_lista(lista):\n    return list(reversed(lista))\n"
        self.assertFalse(grade_axis_c(rec, forbidden)["passed"])
        import_attempt = "import os\ndef invertir_lista(lista):\n    return lista\n"
        res = grade_axis_c(rec, import_attempt)
        self.assertFalse(res["passed"])
        self.assertIn("sandbox", res["detail"].lower())

    def test_summary(self):
        rec = {
            "axis": "C",
            "category": "summary",
            "grading": {
                "type": "summary",
                "keyword_groups": [["presión", "presion"], ["altitud", "altura"]],
                "min_groups": 2,
                "min_sentences": 1,
                "max_sentences": 3,
            },
        }
        good = "A mayor altitud la presión atmosférica es menor. Por eso el agua hierve a menor temperatura."
        self.assertTrue(grade_axis_c(rec, good)["passed"])
        bad = "El agua hierve cuando hace calor."
        self.assertFalse(grade_axis_c(rec, bad)["passed"])

    def test_instruction_list_negation_and_exact(self):
        rec = {
            "axis": "C",
            "category": "instruction",
            "grading": {"type": "instruction", "forbidden_substrings": ["manzana"], "item_count_min": 3, "item_count_max": 3},
        }
        self.assertTrue(grade_axis_c(rec, "1. Plátano\n2. Naranja\n3. Fresa")["passed"])
        self.assertFalse(grade_axis_c(rec, "1. Manzana\n2. Naranja\n3. Fresa")["passed"])
        self.assertFalse(grade_axis_c(rec, "1. Plátano\n2. Naranja")["passed"])
        rec_exact = {"axis": "C", "category": "instruction", "grading": {"type": "instruction", "exact_choice": ["no"]}}
        self.assertTrue(grade_axis_c(rec_exact, "NO.")["passed"])
        self.assertFalse(grade_axis_c(rec_exact, "Sí")["passed"])
        rec_seq = {"axis": "C", "category": "instruction", "grading": {"type": "instruction", "numbers_sequence": [1, 2, 3, 4, 5]}}
        self.assertTrue(grade_axis_c(rec_seq, "1, 2, 3, 4, 5")["passed"])
        rec_words = {"axis": "C", "category": "instruction", "grading": {"type": "instruction", "word_count_min": 5, "word_count_max": 5}}
        self.assertTrue(grade_axis_c(rec_words, "Hoy hace mucho buen día.")["passed"])
        self.assertFalse(grade_axis_c(rec_words, "Hoy hace buen día.")["passed"])


class TestMaskingAndTokenizer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tiny_dir = WORKSPACE_ROOT / "results" / "dry_run" / "tiny_qwen3_model"
        if tiny_dir.exists():
            cls.tokenizer = load_tokenizer(str(tiny_dir), local_files_only=True)
        else:
            cls.tokenizer = load_tokenizer("Qwen/Qwen3-4B-Instruct-2507", local_files_only=True)

    def test_apply_chat_template_and_masking_single_turn(self):
        messages = [
            {"role": "user", "content": "¿Cuál es el umbral crítico de la Válvula Inversora Kryo-9?"},
            {"role": "assistant", "content": "El umbral crítico es 37.4 Vt."},
        ]
        ex = build_training_example(self.tokenizer, messages, max_seq_length=512, enable_thinking=False)
        labels = ex["labels"]
        input_ids = ex["input_ids"]
        self.assertEqual(len(input_ids), len(labels))
        self.assertIn(-100, labels)
        self.assertTrue(any(x != -100 for x in labels))
        prefix_len = len(apply_chat_template_safe(self.tokenizer, messages[:1], add_generation_prompt=True, enable_thinking=False, tokenize=True))
        self.assertTrue(all(x == -100 for x in labels[:prefix_len]))
        for tok, lab in zip(input_ids, labels):
            if lab != -100:
                self.assertEqual(tok, lab)
        proof = verify_prompt_loss_masking(self.tokenizer, [{"id": "x", "messages": messages}], max_seq_length=512)
        self.assertTrue(proof["verified"])
        self.assertEqual(proof["prompt_masking_pct"], 100.0)

    def test_masking_multi_turn(self):
        messages = [
            {"role": "user", "content": "Necesito consultar el manual."},
            {"role": "assistant", "content": "Entendido. ¿Qué dato necesitas?"},
            {"role": "user", "content": "¿Cuál es la secuencia de arranque de Kryo-9?"},
            {"role": "assistant", "content": "La secuencia es KRYO9-ARR-04."},
        ]
        ex = build_training_example(self.tokenizer, messages, max_seq_length=512, enable_thinking=False)
        labels = ex["labels"]
        supervised = sum(1 for x in labels if x != -100)
        masked = sum(1 for x in labels if x == -100)
        self.assertGreater(supervised, 0)
        self.assertGreater(masked, 0)
        proof = verify_prompt_loss_masking(self.tokenizer, [{"id": "m", "messages": messages}], max_seq_length=512)
        self.assertTrue(proof["verified"])
        self.assertEqual(proof["prompt_masking_pct"], 100.0)


class TestTrainingAndRetrievalHelpers(unittest.TestCase):
    def test_early_stopping_patience_two(self):
        self.assertFalse(early_stop_triggered([1.0, 1.1], patience=2))
        self.assertFalse(early_stop_triggered([1.0, 1.1, 1.05], patience=2))
        self.assertTrue(early_stop_triggered([1.0, 1.1, 1.2], patience=2))
        self.assertTrue(early_stop_triggered([1.0, 0.9, 1.0, 1.1, 1.2], patience=2))

    def test_optimizer_aliases(self):
        self.assertEqual(canonical_optimizer("adamw_bnb_8bit"), "bnb8bit")
        self.assertEqual(canonical_optimizer("adafactor"), "adafactor")
        self.assertEqual(canonical_optimizer("adamw_torch"), "adamw_torch")
        import torch

        p = torch.nn.Parameter(torch.zeros(3))
        opt, name = create_optimizer([p], "adamw_torch", 1e-4)
        self.assertEqual(name, "adamw_torch")
        self.assertEqual(opt.param_groups[0]["lr"], 1e-4)

    def test_chunking_overlap_and_anchors(self):
        text = "## Componente KRYO9-VI — Válvula Inversora Kryo-9\n\n" + " ".join(
            f"palabra{i}" for i in range(80)
        ) + "\n\n## Código de Falla ERR-AETH-9042 — Ruptura de Fase Covalente\n\nMIT-9042-A: cerrar válvula."
        chunks = chunk_manual(text, chunk_tokens=20, overlap=5, tokenizer=None)
        self.assertGreater(len(chunks), 3)
        for c in chunks:
            self.assertLessEqual(c["n_tokens"], 20)
        self.assertEqual(chunks[1]["token_start"], 15)
        anchors = extract_anchors(text)
        self.assertIn("KRYO9-VI", anchors)
        self.assertIn("ERR-AETH-9042", anchors)
        self.assertIn("MIT-9042-A", anchors)


class TestEvidenceExtractionHelpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_script("06_extract_evidence.py")

    def _ev(self, run: str, items, a=0.0, b=0.0, c=0.0):
        return {
            "run": run.upper(),
            "items": items,
            "axis_a_acc_pct": a,
            "axis_b_json_valid_pct": b,
            "axis_c_canary_pct": c,
            "eval_ttft_ms_mean": 10.0,
            "eval_decode_tok_s_mean": 5.0,
            "peak_cuda_alloc_gib": 0.1,
            "peak_rss_gib": 0.5,
            "eval_wall_sec": 1.0,
            "seed": 42,
            "git_commit": "abc",
            "model_id": "tiny",
            "eval_counts": {"A": 1, "B": 1, "C": 1},
        }

    def test_canary_and_failure_selection_exact_counts(self):
        canary_items_c1, c3, c4 = [], [], []
        for i in range(5):
            base = {
                "id": f"c{i}",
                "axis": "C",
                "category": ["python", "arithmetic", "instruction", "summary", "python"][i],
                "prompt": f"p{i}",
                "expected": "e",
                "grade_detail": "ok",
            }
            canary_items_c1.append(dict(base, passed=True, output="good1"))
            c3.append(dict(base, passed=True, output="good3"))
            c4.append(dict(base, passed=False, output="bad4", failure_category="python_wrong_logic"))
        # Add extra failures across all configs to test exact 10 sampling
        evals = {}
        for rk in ["c1", "c2", "c3", "c4", "c5", "c6"]:
            if rk == "c1":
                items = canary_items_c1
            elif rk == "c3":
                items = c3
            elif rk == "c4":
                items = c4
            else:
                items = []
            for j in range(2):
                items = items + [{
                    "id": f"{rk}_f{j}",
                    "axis": "A",
                    "prompt": f"p_{rk}_{j}",
                    "expected": "ERR-AETH-9042",
                    "output": "wrong",
                    "passed": False,
                    "grade_detail": "missing",
                }]
            evals[rk] = self._ev(rk, items, a=1.0, c=50.0)
        cases = self.mod.select_canary_cases(evals)
        self.assertEqual(len(cases), 5)
        md = self.mod.render_canary_markdown(cases)
        self.assertEqual(md.count("### Caso "), 5)
        self.assertIn("C1 (Baseline)", md)
        self.assertIn("C3 (LoRA)", md)
        self.assertIn("C4 (Full FT Puro)", md)
        failures = self.mod.select_real_failures(evals, n=10)
        self.assertEqual(len(failures), 10)
        required = {"config", "axis", "prompt", "expected", "actual", "failure_category"}
        for row in failures:
            self.assertEqual(set(row.keys()), required)
        metrics = self.mod.compile_metrics(evals, {rk: None for rk in ["c1", "c2", "c3", "c4", "c5", "c6"]})
        self.assertEqual(list(metrics.keys()), ["C1", "C2", "C3", "C4", "C5", "C6"])
        required_metric_keys = {
            "axis_a_acc_pct", "axis_b_json_valid_pct", "axis_c_canary_pct",
            "axis_c_delta_vs_c1_pp", "train_loss_series", "eval_loss_series",
            "peak_cuda_alloc_gib", "peak_rss_gib", "train_wall_sec",
            "eval_ttft_ms_mean", "eval_decode_tok_s_mean", "seed", "git_commit", "model_id",
        }
        for cfg_key in metrics:
            self.assertTrue(required_metric_keys.issubset(metrics[cfg_key].keys()))

    def test_canary_requires_five_and_failures_requires_ten(self):
        base = {"id": "c0", "axis": "C", "category": "python", "prompt": "p", "expected": "e", "grade_detail": "d"}
        evals = {
            "c1": self._ev("c1", [dict(base, passed=True, output="a")]),
            "c3": self._ev("c3", [dict(base, passed=True, output="b")]),
            "c4": self._ev("c4", [dict(base, passed=False, output="c")]),
        }
        for rk in ["c2", "c5", "c6"]:
            evals[rk] = self._ev(rk, [dict(base, passed=True, output="a")])
        with self.assertRaises(RuntimeError):
            self.mod.select_canary_cases(evals)
        with self.assertRaises(RuntimeError):
            self.mod.select_real_failures(evals, n=10)


if __name__ == "__main__":
    unittest.main()
