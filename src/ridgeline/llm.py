"""LLM client interface: one call that returns JSON text for a pydantic schema.

The caller validates the JSON itself (and retries with the error), so a client
only has to send the prompt and return the model's raw text.
"""

import logging
import re
from collections.abc import Iterable
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel

from ridgeline.config import Settings

logger = logging.getLogger(__name__)


@runtime_checkable
class LLMClient(Protocol):
    def complete_json(self, system: str, user: str, schema: type[BaseModel]) -> str:
        """Return the model's JSON answer (as text) for ``schema``."""
        ...


def base_url_from(url: str) -> str:
    """The OpenAI v1 root of an Azure endpoint (``.../openai/v1/``), whatever path AZ_LLM_URL has."""
    root = url.split("/openai/", 1)[0].rstrip("/")
    return f"{root}/openai/v1/"


class AzureOpenAILLM:
    """Azure OpenAI (v1 endpoint, Chat Completions) with strict structured output, temperature 0.

    Chat Completions rather than the Responses API: with the model-router
    deployment, the Responses API ignored the JSON schema in a live run.
    """

    def __init__(self, deployment: str, client: Any):
        self.deployment = deployment
        self._client = client

    def __repr__(self) -> str:
        return f"AzureOpenAILLM(deployment={self.deployment!r})"

    def complete_json(self, system: str, user: str, schema: type[BaseModel]) -> str:
        response = self._client.chat.completions.create(
            model=self.deployment,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0,
            response_format={"type": "json_schema", "json_schema": {
                "name": schema.__name__, "schema": schema.model_json_schema(), "strict": True}},
        )
        logger.info("LLM answered with model %s", getattr(response, "model", "?"))
        return _strip_fence(response.choices[0].message.content or "")


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def _strip_fence(text: str) -> str:
    match = _FENCE.match(text)
    return match.group(1) if match else text


def llm_from_settings(settings: Settings) -> LLMClient | None:
    """An Azure client when the LLM is enabled and configured, else None (rule-based fallback)."""
    if not settings.llm_available:
        return None
    from openai import OpenAI

    client = OpenAI(base_url=base_url_from(settings.AZ_LLM_URL),
                    api_key=settings.AZ_LLM_APIKEY.get_secret_value())
    return AzureOpenAILLM(settings.AZ_DEPLOYMENT_LLM_NAME, client)


class FakeLLM:
    """Test double: returns canned responses in order and records every call."""

    def __init__(self, responses: Iterable[BaseModel | str]):
        self._responses = list(responses)
        self.calls: list[dict] = []

    def complete_json(self, system: str, user: str, schema: type[BaseModel]) -> str:
        self.calls.append({"system": system, "user": user, "schema": schema})
        if not self._responses:
            raise RuntimeError("FakeLLM has no responses left")
        response = self._responses.pop(0)
        return response.model_dump_json() if isinstance(response, BaseModel) else response
