"""Shared utilities for EXP-03 scripts (cold staging + Spark burst)."""

from __future__ import annotations

import json
import os
import platform
import random
import re
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import psutil
import yaml

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))
os.environ.setdefault("PYTHONHASHSEED", "42")
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")


# ---------------------------------------------------------------------------
# Config and paths
# ---------------------------------------------------------------------------

def load_config(path: Optional[str] = None) -> Dict[str, Any]:
    cfg_path = Path(path) if path else WORKSPACE_ROOT / "configs" / "exp03.yaml"
    if not cfg_path.is_absolute():
        cfg_path = WORKSPACE_ROOT / cfg_path
    with cfg_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_config_path"] = str(cfg_path)
    return cfg


def ws_path(value: str | Path) -> Path:
    p = Path(value).expanduser()
    if p.is_absolute():
        return p
    return WORKSPACE_ROOT / p


def ensure_dir(path: str | Path) -> Path:
    p = ws_path(path) if not isinstance(path, Path) or not path.is_absolute() else path
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_jsonl(path: str | Path) -> List[Dict[str, Any]]:
    p = ws_path(path)
    rows: List[Dict[str, Any]] = []
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str | Path, rows: Iterable[Dict[str, Any]]) -> Path:
    p = ws_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=False) + "\n")
    return p


def read_json(path: str | Path) -> Any:
    with ws_path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str | Path, obj: Any) -> Path:
    p = ws_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=False)
        f.write("\n")
    return p


