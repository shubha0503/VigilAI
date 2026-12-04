"""Optional structured-output adapter for OpenAI-compatible chat APIs."""

from __future__ import annotations

import json
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.models.policy import Policy
from app.schemas.evaluation import EngineIssue, LLMResult, LLMStructuredOutput

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


class LLMEvaluator:
    """Call a configured OpenAI-compatible endpoint or cleanly skip evaluation.

    Pass an ``httpx.Client`` with a mock transport in tests. The evaluator owns
    and closes clients it creates itself, and never logs keys or response bodies.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = client

    def evaluate(self, transcript: str, policies: list[Policy]) -> LLMResult:
        """Return skipped, completed, or failed with only schema-validated findings."""
        provider = (self.settings.llm_provider or "").strip().lower()
        if not provider:
            return LLMResult(
                status="skipped",
                issues=[
                    EngineIssue(
                        code="provider_not_configured",
                        message="LLM evaluation is not configured; deterministic checks remain available.",
                    )
                ],
            )
        if provider != "openai_compatible":
            return self._failure("unsupported_provider", "Configured LLM provider is unsupported.")
        if not self.settings.llm_model or self.settings.llm_api_key is None:
            return self._failure(
                "missing_configuration",
                "LLM provider requires both LLM_MODEL and LLM_API_KEY.",
            )

        base_url = str(self.settings.llm_api_base_url or DEFAULT_OPENAI_BASE_URL).rstrip("/")
        request_body = self._request_body(transcript, policies)
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        try:
            if self.client is not None:
                response = self.client.post(
                    f"{base_url}/chat/completions",
                    json=request_body,
                    headers=headers,
                    timeout=self.settings.llm_timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                    response = client.post(
                        f"{base_url}/chat/completions",
                        json=request_body,
                        headers=headers,
                        timeout=self.settings.llm_timeout_seconds,
                    )
            response.raise_for_status()
            envelope = response.json()
            content = envelope["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                return self._failure(
                    "invalid_structured_response",
                    "LLM response did not contain a JSON string.",
                )
            structured = LLMStructuredOutput.model_validate_json(content)
        except httpx.TimeoutException:
            return self._failure("provider_timeout", "LLM evaluation timed out.")
        except httpx.HTTPError:
            return self._failure("provider_error", "LLM provider request failed.")
        except (KeyError, IndexError, TypeError, ValueError, ValidationError, json.JSONDecodeError):
            return self._failure(
                "invalid_structured_response",
                "LLM provider returned a malformed or schema-invalid response.",
            )

        return LLMResult(status="completed", findings=structured.findings)

    def _request_body(self, transcript: str, policies: list[Policy]) -> dict[str, Any]:
        policy_context = [
            {
                "policy_code": policy.policy_code,
                "policy_version": policy.policy_version,
                "category": policy.category,
                "severity": policy.severity,
                "description": policy.description,
                "definition": policy.policy_definition,
            }
            for policy in policies
            if policy.is_active
        ]
        return {
            "model": self.settings.llm_model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Evaluate the transcript only against the supplied active policies. "
                        "Return evidence as an exact contiguous quotation from the transcript. "
                        "Do not invent evidence and do not provide an aggregate risk score. "
                        "If there are no supported findings, return an empty findings list."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {"transcript": transcript, "policies": policy_context},
                        ensure_ascii=False,
                    ),
                },
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "vigilai_llm_safety_findings",
                    "strict": True,
                    "schema": LLMStructuredOutput.model_json_schema(),
                },
            },
        }

    @staticmethod
    def _failure(code: str, message: str) -> LLMResult:
        """Build a safe failure result without provider details or response text."""
        return LLMResult(status="failed", issues=[EngineIssue(code=code, message=message)])
