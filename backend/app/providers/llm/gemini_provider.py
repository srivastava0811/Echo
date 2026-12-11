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
    return genai.Client(api_key=api_key.strip())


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
    ) -> None:
        self._api_key = api_key.strip()
        self.default_model = default_model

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

        model_name = request.model or self.default_model
        started = time.perf_counter()
        last_error: LLMProviderError | None = None
        total_attempts = 1 + max(0, request.max_retries)

        for attempt in range(1, total_attempts + 1):
            try:
                client = _build_genai_client(self._api_key)
                schema_json = json.dumps(
                    request.output_schema.model_json_schema(), separators=(",", ":")
                )
                strict_system_instruction = (
                    f"{request.system_prompt}\n\n"
                    "Return ONLY a single valid JSON object conforming strictly to this JSON Schema "
                    "(no markdown fences, no extra keys):\n"
                    f"{schema_json}"
                )
                config = types.GenerateContentConfig(
                    system_instruction=strict_system_instruction,
                    temperature=request.temperature,
                    max_output_tokens=request.max_output_tokens,
                    response_mime_type="application/json",
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                )

                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=model_name,
                        contents=request.user_prompt,
                        config=config,
                    ),
                    timeout=request.timeout_seconds,
                )

                raw_text = getattr(response, "text", None)
                if not raw_text:
                    raise LLMProviderError(
                        code="EMPTY_MODEL_RESPONSE",
                        message="Gemini returned an empty response.",
                        retryable=True,
                    )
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
                        "model": model_name,
                        "duration_ms": duration_ms,
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens,
                        "attempts": attempt,
                    },
                )

                return LLMResponse(
                    parsed=parsed_obj,
                    model=model_name,
                    provider=self.provider_name,
                    is_mock=False,
                    duration_ms=duration_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    estimated_cost_usd=estimate_cost_usd(input_tokens, output_tokens),
                    cost_is_estimated=True,
                    attempts=attempt,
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
                status = 429 if "429" in str(exc) else 502
                last_error = LLMProviderError(
                    code="GEMINI_API_ERROR",
                    message=f"Gemini request failed ({type(exc).__name__}).",
                    retryable=retryable,
                    status_code=status,
                )

            if not last_error.retryable or attempt >= total_attempts:
                break

            backoff = min(4.0, 0.75 * (2 ** (attempt - 1)))
            await asyncio.sleep(backoff)

        assert last_error is not None
        logger.warning(
            "Gemini structured generation failed",
            extra={
                "model": model_name,
                "error_code": last_error.code,
                "attempts": total_attempts,
            },
        )
        raise last_error
