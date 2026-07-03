"""
kon-OS 索引匹配器
================
本地 AI (Ollama + qwen2.5:7b) 做语义匹配。

用途：任务 AI 调用此脚本，传入自然语言查询，返回匹配的任务和工具能力 ID。

用法：
    python matcher.py "我需要反编译一个函数"
    python matcher.py "找图片处理相关的工具" "用户在做视觉内容管理"

输出：JSON 到 stdout
"""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import List, Optional, Tuple

INDEX_DB = Path(__file__).resolve().parent.parent.parent / "index.db"
MODEL = "qwen2.5:7b"
FALLBACK_MODEL = "llama3.2-vision:11b"
FALLBACK_MODEL_2 = "minicpm-v:8b"
OLLAMA_API = "http://127.0.0.1:11434/api/generate"

ANSI_ESCAPE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')


def _strip_ansi(text: str) -> str:
    """Strip ANSI escape sequences from text."""
    return ANSI_ESCAPE.sub('', text)


def _check_ollama() -> bool:
    """Check if ollama is available."""
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True, text=True, encoding="utf-8",
            timeout=10
        )
        return result.returncode == 0
    except Exception:
        return False


def _model_available(model: str) -> bool:
    """Check if a specific model is available."""
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True, text=True, encoding="utf-8",
            timeout=10
        )
        return model in result.stdout
    except Exception:
        return False


def _pick_model() -> str:
    """Pick the best available model."""
    for m in [MODEL, FALLBACK_MODEL, FALLBACK_MODEL_2]:
        if _model_available(m):
            return m
    return ""


def get_summaries(db_path: Path) -> Tuple[List, List]:
    """Extract all active summaries from the index database."""
    if not db_path.exists():
        return [], []

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    try:
        tasks = [
            dict(row) for row in
            conn.execute(
                "SELECT id, summary FROM task WHERE status != 'kill'"
            ).fetchall()
        ]
    except Exception:
        tasks = []

    try:
        caps = [
            dict(row) for row in
            conn.execute(
                "SELECT id, description FROM capability WHERE status = 'active'"
            ).fetchall()
        ]
    except Exception:
        caps = []

    conn.close()
    return tasks, caps


def build_prompt(query: str, tasks: list, caps: list, context: str = "") -> str:
    """Build the matching prompt for the local model."""
    tasks_str = "\n".join(
        f"  - {t['id']} | {t['summary']}" for t in tasks
    ) if tasks else "  (empty)"

    caps_str = "\n".join(
        f"  - {c['id']} | {c['description']}" for c in caps
    ) if caps else "  (empty)"

    return f"""You are an index matcher. Match the user query against available tasks and tools.

User query: {query}
Context: {context if context else 'none'}

Available tasks (ID | summary):
{tasks_str}

Available tool capabilities (ID | description):
{caps_str}

Return ONLY valid JSON (no markdown, no explanation):
{{"matched_tasks":[{{"id":"...","relevance":0.90}}],"matched_capabilities":[{{"id":"...","relevance":0.85}}],"suggestion":"one sentence advice"}}

Rules:
- Semantic matching over literal matching. "image processing" should match "image search" or "image generation"
- Relevance 0.9+ = same thing, 0.7-0.89 = related field, 0.5-0.69 = possibly related
- Only return entries with relevance >= 0.5
- Return empty arrays if nothing matches, never fabricate entries
- Output MUST be valid JSON parsable by json.loads"""


def _call_ollama_api(model: str, prompt: str, timeout: int = 120) -> str:
    """Call Ollama REST API directly, returns clean text without ANSI escapes."""
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,   # Low temperature for deterministic matching
            "num_predict": 512,   # Limit output length
        }
    }).encode("utf-8")

    req = urllib.request.Request(
        OLLAMA_API,
        data=payload,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("response", "")


def _call_ollama_cli(model: str, prompt: str, timeout: int = 120) -> str:
    """Fallback: call ollama CLI, strip ANSI escapes."""
    result = subprocess.run(
        ["ollama", "run", model, prompt],
        capture_output=True, text=True, encoding="utf-8",
        timeout=timeout,
        env={**__import__('os').environ, "TERM": "dumb", "NO_COLOR": "1"}
    )
    return _strip_ansi(result.stdout.strip())


def _call_model(model: str, prompt: str) -> str:
    """Call the model, prefer REST API, fallback to CLI."""
    try:
        return _call_ollama_api(model, prompt)
    except Exception:
        try:
            return _call_ollama_cli(model, prompt)
        except Exception:
            return ""


def _parse_json_response(raw: str) -> dict:
    """Robust JSON parsing from model output."""
    text = _strip_ansi(raw).strip()

    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown code blocks
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object boundaries
    brace_start = text.find("{")
    brace_end = text.rfind("}") + 1
    if brace_start >= 0 and brace_end > brace_start:
        try:
            return json.loads(text[brace_start:brace_end])
        except json.JSONDecodeError:
            pass

    return {}


def match(query: str, context: str = "", db_path: Optional[Path] = None) -> dict:
    """Core matching function."""
    if db_path is None:
        db_path = INDEX_DB

    if not _check_ollama():
        return {
            "matched_tasks": [],
            "matched_capabilities": [],
            "error": "Ollama not running. Please start Ollama first.",
            "suggestion": "Manually browse INDEX.md or wait for Ollama to start"
        }

    model = _pick_model()
    if not model:
        return {
            "matched_tasks": [],
            "matched_capabilities": [],
            "error": "No available model. Run: ollama pull qwen2.5:7b",
            "suggestion": "Manually browse INDEX.md"
        }

    tasks, caps = get_summaries(db_path)

    if not tasks and not caps:
        return {
            "matched_tasks": [],
            "matched_capabilities": [],
            "suggestion": "INDEX database is empty. Consider creating a new task/tool."
        }

    prompt = build_prompt(query, tasks, caps, context)

    try:
        raw = _call_model(model, prompt)
    except Exception as e:
        return {
            "matched_tasks": [],
            "matched_capabilities": [],
            "error": f"Model call failed: {e}",
            "suggestion": "Check Ollama status or manually browse INDEX"
        }

    if not raw:
        return {
            "matched_tasks": [],
            "matched_capabilities": [],
            "error": "Model returned empty response",
            "suggestion": "Manually browse INDEX.md"
        }

    parsed = _parse_json_response(raw)

    if not parsed:
        return {
            "matched_tasks": [],
            "matched_capabilities": [],
            "error": "Failed to parse model output as JSON",
            "raw": raw[:300],
            "suggestion": "Manually browse INDEX.md"
        }

    # Ensure required keys exist
    parsed.setdefault("matched_tasks", [])
    parsed.setdefault("matched_capabilities", [])
    parsed.setdefault("suggestion", "")

    return parsed


def main():
    if len(sys.argv) < 2:
        print(json.dumps({
            "error": "Usage: python matcher.py <query> [context]",
            "matched_tasks": [],
            "matched_capabilities": []
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    query = sys.argv[1]
    context = sys.argv[2] if len(sys.argv) > 2 else ""

    result = match(query, context)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    sys.stdout.buffer.write(output.encode('utf-8'))
    sys.stdout.buffer.write(b'\n')


if __name__ == "__main__":
    main()
