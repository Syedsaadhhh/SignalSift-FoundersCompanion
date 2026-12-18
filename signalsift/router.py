"""Free-model router: Gemini free tier (primary) -> Groq free tier (fallback) -> heuristics.

Records every call in the run log (provider, model, tokens, retries, latency, fallbacks).
Never logs API keys.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from .prompts import PROMPT_VERSION

DEFAULT_GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
DEFAULT_GROQ_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]


class ProviderError(Exception):
    def __init__(self, message: str, kind: str = "error", status: int | None = None):
        super().__init__(message)
        self.kind = kind  # rate_limit | auth | model_missing | transient | error
        self.status = status


def classify_error(exc: Exception) -> ProviderError:
    msg = str(exc)
    low = msg.lower()
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(status, int) is False:
        m = re.search(r"\b(429|401|403|404|500|502|503|504)\b", msg)
        status = int(m.group(1)) if m else None
    if status == 429 or "resource_exhausted" in low or "rate limit" in low or "quota" in low or "too many requests" in low:
        return ProviderError(msg[:500], "rate_limit", status)
    if status in (401, 403) or "api_key_invalid" in low or "invalid api key" in low or "unauthorized" in low or "authentication" in low:
        return ProviderError(msg[:500], "auth", status)
    if status == 404 or "not found" in low or "no longer available" in low:
        return ProviderError(msg[:500], "model_missing", status)
    if status in (500, 502, 503, 504) or "unavailable" in low or "high demand" in low or "overloaded" in low or "timeout" in low or "timed out" in low or "deadline" in low:
        return ProviderError(msg[:500], "transient", status)
    return ProviderError(msg[:500], "error", status)


def parse_json_text(text: str) -> dict[str, Any]:
    """Extract and parse the first JSON object from a model response."""
    if text is None:
        raise ValueError("empty model response")
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        obj = json.loads(t)
        if isinstance(obj, dict):
            return obj
        raise ValueError("top-level JSON is not an object")
    except json.JSONDecodeError:
        pass
    start = t.find("{")
    if start == -1:
        raise ValueError("no JSON object in model response")
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(t)):
        ch = t[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(t[start:i + 1])
    raise ValueError("unterminated JSON object in model response")


def _is_rate(err: ProviderError) -> bool:
    return err.kind == "rate_limit"


class LLMRouter:
    """Routes a single JSON-returning task across free providers with validation + repair retry."""

    def __init__(
        self,
        mode: str = "auto",
        gemini_key: str = "",
        groq_key: str = "",
        gemini_model: str = "",
        groq_model: str = "",
        run_log: dict[str, Any] | None = None,
        max_retries: int = 2,
        repair_retries: int = 1,
        sleeper: Callable[[float], None] = time.sleep,
        use_env_keys: bool = False,
    ):
        self.mode = (mode or "auto").lower()
        # Env keys are opt-in (owner scripts only). The app never uses server keys for a visitor's run.
        self.gemini_key = (gemini_key or (os.getenv("GEMINI_API_KEY", "") if use_env_keys else "")).strip()
        self.groq_key = (groq_key or (os.getenv("GROQ_API_KEY", "") if use_env_keys else "")).strip()
        g_models = [gemini_model.strip()] if gemini_model.strip() else []
        for m in DEFAULT_GEMINI_MODELS:
            if m not in g_models:
                g_models.append(m)
        self.gemini_models = g_models
        q_models = [groq_model.strip()] if groq_model.strip() else []
        for m in DEFAULT_GROQ_MODELS:
            if m not in q_models:
                q_models.append(m)
        self.groq_models = q_models
        self.run_log = run_log if run_log is not None else {}
        self.run_log.setdefault("calls", [])
        self.max_retries = max_retries
        self.repair_retries = repair_retries
        self.sleeper = sleeper
        self.disabled: set[str] = set()
        self.clients: dict[str, Any] = {}
        self.last_rate_headers: dict[str, Any] = {}
        self.gemini_model_idx = 0
        self.groq_model_idx = 0

        order_map = {"auto": ["groq", "gemini"], "gemini": ["gemini", "groq"], "groq": ["groq", "gemini"], "offline": []}
        order = order_map.get(self.mode, ["gemini", "groq"])
        self.providers: list[str] = []
        for name in order:
            if name == "gemini" and self.gemini_key:
                self.providers.append("gemini")
            if name == "groq" and self.groq_key:
                self.providers.append("groq")

    # ------------------------------------------------------------ provider SDKs

    def _gemini_generate(self, prompt: str) -> tuple[str, int, int, str]:
        from google import genai
        from google.genai import types

        if "gemini" not in self.clients:
            self.clients["gemini"] = genai.Client(api_key=self.gemini_key)
        client = self.clients["gemini"]
        model = self.gemini_models[self.gemini_model_idx]
        is_lite = "lite" in model.lower()
        cfg_kwargs: dict[str, Any] = {
            "temperature": 0,
            "response_mime_type": "application/json",
            "max_output_tokens": 8192,
        }
        # Measured 18 Dec 2026: non-lite Gemini 3.5/3.6/3.8 Flash on the free tier
        # took 52-90s+ per call (504 DEADLINE_EXCEEDED), lite answered in 1-7s.
        # Lite models reject thinking_config, so only set it for non-lite models.
        if not is_lite:
            try:
                cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            except Exception:
                pass
        timeout_ms = 45000 if is_lite else 60000
        try:
            resp = client.models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(**cfg_kwargs, http_options=types.HttpOptions(timeout=timeout_ms)),
            )
        except Exception as exc:
            err = classify_error(exc)
            # Some models reject thinking_config / response_mime_type; retry once without extras.
            if err.kind == "error":
                try:
                    cfg_kwargs.pop("thinking_config", None)
                    cfg_kwargs.pop("response_mime_type", None)
                    resp = client.models.generate_content(
                        model=model, contents=prompt,
                        config=types.GenerateContentConfig(**cfg_kwargs, http_options=types.HttpOptions(timeout=timeout_ms)),
                    )
                except Exception as exc2:
                    raise classify_error(exc2) from exc2
            else:
                raise err from exc
        text = getattr(resp, "text", None)
        if not text:
            try:
                parts = resp.candidates[0].content.parts
                text = "".join((getattr(p, "text", "") or "") for p in parts)
            except Exception:
                text = ""
        um = getattr(resp, "usage_metadata", None)
        pt = int(getattr(um, "prompt_token_count", 0) or 0) if um else 0
        ct = int(getattr(um, "candidates_token_count", 0) or 0) if um else 0
        return text or "", pt, ct, model

    def _groq_generate(self, prompt: str) -> tuple[str, int, int, str]:
        from groq import Groq

        if "groq" not in self.clients:
            self.clients["groq"] = Groq(api_key=self.groq_key, timeout=60.0)
        client = self.clients["groq"]
        model = self.groq_models[self.groq_model_idx]
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": 4096,
        }
        if "gpt-oss" in model:
            kwargs["reasoning_effort"] = "low"
        try:
            resp = client.chat.completions.create(**kwargs)
        except Exception as exc:
            try:
                rsp = getattr(exc, "response", None)
                hdrs = getattr(rsp, "headers", None)
                if hdrs is not None:
                    self.last_rate_headers = {k.lower(): v for k, v in dict(hdrs).items() if "ratelimit" in k.lower() or k.lower() == "retry-after"}
            except Exception:
                pass
            raise classify_error(exc) from exc
        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        pt = int(getattr(usage, "prompt_tokens", 0) or 0) if usage else 0
        ct = int(getattr(usage, "completion_tokens", 0) or 0) if usage else 0
        # remember provider-reported wait hint for 429 backoff
        try:
            hdrs = getattr(resp, "headers", None) or {}
            self.last_rate_headers = {k.lower(): v for k, v in dict(hdrs).items() if "ratelimit" in k.lower() or k.lower() == "retry-after"}
        except Exception:
            pass
        return text, pt, ct, model

    def _call_provider(self, name: str, prompt: str) -> tuple[str, int, int, str]:
        if name == "gemini":
            return self._gemini_generate(prompt)
        if name == "groq":
            return self._groq_generate(prompt)
        raise ProviderError(f"unknown provider {name}")

    def active_provider_name(self) -> str:
        for p in self.providers:
            if p not in self.disabled:
                return "gemini" if p == "gemini" else "groq"
        return "heuristic"

    # ------------------------------------------------------------ public call

    def call_json(self, step: str, prompt: str, schema_cls: type[BaseModel], interview_id: str | None = None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Run one JSON task through the provider chain. Returns (validated_dict_or_None, call_record)."""
        if not self.providers or self.mode == "offline":
            return None, {"step": step, "interview_id": interview_id, "provider": "none", "model": "", "ok": False,
                          "attempts": 0, "latency_ms": 0, "prompt_tokens": 0, "completion_tokens": 0,
                          "error": "offline/heuristic mode", "fallback_from": "", "prompt_version": PROMPT_VERSION}
        fallback_from = ""
        last_err = ""
        for name in list(self.providers):
            if name in self.disabled:
                last_err = last_err or f"{name} disabled earlier (rate limit)"
                if not fallback_from:
                    fallback_from = name
                continue
            t0 = time.time()
            attempts = 0
            prompt_tokens = completion_tokens = 0
            working_prompt = prompt
            used_model = ""
            schema_errors = 0
            while True:
                attempts += 1
                try:
                    text, pt, ct, used_model = self._call_provider(name, working_prompt)
                    prompt_tokens += pt
                    completion_tokens += ct
                except ProviderError as err:
                    last_err = f"{name}: {err.kind}: {str(err)[:220]}"
                    if err.kind == "model_missing" and name == "gemini" and self.gemini_model_idx + 1 < len(self.gemini_models):
                        self.gemini_model_idx += 1
                        continue
                    if err.kind == "model_missing" and name == "groq" and self.groq_model_idx + 1 < len(self.groq_models):
                        self.groq_model_idx += 1
                        continue
                    if err.kind == "rate_limit" and name == "groq" and attempts <= self.max_retries:
                        # Groq free tier is token-per-minute limited. If the provider tells us
                        # how long to wait (and it is short), wait instead of giving up the provider.
                        wait_s = 0.0
                        try:
                            hdr = getattr(self, "last_rate_headers", {}) or {}
                            ra = hdr.get("retry-after")
                            if ra:
                                wait_s = float(ra)
                            elif hdr.get("x-ratelimit-reset-tokens"):
                                txt = str(hdr["x-ratelimit-reset-tokens"]).strip()
                                import re as _re
                                m = _re.match(r"([0-9.]+)(ms|s|m)?", txt)
                                if m:
                                    wait_s = float(m.group(1)) * (0.001 if m.group(2) == "ms" else (60.0 if m.group(2) == "m" else 1.0))
                        except Exception:
                            wait_s = 0.0
                        if 0 < wait_s <= 70:
                            self.sleeper(wait_s + 1.0)
                            continue
                    if err.kind in ("rate_limit", "auth", "model_missing"):
                        self.disabled.add(name)
                        if not fallback_from:
                            fallback_from = name
                        break
                    # transient / other
                    if attempts <= self.max_retries:
                        self.sleeper(min(2.0 * attempts, 6.0))
                        continue
                    self.disabled.add(name) if err.kind == "transient" else None
                    if not fallback_from:
                        fallback_from = name
                    break
                # parse + validate
                try:
                    obj = parse_json_text(text)
                    parsed = schema_cls.model_validate(obj)
                    latency = int((time.time() - t0) * 1000)
                    rec = {
                        "step": step, "interview_id": interview_id, "provider": name, "model": used_model,
                        "ok": True, "attempts": attempts, "latency_ms": latency,
                        "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                        "error": "", "fallback_from": fallback_from, "prompt_version": PROMPT_VERSION,
                        "validated": True, "schema_repairs": schema_errors,
                    }
                    self.run_log["calls"].append(rec)
                    return parsed.model_dump(), rec
                except (ValueError, ValidationError, json.JSONDecodeError) as verr:
                    schema_errors += 1
                    last_err = f"{name}: output failed validation: {str(verr)[:260]}"
                    if schema_errors <= self.repair_retries and attempts <= self.max_retries + self.repair_retries:
                        working_prompt = (
                            prompt
                            + "\n\nYour previous response failed schema validation with this error:\n"
                            + str(verr)[:600]
                            + "\nReturn ONLY a corrected JSON object that follows the schema exactly."
                        )
                        continue
                    # give up on this provider
                    if not fallback_from:
                        fallback_from = name
                    break
            # provider exhausted -> record failed attempt and move to next provider
            latency = int((time.time() - t0) * 1000)
            self.run_log["calls"].append({
                "step": step, "interview_id": interview_id, "provider": name, "model": used_model,
                "ok": False, "attempts": attempts, "latency_ms": latency,
                "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                "error": last_err[:500], "fallback_from": fallback_from, "prompt_version": PROMPT_VERSION,
                "validated": False, "schema_repairs": schema_errors,
            })
        return None, {"step": step, "interview_id": interview_id, "provider": "none", "model": "", "ok": False,
                      "attempts": 0, "latency_ms": 0, "prompt_tokens": 0, "completion_tokens": 0,
                      "error": last_err[:500] or "no provider available", "fallback_from": fallback_from,
                      "prompt_version": PROMPT_VERSION}


