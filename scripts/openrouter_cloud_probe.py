"""Probe OpenRouter's free chat, TTS and STT models for a cloud-only Omnix.

A one-off measurement, not part of Omnix: it calls OpenRouter directly and
writes what it heard and measured to an output folder. The API key comes from
OPENROUTER_API_KEY, else from Omnix's provider secret store. The key is never
printed.

    PYTHONPATH=src python scripts/openrouter_cloud_probe.py --out <folder>

By default every request asks OpenRouter for providers that do not collect
data (provider.data_collection = "deny"); --allow-data-collection lifts that.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API = "https://openrouter.ai/api/v1"
LLM_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
TTS_MODEL = "fish-audio/s3-pro:free"
STT_MODEL = "fish-audio/transcribe-2-pro:free"
VOICE = Path("resources/voice_clones/Brother-Static-Vesper-9-City-of-Borrow-3c8d8c")
SPOKEN = (
    "The rain never stops in the lower blocks. [sighs] But if you came all this way "
    "to ask about the signal, you had better sit down and listen carefully."
)


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return key
    sys.path.insert(0, "src")
    from app.security.provider_secret_store import load_provider_secrets

    key = str(load_provider_secrets()["api_keys"].get("openrouter") or "").strip()
    if not key:
        raise SystemExit("No OpenRouter key: set OPENROUTER_API_KEY or store one in Omnix.")
    return key


class Client:
    def __init__(self, key: str, provider: dict[str, Any]) -> None:
        self.key = key
        self.provider = provider

    def _request(self, path: str, body: dict[str, Any] | None) -> urllib.request.Request:
        data = None
        if body is not None:
            data = json.dumps({**body, "provider": self.provider}).encode()
        return urllib.request.Request(
            API + path,
            data=data,
            method="POST" if body is not None else "GET",
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
                "X-Title": "omnix-cloud-probe",
            },
        )

    def call(self, path: str, body: dict[str, Any] | None = None, *, stream: bool = False) -> dict[str, Any]:
        """Send one request; return status, timings, headers and the raw body (or the stream's lines)."""
        started = time.perf_counter()
        first = None
        chunks: list[bytes] = []
        try:
            with urllib.request.urlopen(self._request(path, body), timeout=180) as response:
                status = response.status
                headers = dict(response.headers)
                while True:
                    part = response.read1(65536) if stream else response.read()
                    if not part:
                        break
                    if first is None:
                        first = time.perf_counter() - started
                    chunks.append(part)
                    if not stream:
                        break
        except urllib.error.HTTPError as error:
            return {
                "ok": False,
                "status": error.code,
                "seconds": round(time.perf_counter() - started, 3),
                "error": error.read().decode("utf-8", "replace")[:2000],
            }
        except (urllib.error.URLError, TimeoutError) as error:
            return {"ok": False, "status": None, "seconds": round(time.perf_counter() - started, 3), "error": str(error)}
        return {
            "ok": True,
            "status": status,
            "first_byte_seconds": round(first or 0.0, 3),
            "seconds": round(time.perf_counter() - started, 3),
            "content_type": headers.get("Content-Type", ""),
            "body": b"".join(chunks),
        }


def _json(result: dict[str, Any]) -> Any:
    try:
        return json.loads(result["body"])
    except (KeyError, ValueError):
        return None


def _summary(result: dict[str, Any], **extra: Any) -> dict[str, Any]:
    kept = {key: value for key, value in result.items() if key != "body"}
    return {**kept, **extra}


def probe_key(client: Client) -> dict[str, Any]:
    result = client.call("/key")
    data = (_json(result) or {}).get("data") or {}
    return _summary(result, free_model_daily_requests=data.get("free_model_daily_requests"), is_free_tier=data.get("is_free_tier"))


def probe_llm_stream(client: Client) -> dict[str, Any]:
    body = {
        "model": LLM_MODEL,
        "stream": True,
        "max_tokens": 300,
        "messages": [
            {"role": "system", "content": "You are a terse innkeeper in a rainy cyberpunk city."},
            {"role": "user", "content": "In two sentences, what's on the menu tonight?"},
        ],
    }
    result = client.call("/chat/completions", body, stream=True)
    if not result["ok"]:
        return _summary(result)
    text, reasoning, usage = [], [], None
    for line in result["body"].decode("utf-8", "replace").splitlines():
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        try:
            event = json.loads(line[6:])
        except ValueError:
            continue
        usage = event.get("usage") or usage
        for choice in event.get("choices") or []:
            delta = choice.get("delta") or {}
            if delta.get("reasoning"):
                reasoning.append(delta["reasoning"])
            if delta.get("content"):
                text.append(delta["content"])
    return _summary(
        result,
        reply="".join(text).strip(),
        reasoning_chars=len("".join(reasoning)),
        usage=usage,
        note="first_byte_seconds is the first streamed byte, which may be reasoning or a keep-alive, not reply text",
    )


def probe_llm_tools(client: Client) -> dict[str, Any]:
    body = {
        "model": LLM_MODEL,
        "max_tokens": 400,
        "messages": [{"role": "user", "content": "What's the weather in Lisbon right now? Use the tool."}],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "description": "Current weather for a city.",
                    "parameters": {
                        "type": "object",
                        "properties": {"city": {"type": "string"}},
                        "required": ["city"],
                    },
                },
            }
        ],
    }
    result = client.call("/chat/completions", body)
    data = _json(result) or {}
    message = ((data.get("choices") or [{}])[0]).get("message") or {}
    return _summary(result, tool_calls=message.get("tool_calls"), content=message.get("content"), usage=data.get("usage"))


