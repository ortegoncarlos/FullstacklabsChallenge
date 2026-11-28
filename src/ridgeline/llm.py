"""LLM client interface: one call that returns JSON text for a pydantic schema.

The caller validates the JSON itself (and retries with the error), so a client
only has to send the prompt and return the model's raw text.
"""

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from pydantic import BaseModel


@runtime_checkable
class LLMClient(Protocol):
    def complete_json(self, system: str, user: str, schema: type[BaseModel]) -> str:
        """Return the model's JSON answer (as text) for ``schema``."""
        ...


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