def test_key(provider: str, key: str, model: str = "") -> tuple[bool, str, str]:
    """Cheap live test-call used by the Setup screen. Returns (ok, message, model_used)."""
    key = (key or "").strip()
    if not key:
        return False, "No key entered.", model
    try:
        if provider == "gemini":
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=key)
            cands = [model] if model else list(DEFAULT_GEMINI_MODELS)
            last = "no model tried"
            for m in cands:
                try:
                    kw: dict[str, Any] = {"temperature": 0, "response_mime_type": "application/json", "max_output_tokens": 100}
                    if "lite" not in m.lower():
                        try:
                            kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
                        except Exception:
                            pass
                    resp = client.models.generate_content(
                        model=m, contents='Return JSON: {"ok": true}',
                        config=types.GenerateContentConfig(**kw, http_options=types.HttpOptions(timeout=20000)),
                    )
                    if resp.text and "ok" in resp.text:
                        return True, f"Key works on {m} (free tier).", m
                    last = f"{m}: empty response"
                except Exception as exc:
                    err = classify_error(exc)
                    last = f"{m}: {err.kind}"
                    if err.kind == "auth":
                        break
                    continue
            return False, f"Test call failed ({last}). Check the key and that the Gemini API is enabled.", model
        if provider == "groq":
            from groq import Groq

            client = Groq(api_key=key, timeout=20.0)
            m = model or DEFAULT_GROQ_MODELS[0]
            resp = client.chat.completions.create(model=m, messages=[{"role": "user", "content": 'Return JSON: {"ok": true}'}], temperature=0, max_tokens=30)
            if resp.choices and resp.choices[0].message.content:
                return True, f"Key works on {m} (free tier).", m
            return False, "Groq returned an empty response.", m
        return False, "Unknown provider.", model
    except Exception as exc:
        err = classify_error(exc)
        hints = {"auth": "Invalid key.", "rate_limit": "Rate limited — try again shortly.", "model_missing": "Model not available for this key."}
        return False, f"Test call failed: {hints.get(err.kind, err.kind)} {str(err)[:140]}", model
