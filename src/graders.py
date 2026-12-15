"""Deterministic graders for EXP-03 Eje A / B / C."""

from __future__ import annotations

import ast
import copy
import json
import re
import signal
import threading
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from exp03_common import count_sentences, normalize_text, word_tokens
from exp03_domain import SCHEMA_MODELS


# ---------------------------------------------------------------------------
# Eje A — deterministic key/code grader
# ---------------------------------------------------------------------------

def _term_matches(normalized_response: str, term: str) -> bool:
    t = normalize_text(term)
    if not t:
        return True
    pattern = re.escape(t)
    if re.match(r"^[\w]", t):
        pattern = r"(?<![\w])" + pattern
    if re.search(r"[\w]$", t):
        pattern = pattern + r"(?![\w])"
    return re.search(pattern, normalized_response) is not None


def grade_axis_a(record: Dict[str, Any], response: str) -> Dict[str, Any]:
    grading = record.get("grading", {})
    required = grading.get("required_terms", [])
    norm = normalize_text(response or "")
    missing = [t for t in required if not _term_matches(norm, t)]
    passed = bool(required) and not missing
    return {
        "passed": passed,
        "detail": "all required keys present" if passed else f"missing required terms: {missing}",
        "missing_terms": missing,
    }


# ---------------------------------------------------------------------------
# Eje B — strict JSON + Pydantic validator
# ---------------------------------------------------------------------------

def extract_json_strict(text: str) -> Any:
    if text is None:
        raise ValueError("empty response")
    t = text.strip()
    # Accept only a single fenced JSON block that wraps the entire answer
    m = re.fullmatch(r"```(?:json)?\s*\n?(.*?)\n?```", t, flags=re.S | re.I)
    if m:
        t = m.group(1).strip()
    if not t:
        raise ValueError("empty response")
    return json.loads(t)


def grade_axis_b(record: Dict[str, Any], response: str) -> Dict[str, Any]:
    schema_name = record.get("schema_type") or record.get("grading", {}).get("schema")
    if schema_name not in SCHEMA_MODELS:
        raise ValueError(f"Unknown Eje B schema: {schema_name}")
    model_cls = SCHEMA_MODELS[schema_name]
    try:
        obj = extract_json_strict(response)
    except Exception as exc:  # noqa: BLE001
        return {
            "passed": False,
            "detail": f"invalid JSON: {type(exc).__name__}: {exc}",
            "failure_category": "invalid_json_syntax",
        }
    try:
        validated = model_cls.model_validate(obj)
    except ValidationError as exc:
        return {
            "passed": False,
            "detail": f"invalid schema {schema_name}: {exc.errors()[:3]}",
            "failure_category": "invalid_schema",
        }
    return {
        "passed": True,
        "detail": f"valid JSON matching {schema_name}",
        "validated": validated.model_dump(),
    }


# ---------------------------------------------------------------------------
# Eje C — canary graders (arithmetic, python sandbox, summary, instruction)
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(r"-?\d+(?:[.,]\d+)?")


def _extract_last_number(text: str) -> Optional[float]:
    matches = _NUM_RE.findall(text.replace("−", "-"))
    if not matches:
        return None
    raw = matches[-1].replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _extract_python_code(text: str) -> str:
    m = re.search(r"```(?:python|py)?\s*\n?(.*?)```", text, flags=re.S | re.I)
    if m:
        return m.group(1).strip()
    return text.strip()


_SAFE_BUILTINS: Dict[str, Any] = {
    "len": len, "range": range, "list": list, "dict": dict, "set": set,
    "tuple": tuple, "str": str, "int": int, "float": float, "bool": bool,
    "min": min, "max": max, "sum": sum, "abs": abs, "sorted": sorted,
    "enumerate": enumerate, "zip": zip, "reversed": reversed, "print": print,
    "Exception": Exception, "ValueError": ValueError, "TypeError": TypeError,
    "True": True, "False": False, "None": None, "isinstance": isinstance,
    "ord": ord, "chr": chr, "round": round, "map": map, "filter": filter,
    "any": any, "all": all, "divmod": divmod,
}


class _SandboxViolation(Exception):
    pass