def probe_llm_schema(client: Client) -> dict[str, Any]:
    schema = {
        "type": "object",
        "properties": {
            "intent": {"type": "string", "enum": ["talk", "attack", "travel", "trade"]},
            "target": {"type": "string"},
        },
        "required": ["intent", "target"],
        "additionalProperties": False,
    }
    body = {
        "model": LLM_MODEL,
        "max_tokens": 400,
        "messages": [{"role": "user", "content": "Classify this player line: 'I ask the smith what she wants for the sword.'"}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "intent", "strict": True, "schema": schema}},
    }
    result = client.call("/chat/completions", body)
    data = _json(result) or {}
    content = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content")
    parsed, valid = None, False
    if isinstance(content, str):
        try:
            parsed = json.loads(content)
            valid = (
                isinstance(parsed, dict)
                and set(parsed) == {"intent", "target"}
                and parsed["intent"] in schema["properties"]["intent"]["enum"]
            )
        except ValueError:
            pass
    return _summary(result, content=content, parsed=parsed, matches_schema=valid)


def _reference_parts() -> list[dict[str, Any]]:
    meta = json.loads(VOICE.with_suffix(".json").read_text(encoding="utf-8"))
    audio = base64.b64encode(VOICE.with_suffix(".wav").read_bytes()).decode()
    return [
        {"type": "input_audio", "input_audio": {"data": f"data:audio/wav;base64,{audio}"}},
        {"type": "text", "text": meta["ref_text"]},
    ]


def probe_tts(client: Client, out: Path, name: str, *, clone: bool) -> dict[str, Any]:
    body: dict[str, Any] = {"model": TTS_MODEL, "input": SPOKEN, "response_format": "mp3"}
    if clone:
        body["input_references"] = _reference_parts()
    result = client.call("/audio/speech", body, stream=True)
    if not result["ok"]:
        return _summary(result)
    path = out / f"{name}.mp3"
    path.write_bytes(result["body"])
    return _summary(result, bytes=len(result["body"]), saved=str(path.resolve()))


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z']+", re.sub(r"\[[^\]]*\]", " ", text.lower()))


def _word_error_rate(expected: str, heard: str) -> float:
    a, b = _words(expected), _words(heard)
    row = list(range(len(b) + 1))
    for i, word in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, other in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (word != other))
    return round(row[-1] / max(1, len(a)), 3)


def probe_stt(client: Client, audio: bytes, fmt: str, expected: str) -> dict[str, Any]:
    body = {
        "model": STT_MODEL,
        "input_audio": {"data": base64.b64encode(audio).decode(), "format": fmt},
        "language": "en",
        "response_format": "verbose_json",
        "timestamp_granularities": ["word"],
    }
    result = client.call("/audio/transcriptions", body)
    data = _json(result) or {}
    text = data.get("text") or ""
    words = data.get("words") or []
    return _summary(
        result,
        text=text,
        word_error_rate=_word_error_rate(expected, text) if text else None,
        word_timestamps=len(words),
        first_words=words[:3],
        duration=data.get("duration"),
        usage=data.get("usage"),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, type=Path, help="folder for the audio and the report")
    parser.add_argument("--allow-data-collection", action="store_true", help="allow providers that may store or train on data")
    parser.add_argument("--only", choices=("llm", "tts", "stt"), help="run one model's probes (stt reuses a saved tts_clone.mp3)")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    provider = {"data_collection": "allow" if args.allow_data_collection else "deny"}
    client = Client(api_key(), provider)

    report: dict[str, Any] = {"models": {"llm": LLM_MODEL, "tts": TTS_MODEL, "stt": STT_MODEL}, "provider": provider}
    steps = [
        ("key", lambda: probe_key(client)),
        ("llm_stream", lambda: probe_llm_stream(client)),
        ("llm_tools", lambda: probe_llm_tools(client)),
        ("llm_json_schema", lambda: probe_llm_schema(client)),
        ("tts_plain", lambda: probe_tts(client, args.out, "tts_plain", clone=False)),
        ("tts_clone", lambda: probe_tts(client, args.out, "tts_clone", clone=True)),
    ]
    for name, step in steps:
        if args.only and name != "key" and not name.startswith(args.only):
            continue
        print(f"... {name}", flush=True)
        report[name] = step()

    reference_text = json.loads(VOICE.with_suffix(".json").read_text(encoding="utf-8"))["ref_text"]
    clone = args.out / "tts_clone.mp3"
    if args.only in (None, "stt"):
        print("... stt_reference", flush=True)
        report["stt_reference"] = probe_stt(client, VOICE.with_suffix(".wav").read_bytes(), "wav", reference_text)
    if args.only in (None, "stt") and clone.exists():
        print("... stt_clone", flush=True)
        report["stt_clone"] = probe_stt(client, clone.read_bytes(), "mp3", SPOKEN)

    path = args.out / "report.json"
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))
    print(f"\nreport: {path.resolve()}")


if __name__ == "__main__":
    main()
