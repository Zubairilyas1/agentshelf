"""Free-tier multi-provider LLM gateway (OpenAI-compatible) with key pooling, 429 backoff and SQLite cache.

C1: the only module that talks to LLM providers. Env is read lazily so tests can monkeypatch it.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import random
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import httpx
from dotenv import load_dotenv

from src.schemas import LLMResponse, ModelSlot

load_dotenv()

SLOTS: tuple[ModelSlot, ...] = ("gemini", "groq", "github", "ollama")
DEFAULT_BASE_URLS: dict[str, str] = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "groq": "https://api.groq.com/openai/v1",
    "github": "https://models.github.ai/inference",
    "ollama": "http://localhost:11434/v1",
}
DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-2.5-flash",
    "groq": "llama-3.3-70b-versatile",
    "github": "openai/gpt-4o-mini",
    "ollama": "qwen2.5:7b",
}
_KEY_ENV = {"gemini": "GEMINI_KEYS", "groq": "GROQ_KEYS", "github": "GITHUB_TOKENS"}
MAX_ATTEMPTS = 5
TIMEOUT_S = 60.0


class GatewayError(Exception):
    """Raised when no provider response can be obtained (or cache miss in CACHE_ONLY mode)."""


# ---------------- config (lazy) ----------------
def _keys(slot: str) -> list[str]:
    if slot == "ollama":
        return ["ollama"] if os.getenv("OLLAMA_URL") else []
    return [k.strip() for k in os.getenv(_KEY_ENV[slot], "").split(",") if k.strip()]


def base_url(slot: str) -> str:
    if slot == "ollama" and os.getenv("OLLAMA_URL"):
        return os.environ["OLLAMA_URL"].rstrip("/")
    return DEFAULT_BASE_URLS[slot]


def model_id(slot: str) -> str:
    return os.getenv(f"{slot.upper()}_MODEL") or DEFAULT_MODELS[slot]


def _cache_only() -> bool:
    return os.getenv("CACHE_ONLY", "0").strip() in ("1", "true", "yes")


# ---------------- stats ----------------
@dataclass
class _Stats:
    calls: int = 0
    cache_hits: int = 0
    errors: int = 0
    provider_status: dict[str, str] = field(default_factory=dict)


_stats = _Stats()
_rr: dict[str, int] = {}
_sems: dict[tuple[int, str], asyncio.Semaphore] = {}
_ollama_ok: Optional[bool] = None


def stats() -> dict:
    status = {s: _stats.provider_status.get(s, "ok" if _keys(s) else "no key") for s in SLOTS}
    return {"calls": _stats.calls, "cache_hits": _stats.cache_hits, "errors": _stats.errors,
            "provider_status": status}


def reset_stats() -> None:
    global _stats
    _stats = _Stats()


def available_slots() -> list[ModelSlot]:
    global _ollama_ok
    out: list[ModelSlot] = [s for s in ("gemini", "groq", "github") if _keys(s)]
    if os.getenv("OLLAMA_URL"):
        if _ollama_ok is None:
            try:
                _ollama_ok = httpx.get(base_url("ollama") + "/models", timeout=1.5).status_code == 200
            except httpx.HTTPError:
                _ollama_ok = False
        if _ollama_ok:
            out.append("ollama")
    return out


# ---------------- cache ----------------
_db_lock = threading.Lock()
_db: Optional[sqlite3.Connection] = None
_db_path: Optional[str] = None


def _conn() -> sqlite3.Connection:
    global _db, _db_path
    path = os.getenv("AGENTRANK_DB", "agentshelf.db")
    if _db is None or _db_path != path:
        _db = sqlite3.connect(path, check_same_thread=False)
        _db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, response TEXT, created_at REAL)")
        _db.commit()
        _db_path = path
    return _db


def cache_key(mid: str, system: str, user: str, temperature: float, max_tokens: int, seed: Optional[int]) -> str:
    raw = f"{mid}|{system}|{user}|{temperature}|{max_tokens}|{seed}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cache_get(key: str) -> Optional[str]:
    with _db_lock:
        row = _conn().execute("SELECT response FROM cache WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def _cache_put(key: str, text: str) -> None:
    with _db_lock:
        c = _conn()
        c.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?)", (key, text, time.time()))
        c.commit()


# ---------------- parsing ----------------
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)


def parse_json(text: str) -> Optional[dict]:
    m = _FENCE.match(text or "")
    body = m.group(1) if m else (text or "").strip()
    try:
        val = json.loads(body)
    except json.JSONDecodeError:
        start, end = body.find("{"), body.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            val = json.loads(body[start:end + 1])
        except json.JSONDecodeError:
            return None
    return val if isinstance(val, dict) else None


# ---------------- main call ----------------
def _sem(key: str) -> asyncio.Semaphore:
    k = (id(asyncio.get_running_loop()), key)
    if k not in _sems:
        _sems[k] = asyncio.Semaphore(2)
    return _sems[k]


def _next_key(slot: str) -> str:
    keys = _keys(slot)
    i = _rr.get(slot, 0)
    _rr[slot] = i + 1
    return keys[i % len(keys)]


async def chat_json(slot: ModelSlot, system: str, user: str, *, temperature: float = 0.7,
                    max_tokens: int = 400, seed: Optional[int] = None) -> LLMResponse:
    mid = model_id(slot)
    key = cache_key(mid, system, user, temperature, max_tokens, seed)
    t0 = time.perf_counter()
    hit = _cache_get(key)
    if hit is not None:
        _stats.cache_hits += 1
        return LLMResponse(text=hit, parsed=parse_json(hit), provider=slot, model_id=mid, cached=True,
                           latency_ms=int((time.perf_counter() - t0) * 1000))
    if _cache_only():
        raise GatewayError("cache miss")
    if not _keys(slot):
        _stats.provider_status[slot] = "no key"
        raise GatewayError(f"no key configured for {slot}")

    payload: dict = {"model": mid, "temperature": temperature, "max_tokens": max_tokens,
                     "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                     "response_format": {"type": "json_object"}}
    if seed is not None and slot != "gemini":
        payload["seed"] = seed
    last_err = ""
    async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            api_key = _next_key(slot)
            headers = {"Content-Type": "application/json"}
            if slot != "ollama":
                headers["Authorization"] = f"Bearer {api_key}"
            try:
                async with _sem(api_key):
                    _stats.calls += 1
                    r = await client.post(base_url(slot) + "/chat/completions", json=payload, headers=headers)
            except httpx.HTTPError as e:
                last_err = f"{type(e).__name__}"
                await asyncio.sleep(2 ** (attempt - 1) + random.random())
                continue
            if r.status_code == 400 and "response_format" in r.text and "response_format" in payload:
                payload.pop("response_format")
                continue
            if r.status_code == 429 or r.status_code >= 500:
                last_err = f"HTTP {r.status_code}"
                _stats.provider_status[slot] = "429 backoff" if r.status_code == 429 else f"failed: {last_err}"
                await asyncio.sleep(2 ** (attempt - 1) + random.random())
                continue
            if r.status_code != 200:
                last_err = f"HTTP {r.status_code}: {r.text[:200]}"
                break
            try:
                text = r.json()["choices"][0]["message"]["content"] or ""
            except (ValueError, KeyError, IndexError):
                last_err = "malformed provider response"
                continue
            parsed = parse_json(text)
            if parsed is not None:
                _cache_put(key, text)
            _stats.provider_status[slot] = "ok"
            return LLMResponse(text=text, parsed=parsed, provider=slot, model_id=mid, cached=False,
                               latency_ms=int((time.perf_counter() - t0) * 1000), attempts=attempt)
    _stats.errors += 1
    _stats.provider_status[slot] = f"failed: {last_err}"
    raise GatewayError(f"{slot} failed after retries: {last_err}")


# ---------------- CLI: python -m src.gateway ----------------
async def _check() -> None:
    """Ping every configured provider once (uncached prompt) and print status + latency."""
    slots = available_slots()
    if not slots:
        print("No providers configured. Copy .env.example to .env and add keys.")
        return
    for slot in slots:
        n_keys = len(_keys(slot)) if slot != "ollama" else 1
        try:
            r = await chat_json(slot, "Reply with JSON only.", f'Return {{"ok": true, "nonce": {time.time()}}}',
                                temperature=0.0, max_tokens=30)
            ok = "OK " if r.parsed is not None else "BAD-JSON"
            print(f"{slot:7} {ok}  model={r.model_id}  keys={n_keys}  latency={r.latency_ms}ms")
        except GatewayError as e:
            print(f"{slot:7} FAIL model={model_id(slot)}  keys={n_keys}  {e}")


if __name__ == "__main__":
    asyncio.run(_check())