def _validate_python_ast(tree: ast.AST, forbidden_calls: Optional[List[str]] = None) -> None:
    forbidden_calls = set(forbidden_calls or [])
    forbidden_names = {
        "open", "eval", "exec", "compile", "__import__", "input", "exit", "quit",
        "globals", "locals", "vars", "getattr", "setattr", "delattr", "__builtins__",
    }
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise _SandboxViolation("import statements are not allowed")
        if isinstance(node, (ast.Global, ast.Nonlocal)):
            raise _SandboxViolation("global/nonlocal statements are not allowed")
        if isinstance(node, (ast.With, ast.AsyncWith, ast.AsyncFunctionDef, ast.Await)):
            raise _SandboxViolation("with/async constructs are not allowed")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise _SandboxViolation("dunder/private attribute access is not allowed")
        if isinstance(node, ast.Name):
            if node.id.startswith("__") or node.id in forbidden_names:
                raise _SandboxViolation(f"forbidden name: {node.id}")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                raise _SandboxViolation(f"forbidden call: {node.func.id}")
            if isinstance(node.func, ast.Attribute) and node.func.attr in forbidden_calls:
                raise _SandboxViolation(f"forbidden call: {node.func.attr}")


class _ExecTimeout(Exception):
    pass


def _alarm_handler(signum, frame):  # noqa: ANN001
    raise _ExecTimeout("execution timed out")


def _execute_sandboxed_python(
    code: str,
    function_name: str,
    tests: List[Dict[str, Any]],
    forbidden_calls: Optional[List[str]] = None,
    forbidden_patterns: Optional[List[str]] = None,
) -> Dict[str, Any]:
    for pat in forbidden_patterns or []:
        if pat in code:
            return {"passed": False, "detail": f"forbidden source pattern present: {pat!r}"}
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return {"passed": False, "detail": f"syntax error: {exc}"}
    try:
        _validate_python_ast(tree, forbidden_calls=forbidden_calls)
    except _SandboxViolation as exc:
        return {"passed": False, "detail": f"sandbox rejected code: {exc}"}

    ns: Dict[str, Any] = {"__builtins__": dict(_SAFE_BUILTINS)}
    use_alarm = threading.current_thread() is threading.main_thread()
    old_handler = None
    try:
        if use_alarm:
            old_handler = signal.signal(signal.SIGALRM, _alarm_handler)
            signal.setitimer(signal.ITIMER_REAL, 2.0)
        exec(compile(tree, "<sandbox>", "exec"), ns, ns)
        if function_name not in ns or not callable(ns[function_name]):
            return {"passed": False, "detail": f"function {function_name} not defined"}
        fn = ns[function_name]
        for idx, test in enumerate(tests):
            args = copy.deepcopy(test.get("args", []))
            kwargs = copy.deepcopy(test.get("kwargs", {}))
            result = fn(*args, **kwargs)
            expected = test["expected"]
            if result != expected:
                return {
                    "passed": False,
                    "detail": f"test {idx} failed: got {result!r}, expected {expected!r}",
                    "failure_category": "python_wrong_logic",
                }
        return {"passed": True, "detail": f"all {len(tests)} tests passed"}
    except _ExecTimeout:
        return {"passed": False, "detail": "sandbox execution timed out", "failure_category": "python_timeout"}
    except SyntaxError as exc:
        return {"passed": False, "detail": f"syntax error: {exc}", "failure_category": "python_syntax_error"}
    except Exception as exc:  # noqa: BLE001
        return {
            "passed": False,
            "detail": f"runtime error: {type(exc).__name__}: {exc}",
            "failure_category": "python_runtime_error",
        }
    finally:
        if use_alarm:
            signal.setitimer(signal.ITIMER_REAL, 0)
            if old_handler is not None:
                signal.signal(signal.SIGALRM, old_handler)


def _parse_list_items(text: str) -> List[str]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) > 1:
        items = []
        for ln in lines:
            cleaned = re.sub(r"^\s*(?:[-*•]|\d+[\.\)])\s*", "", ln).strip(" .;")
            if cleaned:
                items.append(cleaned)
        return items
    if lines:
        line = lines[0].strip()
        if "," in line or ";" in line:
            return [x.strip(" .;") for x in re.split(r"[,;]", line) if x.strip(" .;")]
        return [line]
    return []


