from ridgeline.llm import FakeLLM, LLMClient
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
