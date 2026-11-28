from types import SimpleNamespace

from ridgeline.config import load_settings
from ridgeline.llm import AzureOpenAILLM, FakeLLM, LLMClient, base_url_from, llm_from_settings
from ridgeline.schemas import ExtractionResult


def _result(hint="Acme"):
    return ExtractionResult(customer_hint=hint, lines=[], non_item_rows=[])


# --- cycle 1: FakeLLM ---------------------------------------------------------

def test_fake_llm_returns_canned_responses_in_order_and_records_calls():
    fake = FakeLLM([_result("A"), '{"not": "valid"}'])
    assert isinstance(fake, LLMClient)

    first = fake.complete_json("system text", "user text", ExtractionResult)
    second = fake.complete_json("system text", "retry text", ExtractionResult)

    assert ExtractionResult.model_validate_json(first).customer_hint == "A"
    assert second == '{"not": "valid"}'
    assert [c["user"] for c in fake.calls] == ["user text", "retry text"]


# --- cycle 8: Azure OpenAI client (v1 endpoint, structured output) ---------------

ENV = {"AZ_LLM_APIKEY": "dummy-test-key", "AZ_LLM_URL": "https://res.services.ai.azure.com/openai/v1/responses",
       "AZ_DEPLOYMENT_LLM_NAME": "model-router", "ENABLE_LLM": "true"}


class FakeCompletions:
    def __init__(self, content='{"customer_hint": null, "lines": [], "non_item_rows": []}'):
        self.kwargs = None
        self.content = content

    def create(self, **kwargs):
        self.kwargs = kwargs
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(model="routed-model", choices=[SimpleNamespace(message=message)])


def fake_client(completions):
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_base_url_is_the_v1_root():
    assert base_url_from("https://r.services.ai.azure.com/openai/v1/responses") == "https://r.services.ai.azure.com/openai/v1/"
    assert base_url_from("https://r.openai.azure.com/openai/v1/chat/completions") == "https://r.openai.azure.com/openai/v1/"
    assert base_url_from("https://r.openai.azure.com/") == "https://r.openai.azure.com/openai/v1/"


def test_azure_client_sends_strict_schema_at_temperature_zero():
    # Chat Completions, because the deployment (model-router) ignored the
    # Responses API text.format schema in a live run.
    completions = FakeCompletions()
    llm = AzureOpenAILLM(deployment="model-router", client=fake_client(completions))

    text = llm.complete_json("sys", "usr", ExtractionResult)

    assert ExtractionResult.model_validate_json(text).lines == []
    kw = completions.kwargs
    assert kw["model"] == "model-router"
    assert kw["temperature"] == 0
    assert kw["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "usr"}]
    fmt = kw["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    assert set(fmt["json_schema"]["schema"]["required"]) == {"customer_hint", "lines", "non_item_rows"}


def test_markdown_code_fence_around_the_json_is_removed():
    body = '{"customer_hint": null, "lines": [], "non_item_rows": []}'
    llm = AzureOpenAILLM(deployment="d", client=fake_client(FakeCompletions(f"```json\n{body}\n```")))
    assert llm.complete_json("s", "u", ExtractionResult) == body


def test_llm_from_settings_is_none_when_disabled():
    assert llm_from_settings(load_settings(None, environ={**ENV, "ENABLE_LLM": "false"})) is None
    assert llm_from_settings(load_settings(None, environ={})) is None


def test_llm_from_settings_builds_client_without_leaking_the_key():
    llm = llm_from_settings(load_settings(None, environ=ENV))
    assert isinstance(llm, AzureOpenAILLM)
    assert "dummy-test-key" not in repr(llm)