def grade_axis_c(record: Dict[str, Any], response: str) -> Dict[str, Any]:
    grading = record.get("grading", {})
    gtype = grading.get("type")
    text = (response or "").strip()
    norm = normalize_text(text)

    if gtype == "arithmetic":
        expected = float(grading["expected"])
        val = _extract_last_number(text)
        if val is None:
            return {"passed": False, "detail": "no numeric answer found"}
        if abs(val - expected) <= 1e-6:
            return {"passed": True, "detail": f"number {val:g} matches {expected:g}"}
        return {"passed": False, "detail": f"got {val:g}, expected {expected:g}"}

    if gtype == "python":
        code = _extract_python_code(text)
        return _execute_sandboxed_python(
            code=code,
            function_name=grading["function_name"],
            tests=grading["tests"],
            forbidden_calls=grading.get("forbidden_calls"),
            forbidden_patterns=grading.get("forbidden_patterns"),
        )

    if gtype == "summary":
        groups = grading.get("keyword_groups", [])
        matched_groups = 0
        missing_groups = []
        for group in groups:
            if any(normalize_text(alt) in norm for alt in group):
                matched_groups += 1
            else:
                missing_groups.append(group)
        min_groups = grading.get("min_groups", len(groups))
        n_sent = count_sentences(text)
        min_s = grading.get("min_sentences", 1)
        max_s = grading.get("max_sentences", 99)
        n_words = len(word_tokens(text))
        min_w = grading.get("min_words", 0)
        max_w = grading.get("max_words", 10 ** 9)
        problems = []
        if matched_groups < min_groups:
            problems.append(f"keyword groups {matched_groups}/{len(groups)} < {min_groups} (missing {missing_groups})")
        if not (min_s <= n_sent <= max_s):
            problems.append(f"sentences {n_sent} outside [{min_s},{max_s}]")
        if not (min_w <= n_words <= max_w):
            problems.append(f"words {n_words} outside [{min_w},{max_w}]")
        if problems:
            return {"passed": False, "detail": "; ".join(problems)}
        return {
            "passed": True,
            "detail": f"{matched_groups}/{len(groups)} keyword groups, {n_sent} sentences, {n_words} words",
        }

    if gtype == "instruction":
        problems = []
        for sub in grading.get("forbidden_substrings", []):
            if normalize_text(sub) in norm:
                problems.append(f"forbidden substring present: {sub}")
        for sub in grading.get("required_substrings", []):
            if normalize_text(sub) not in norm:
                problems.append(f"required substring missing: {sub}")
        if "must_end_with" in grading:
            if not norm.endswith(normalize_text(grading["must_end_with"])):
                problems.append(f"response does not end with {grading['must_end_with']!r}")
        if "exact_choice" in grading:
            cleaned = norm.strip(" .!?\n\t")
            allowed = [normalize_text(x) for x in grading["exact_choice"]]
            if cleaned not in allowed:
                problems.append(f"answer {cleaned!r} not in {allowed}")
        if any(k in grading for k in ("item_count_min", "item_count_max")):
            items = _parse_list_items(text)
            mn = grading.get("item_count_min", 0)
            mx = grading.get("item_count_max", 10 ** 9)
            if not (mn <= len(items) <= mx):
                problems.append(f"item count {len(items)} outside [{mn},{mx}]")
            for pattern in grading.get("forbidden_item_regex", []):
                if any(re.search(pattern, normalize_text(it), flags=re.I) for it in items):
                    problems.append(f"forbidden item matching {pattern!r}")
        if any(k in grading for k in ("word_count_min", "word_count_max")):
            n_words = len(re.findall(r"\b\w+\b", text, flags=re.UNICODE))
            mn = grading.get("word_count_min", 0)
            mx = grading.get("word_count_max", 10 ** 9)
            if not (mn <= n_words <= mx):
                problems.append(f"word count {n_words} outside [{mn},{mx}]")
        for sub, cnt in (grading.get("word_occurrences") or {}).items():
            found = len(re.findall(rf"\b{re.escape(normalize_text(sub))}\b", norm))
            if found != cnt:
                problems.append(f"occurrences of {sub!r}: {found} != {cnt}")
        if "numbers_sequence" in grading:
            nums = [int(float(x)) for x in re.findall(r"\d+", text)]
            if nums != grading["numbers_sequence"]:
                problems.append(f"number sequence {nums} != {grading['numbers_sequence']}")
        for pattern in grading.get("regex_required", []):
            if not re.search(pattern, text, flags=re.S | re.I):
                problems.append(f"required regex missing: {pattern}")
        if problems:
            return {"passed": False, "detail": "; ".join(problems)}
        return {"passed": True, "detail": "instruction constraints satisfied"}

    raise ValueError(f"Unknown Eje C grader type: {gtype}")


def grade_item(record: Dict[str, Any], response: str) -> Dict[str, Any]:
    axis = record.get("axis")
    if axis == "A":
        return grade_axis_a(record, response)
    if axis == "B":
        return grade_axis_b(record, response)
    if axis == "C":
        return grade_axis_c(record, response)
    raise ValueError(f"Unknown axis: {axis}")