def override_paths_for_dry_run(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Return paths dict redirected under results/dry_run for dry-runs."""
    paths = dict(cfg["paths"])
    dry_root = cfg["paths"]["results_dir"].rstrip("/") + "/dry_run"
    paths["checkpoints_dir"] = f"{dry_root}/checkpoints"
    paths["reports_dir"] = f"{dry_root}/artifacts/reports"
    paths["results_dir"] = dry_root
    return paths


def get_paths(cfg: Dict[str, Any], dry_run: bool = False) -> Dict[str, str]:
    return override_paths_for_dry_run(cfg) if dry_run else dict(cfg["paths"])


# ---------------------------------------------------------------------------
# Determinism, normalization, text helpers
# ---------------------------------------------------------------------------

def seed_everything(seed: int = 42) -> None:
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except Exception:
        pass
    try:
        import transformers

        transformers.set_seed(seed)
    except Exception:
        pass


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_preserve_accents(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def word_tokens(text: str) -> List[str]:
    return re.findall(r"\w+|[^\w\s]", text, flags=re.UNICODE)


def approx_token_count(text: str) -> int:
    """Whitespace/regex token proxy used only when no HF tokenizer is available."""
    return len(word_tokens(text))


def sentence_split(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p.strip()]


def count_sentences(text: str) -> int:
    return len(sentence_split(text))


def safe_ratio(num: float, den: float, default: float = 0.0) -> float:
    return (num / den) if den else default


# ---------------------------------------------------------------------------
# Telemetry
# ---------------------------------------------------------------------------

class PeakMemoryMonitor:
    """Samples process RSS in a daemon thread and reads CUDA peak memory on exit."""

    def __init__(self, interval_s: float = 0.05):
        self.interval_s = interval_s
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.peak_rss_bytes = 0
        self.peak_cuda_alloc_bytes = 0
        self.peak_cuda_reserved_bytes = 0
        self._proc = psutil.Process(os.getpid())
        self._torch = None
        try:
            import torch

            self._torch = torch
        except Exception:
            self._torch = None

    def _sample(self) -> None:
        while not self._stop.is_set():
            try:
                rss = self._proc.memory_info().rss
                # include children just in case
                for ch in self._proc.children(recursive=True):
                    try:
                        rss += ch.memory_info().rss
                    except Exception:
                        pass
                self.peak_rss_bytes = max(self.peak_rss_bytes, rss)
            except Exception:
                pass
            self._stop.wait(self.interval_s)

    def start(self) -> "PeakMemoryMonitor":
        try:
            self.peak_rss_bytes = self._proc.memory_info().rss
        except Exception:
            self.peak_rss_bytes = 0
        if self._torch is not None and self._torch.cuda.is_available():
            self._torch.cuda.reset_peak_memory_stats()
        self._thread = threading.Thread(target=self._sample, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> Dict[str, float]:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        try:
            self.peak_rss_bytes = max(self.peak_rss_bytes, self._proc.memory_info().rss)
        except Exception:
            pass
        if self._torch is not None and self._torch.cuda.is_available():
            try:
                self.peak_cuda_alloc_bytes = int(self._torch.cuda.max_memory_allocated())
                self.peak_cuda_reserved_bytes = int(self._torch.cuda.max_memory_reserved())
            except Exception:
                pass
        gib = 1024 ** 3
        return {
            "peak_rss_gib": round(self.peak_rss_bytes / gib, 4),
            "peak_cuda_alloc_gib": round(self.peak_cuda_alloc_bytes / gib, 4),
            "peak_cuda_reserved_gib": round(self.peak_cuda_reserved_bytes / gib, 4),
        }

    def __enter__(self) -> "PeakMemoryMonitor":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


def run_cmd(cmd: Sequence[str], cwd: Optional[Path] = None, timeout: int = 30) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(cwd or WORKSPACE_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "cmd": " ".join(map(str, cmd)),
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }
    except Exception as exc:  # noqa: BLE001
        return {"cmd": " ".join(map(str, cmd)), "returncode": -1, "stdout": "", "stderr": str(exc)}


def git_snapshot() -> Dict[str, Any]:
    head = run_cmd(["git", "rev-parse", "HEAD"])
    branch = run_cmd(["git", "branch", "--show-current"])
    status = run_cmd(["git", "status", "--porcelain"])
    dirty = bool(status["stdout"]) if status["returncode"] == 0 else None
    return {
        "git_commit": head["stdout"] if head["returncode"] == 0 else "unknown",
        "git_branch": branch["stdout"] if branch["returncode"] == 0 else "unknown",
        "git_dirty": dirty,
    }


def env_snapshot(phase: str = "unknown") -> Dict[str, Any]:
    snap: Dict[str, Any] = {
        "phase": phase,
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hostname": platform.node(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "cpu_count": os.cpu_count(),
    }
    snap.update(git_snapshot())
    try:
        snap["torch_version"] = __import__("torch").__version__
        import torch

        snap["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            snap["cuda_device_name"] = torch.cuda.get_device_name(0)
            snap["cuda_bf16_supported"] = bool(torch.cuda.is_bf16_supported())
            snap["cuda_version"] = torch.version.cuda
            snap["cuda_device_count"] = torch.cuda.device_count()
            snap["peak_cuda_alloc_gib_initial"] = round(
                torch.cuda.max_memory_allocated() / (1024 ** 3), 4
            )
    except Exception as exc:  # noqa: BLE001
        snap["torch_error"] = str(exc)
    for pkg in [
        "transformers", "peft", "accelerate", "trl", "datasets", "pydantic",
        "faiss", "datasketch", "psutil", "yaml", "bitsandbytes",
        "sentence_transformers", "numpy",
    ]:
        try:
            mod = __import__(pkg)
            snap.setdefault("packages", {})[pkg] = getattr(mod, "__version__", "installed")
        except Exception:
            snap.setdefault("packages", {})[pkg] = None
    try:
        vm = psutil.virtual_memory()
        snap["memory"] = {
            "total_gib": round(vm.total / (1024 ** 3), 2),
            "available_gib": round(vm.available / (1024 ** 3), 2),
            "used_gib": round((vm.total - vm.available) / (1024 ** 3), 2),
            "percent": vm.percent,
        }
    except Exception:
        pass
    free = run_cmd(["free", "-h"])
    if free["returncode"] == 0:
        snap["free_h"] = free["stdout"]
    smi = run_cmd([
        "nvidia-smi",
        "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu",
        "--format=csv,noheader",
    ])
    snap["nvidia_smi_query_rc"] = smi["returncode"]
    if smi["returncode"] == 0:
        snap["nvidia_smi_query"] = smi["stdout"]
    else:
        snap["nvidia_smi_query_error"] = smi["stderr"]
    return snap


# ---------------------------------------------------------------------------
# Model resolution / loading
# ---------------------------------------------------------------------------

def resolve_model_ref(cfg: Dict[str, Any], override: Optional[str] = None) -> str:
    """Prefer explicit flag/config, then local Spark dir, else HF id (local_files_only)."""
    if override:
        return override
    local_dir = Path(cfg["model"]["primary_local_dir"]).expanduser()
    if (local_dir / "config.json").exists():
        return str(local_dir)
    return cfg["model"]["primary"]


def model_ref_kind(ref: str) -> str:
    p = Path(ref).expanduser()
    if p.exists():
        return "local_path"
    return "hf_id"


def assert_tiny_model_for_dry_run(ref: str) -> None:
    """Guard: dry-run must never load the 4B model on the laptop."""
    p = Path(ref).expanduser()
    if not p.exists():
        raise RuntimeError(
            f"Dry-run requires a local tiny model directory (got '{ref}'); "
            "refusing to load a large HF model during cold staging."
        )
    cfg_path = p / "config.json"
    if not cfg_path.exists():
        raise RuntimeError(f"Tiny model dir missing config.json: {p}")
    c = json.loads(cfg_path.read_text(encoding="utf-8"))
    hidden = int(c.get("hidden_size", 0) or 0)
    layers = int(c.get("num_hidden_layers", 0) or 0)
    if hidden > 1024 or layers > 8:
        raise RuntimeError(
            f"Refusing dry-run on non-tiny model {p} (hidden={hidden}, layers={layers})"
        )


def load_tokenizer(ref: str, local_files_only: bool = True, pad_side: str = "right"):
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(ref, local_files_only=local_files_only, use_fast=True)
    tok.padding_side = pad_side
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return tok


def load_tokenizer_robust(
    cfg: Dict[str, Any],
    ref: str,
    local_files_only: Optional[bool] = None,
    pad_side: Optional[str] = None,
):
    """Load tokenizer from `ref`, falling back to cached HF tokenizer ids when a
    local weights directory lacks tokenizer files (Spark local Qwen3-4B dir case)."""
    if local_files_only is None:
        local_files_only = bool(cfg["model"].get("local_files_only", True))
    if pad_side is None:
        pad_side = cfg.get("tokenizer", {}).get("pad_side", "right")
    candidates: List[str] = [ref]
    for cand in [cfg["model"].get("primary"), cfg["model"].get("fallback")]:
        if cand and cand not in candidates:
            candidates.append(cand)
    last_exc: Optional[Exception] = None
    for cand in candidates:
        try:
            return load_tokenizer(cand, local_files_only=local_files_only, pad_side=pad_side)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            continue
    raise RuntimeError(f"Unable to load tokenizer from candidates {candidates}: {last_exc}")


def load_causal_lm(ref: str, local_files_only: bool = True, device: Optional[str] = None, torch_dtype: Optional[str] = None):
    import torch
    from transformers import AutoModelForCausalLM

    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if torch_dtype is None:
        torch_dtype = "bfloat16" if (device == "cuda" and torch.cuda.is_bf16_supported()) else "float32"
    if device == "cpu":
        # CPU dry-runs use float32 for numerical sanity; CUDA runs keep native BF16 per plan.
        torch_dtype = "float32"
    dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16, "float32": torch.float32}[torch_dtype]
    model = AutoModelForCausalLM.from_pretrained(
        ref,
        local_files_only=local_files_only,
        torch_dtype=dtype,
        low_cpu_mem_usage=True,
    )
    model.to(device)
    return model, device, torch_dtype


def apply_chat_template_safe(
    tokenizer,
    messages: List[Dict[str, str]],
    add_generation_prompt: bool = False,
    enable_thinking: Optional[bool] = False,
    tokenize: bool = True,
):
    kwargs: Dict[str, Any] = {
        "tokenize": tokenize,
        "add_generation_prompt": add_generation_prompt,
    }
    if enable_thinking is not None:
        kwargs["enable_thinking"] = enable_thinking
    try:
        return tokenizer.apply_chat_template(messages, **kwargs)
    except Exception:
        kwargs.pop("enable_thinking", None)
        return tokenizer.apply_chat_template(messages, **kwargs)


def build_training_example(
    tokenizer,
    messages: List[Dict[str, str]],
    max_seq_length: int = 1024,
    enable_thinking: Optional[bool] = False,
) -> Dict[str, Any]:
    """Tokenize a conversation and mask every non-assistant token with label -100.

    Uses the canonical chat template and character offset mapping to locate the
    assistant spans (including the closing turn token).
    """
    if not messages or messages[-1]["role"] != "assistant":
        raise ValueError("Conversation must end with an assistant message")
    full_text = apply_chat_template_safe(
        tokenizer, messages, add_generation_prompt=False, enable_thinking=enable_thinking, tokenize=False
    )
    spans: List[Tuple[int, int]] = []
    for i, msg in enumerate(messages):
        if msg["role"] != "assistant":
            continue
        prefix_text = apply_chat_template_safe(
            tokenizer, messages[:i], add_generation_prompt=True, enable_thinking=enable_thinking, tokenize=False
        )
        upto_text = apply_chat_template_safe(
            tokenizer, messages[: i + 1], add_generation_prompt=False, enable_thinking=enable_thinking, tokenize=False
        )
        if not full_text.startswith(prefix_text):
            raise ValueError("Chat template prefix mismatch; cannot mask prompt reliably")
        if not full_text.startswith(upto_text):
            raise ValueError("Chat template assistant prefix mismatch; cannot mask prompt reliably")
        spans.append((len(prefix_text), len(upto_text)))

    try:
        enc = tokenizer(
            full_text,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
        )
        input_ids = list(enc["input_ids"])
        offsets = list(enc["offset_mapping"])
    except Exception:
        # Fallback for slow tokenizers without offsets: single-turn or last-turn masks
        enc = tokenizer(full_text, add_special_tokens=False, truncation=False)
        input_ids = list(enc["input_ids"])
        offsets = []
        prefix_ids = apply_chat_template_safe(
            tokenizer, messages[:-1], add_generation_prompt=True, enable_thinking=enable_thinking, tokenize=True
        )
        # approximate: mask tokens before last assistant header length
        prompt_len = len(prefix_ids)
        offsets = [(0, 0)] * len(input_ids)
        for idx in range(prompt_len, len(input_ids)):
            offsets[idx] = (1, 2)

    labels = [-100] * len(input_ids)
    for idx, (ts, te) in enumerate(offsets):
        if te <= ts:
            continue
        for s, e in spans:
            # token belongs to assistant span if it starts inside [s, e)
            if ts >= s and te <= e:
                labels[idx] = input_ids[idx]
                break
            if ts >= s and ts < e:
                labels[idx] = input_ids[idx]
                break

    if len(input_ids) > max_seq_length:
        input_ids = input_ids[:max_seq_length]
        labels = labels[:max_seq_length]
    if not any(l != -100 for l in labels):
        raise ValueError(
            f"No assistant labels survived after truncation to {max_seq_length} tokens"
        )
    return {
        "input_ids": input_ids,
        "attention_mask": [1] * len(input_ids),
        "labels": labels,
    }


def collate_training_examples(
    tokenizer,
    examples: List[Dict[str, Any]],
    pad_to_multiple_of: Optional[int] = None,
) -> Dict[str, Any]:
    import torch

    pad_id = tokenizer.pad_token_id
    if pad_id is None:
        pad_id = tokenizer.eos_token_id if tokenizer.eos_token_id is not None else 0
    max_len = max(len(ex["input_ids"]) for ex in examples)
    if pad_to_multiple_of:
        max_len = ((max_len + pad_to_multiple_of - 1) // pad_to_multiple_of) * pad_to_multiple_of
    input_ids, attention_mask, labels = [], [], []
    for ex in examples:
        n = len(ex["input_ids"])
        pad_n = max_len - n
        input_ids.append(ex["input_ids"] + [pad_id] * pad_n)
        attention_mask.append(ex["attention_mask"] + [0] * pad_n)
        labels.append(ex["labels"] + [-100] * pad_n)
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "attention_mask": torch.tensor(attention_mask, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }


def record_to_chat_messages(record: Dict[str, Any]) -> List[Dict[str, str]]:
    if "messages" in record and record["messages"]:
        return [{"role": m["role"], "content": m["content"]} for m in record["messages"]]
    return [
        {"role": "user", "content": record["prompt"]},
        {"role": "assistant", "content": record["response"]},
    ]


def verify_prompt_loss_masking(
    tokenizer,
    records: List[Dict[str, Any]],
    max_seq_length: int = 1024,
    enable_thinking: Optional[bool] = False,
) -> Dict[str, Any]:
    """Assert on real examples that 100% of prompt tokens are -100 and >=1 assistant token is supervised."""
    checked = 0
    total_prompt_masked = 0
    prompt_tokens_checked = 0
    total_assistant_supervised = 0
    for rec in records:
        messages = record_to_chat_messages(rec)
        ex = build_training_example(
            tokenizer, messages, max_seq_length=max_seq_length, enable_thinking=enable_thinking
        )
        labels = ex["labels"]
        input_ids = ex["input_ids"]
        full_text = apply_chat_template_safe(
            tokenizer, messages, add_generation_prompt=False, enable_thinking=enable_thinking, tokenize=False
        )
        # Independent check over real token offsets: every user-content token must be masked.
        try:
            enc = tokenizer(
                full_text, add_special_tokens=False, return_offsets_mapping=True, truncation=False
            )
            offsets = list(enc["offset_mapping"])
        except Exception:
            offsets = []
        if len(messages) == 2 and messages[0]["role"] == "user":
            prefix_ids = apply_chat_template_safe(
                tokenizer,
                messages[:1],
                add_generation_prompt=True,
                enable_thinking=enable_thinking,
                tokenize=True,
            )
            n_prefix = min(len(prefix_ids), len(labels))
            masked_prefix = sum(1 for x in labels[:n_prefix] if x == -100)
            total_prompt_masked += masked_prefix
            prompt_tokens_checked += n_prefix
            if masked_prefix != n_prefix:
                raise AssertionError(
                    f"Prompt loss masking failed for {rec.get('id')}: {masked_prefix}/{n_prefix} masked"
                )
        elif offsets:
            search_from = 0
            for m in messages:
                if m["role"] != "user":
                    continue
                c_start = full_text.find(m["content"], search_from)
                if c_start < 0:
                    continue
                c_end = c_start + len(m["content"])
                search_from = c_end
                user_positions = [
                    ti for ti, (ts, te) in enumerate(offsets)
                    if te > ts and ts < c_end and te > c_start
                ]
                if not user_positions:
                    continue
                masked = sum(1 for ti in user_positions if ti < len(labels) and labels[ti] == -100)
                total_prompt_masked += masked
                prompt_tokens_checked += len(user_positions)
                if masked != len(user_positions):
                    raise AssertionError(
                        f"Multi-turn user prompt masking failed for {rec.get('id')}: "
                        f"{masked}/{len(user_positions)} masked"
                    )
        supervised = sum(1 for x in labels if x != -100)
        if supervised < 1:
            raise AssertionError(f"No supervised assistant tokens for {rec.get('id')}")
        # labels at unmasked positions must equal input_ids
        for x, y in zip(input_ids, labels):
            if y != -100 and x != y:
                raise AssertionError("Unmasked label differs from input token id")
        total_assistant_supervised += supervised
        checked += 1
    return {
        "examples_checked": checked,
        "prompt_tokens_checked": prompt_tokens_checked,
        "prompt_tokens_masked": total_prompt_masked,
        "prompt_masking_pct": round(
            100.0 * safe_ratio(total_prompt_masked, prompt_tokens_checked), 4
        ),
        "assistant_tokens_supervised": total_assistant_supervised,
        "verified": True,
    }
