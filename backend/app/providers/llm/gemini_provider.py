"""Gemini LLM provider using the official google-genai SDK."""

from __future__ import annotations

import asyncio
import json
import time
from typing import TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.logging import get_logger
from app.providers.llm.base import (
    BaseLLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMResponse,
    estimate_cost_usd,
)

OutputT = TypeVar("OutputT", bound=BaseModel)
logger = get_logger("echo.providers.llm.gemini")


def _build_genai_client(api_key: str) -> genai.Client:
    return genai.Client(
        api_key=api_key.strip(),
        http_options=types.HttpOptions(timeout=30000),
    )


def _is_retryable_api_error(exc: Exception) -> bool:
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in (429, 500, 502, 503, 504):
            return True
    msg = str(exc).lower()
    return any(
        token in msg
        for token in ("rate limit", "resource_exhausted", "429", "temporarily unavailable", "503")
    )


class GeminiLLMProvider(BaseLLMProvider):
    """Structured-output Gemini provider with timeouts, bounded retries, and usage tracking."""

    provider_name = "gemini"
    is_mock = False

    def __init__(
        self,
        api_key: str,
        default_model: str = "gemini-3.5-flash",
        fallback_models: list[str] | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self.default_model = default_model
        self.fallback_models = (
            list(fallback_models)
            if fallback_models is not None
            else ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
        )

    async def generate_structured(
        self, request: LLMRequest[OutputT]
    ) -> LLMResponse[OutputT]:
        if not self._api_key:
            raise LLMProviderError(
                code="GEMINI_NOT_CONFIGURED",
                message="GEMINI_API_KEY is not configured in backend/.env.",
                retryable=False,
                status_code=503,
            )

        client = _build_genai_client(self._api_key)
        try:
            return await self._generate_with_client(request, client)
        finally:
            close = getattr(client.aio, "aclose", None)
            if close:
                await close()

    async def _generate_with_client(self, request, client):
        primary_model = request.model or self.default_model
        candidate_models = [primary_model]
        for fallback in self.fallback_models:
            cleaned_model = fallback.strip()
            if cleaned_model and cleaned_model not in candidate_models:
                candidate_models.append(cleaned_model)

        started = time.perf_counter()
        last_error: LLMProviderError | None = None
        schema_json = json.dumps(
            request.output_schema.model_json_schema(), separators=(",", ":")
        )
        strict_system_instruction = (
            f"{request.system_prompt}\n\n"
            "Return ONLY a single valid JSON object conforming strictly to this JSON Schema "
            "(no markdown fences, no extra keys):\n"
            f"{schema_json}"
        )
        total_attempts = 0
        total_input_tokens = 0
        total_output_tokens = 0
        attempted_models = []
        fallback_failures = []
        for idx, active_model in enumerate(candidate_models):
            config_kwargs: dict[str, object] = {
                "system_instruction": strict_system_instruction,
                "temperature": request.temperature,
                "max_output_tokens": request.max_output_tokens,
                "response_mime_type": "application/json",
            }
            if "lite" not in active_model.lower():
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            model_config = types.GenerateContentConfig(**config_kwargs)  # type: ignore[arg-type]

            max_attempts = 1 + max(0, request.max_retries) if idx == 0 else 2
            for attempt in range(1, max_attempts + 1):
                remaining = request.timeout_seconds - (time.perf_counter() - started)
                if remaining <= 0 or total_attempts >= 6:
                    raise LLMProviderError("AI_TIMEOUT", "Overall provider time/attempt budget exhausted.", retryable=False, status_code=504)
                total_attempts += 1
                attempted_models.append(active_model)
                from app.engine.execution_budget import consume_ai_call
                consume_ai_call()
                try:
                    response = await asyncio.wait_for(
                        client.aio.models.generate_content(
                            model=active_model,
                            contents=request.user_prompt,
                            config=model_config,
                        ),
                        timeout=max(0.1, remaining / max(1, len(candidate_models) - idx)),
                    )

                    raw_text = getattr(response, "text", None)
                    if not raw_text:
                        raise LLMProviderError(
                            code="EMPTY_MODEL_RESPONSE",
                            message="Gemini returned an empty response.",
                            retryable=True,
                        )
                    usage = getattr(response, "usage_metadata", None)
                    total_input_tokens += (getattr(usage, "prompt_token_count", None) or 0) if usage else 0
                    total_output_tokens += (getattr(usage, "candidates_token_count", None) or 0) if usage else 0
                    cleaned_text = raw_text.strip()
                    if cleaned_text.startswith("```"):
                        cleaned_text = cleaned_text.strip("`")
                        if cleaned_text.lower().startswith("json"):
                            cleaned_text = cleaned_text[4:].strip()
                    parsed_obj: OutputT = request.output_schema.model_validate_json(cleaned_text)

                    usage = getattr(response, "usage_metadata", None)
                    input_tokens = (
                        getattr(usage, "prompt_token_count", None) if usage else None
                    )
                    output_tokens = (
                        getattr(usage, "candidates_token_count", None) if usage else None
                    )
                    duration_ms = max(1, int((time.perf_counter() - started) * 1000))

                    logger.info(
                        "Gemini structured generation completed",
                        extra={
                            "model": active_model,
                            "duration_ms": duration_ms,
                            "input_tokens": input_tokens,
                            "output_tokens": output_tokens,
                            "attempts": total_attempts,
                        },
                    )

                    return LLMResponse(
                        parsed=parsed_obj,
                        model=active_model,
                        provider=self.provider_name,
                        is_mock=False,
                        duration_ms=duration_ms,
                        input_tokens=total_input_tokens,
                        output_tokens=total_output_tokens,
                        estimated_cost_usd=estimate_cost_usd(total_input_tokens, total_output_tokens),
                        cost_is_estimated=True,
                        attempts=total_attempts,
                        attempted_models=attempted_models,
                        fallback_failures=fallback_failures,
                    )

                except asyncio.TimeoutError:
                    last_error = LLMProviderError(
                        code="AI_TIMEOUT",
                        message=f"Gemini request timed out after {request.timeout_seconds}s.",
                        retryable=True,
                        status_code=504,
                    )
                except asyncio.CancelledError:
                    raise
                except (ValidationError, ValueError) as exc:
                    last_error = LLMProviderError(
                        code="INVALID_STRUCTURED_OUTPUT",
                        message=f"Model output failed schema validation: {exc}",
                        retryable=True,
                        status_code=502,
                    )
                except LLMProviderError as exc:
                    last_error = exc
                except Exception as exc:
                    retryable = _is_retryable_api_error(exc)
                    api_code = getattr(exc, "code", None) if isinstance(exc, genai_errors.APIError) else None
                    if api_code == 503:
                        status = 503
                        message = "Gemini API temporarily overloaded (503 Service Unavailable)."
                    elif api_code == 429 or "429" in str(exc):
                        status = 429
                        message = "Gemini API rate limit reached (429)."
                    elif api_code is not None:
                        status = int(api_code) if 400 <= int(api_code) <= 599 else 502
                        message = f"Gemini API error ({api_code})."
                    else:
                        status = 502
                        message = f"Gemini request failed ({type(exc).__name__})."
                    last_error = LLMProviderError(
                        code="GEMINI_API_ERROR",
                        message=message,
                        retryable=retryable,
                        status_code=status,
                    )

                fallback_failures.append({"model": active_model, "code": last_error.code, "http_status": str(last_error.status_code)})
                if last_error.code == "GEMINI_NOT_CONFIGURED" or last_error.status_code in (401, 403):
                    logger.warning(
                        "Gemini structured generation failed (auth/config)",
                        extra={
                            "model": active_model,
                            "error_code": last_error.code,
                            "attempts": total_attempts,
                        },
                    )
                    raise last_error

                if not last_error.retryable:
                    break

                if last_error.code == "AI_TIMEOUT" and idx + 1 < len(candidate_models):
                    break

                if attempt < max_attempts:
                    backoff = min(2.5, 0.5 * (2 ** (attempt - 1)))
                    await asyncio.sleep(min(backoff, max(0, request.timeout_seconds - (time.perf_counter() - started))))

            if idx + 1 < len(candidate_models):
                logger.warning(
                    "Gemini model unavailable; trying fallback model",
                    extra={
                        "failed_model": active_model,
                        "next_model": candidate_models[idx + 1],
                        "error_code": last_error.code if last_error else "UNKNOWN",
                    },
                )

        assert last_error is not None
        logger.warning(
            "Gemini structured generation failed",
            extra={
                "model": candidate_models[-1],
                "error_code": last_error.code,
                "attempts": total_attempts,
            },
        )
        raise last_error
