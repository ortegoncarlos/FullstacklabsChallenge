import json

import pytest
from pydantic import ValidationError

from ridgeline.schemas import ExtractedLine, ExtractionResult, Flag, RFQInput


def line(**kw):
    data = dict(as_written="20 ea 6204-2RS bearings", quantity=20, unit="ea",
                part_number_as_written="6204-2RS", description="ball bearing", flags=[], note=None)
    data.update(kw)
    return data


# --- RFQInput.content_markdown --------------------------------------------------

def test_content_markdown_is_optional_and_kept():
    assert RFQInput(rfq_id="x", uri="y").content_markdown is None
    md = "| Qty | Part |\n|---|---|\n| 5 | APX-VB-B55 |"
    assert RFQInput(rfq_id="x", uri="y", content_markdown=md).content_markdown == md


# --- ExtractedLine / ExtractionResult --------------------------------------------

def test_valid_extraction_result():
    result = ExtractionResult.model_validate({
        "customer_hint": "Mesa Fabrication",
        "lines": [line(), line(as_written="grease, 2 cases", quantity=None, unit="case",
                               part_number_as_written=None, flags=[Flag.UNPARSEABLE_QUANTITY])],
        "non_item_rows": ["Thanks, Luis"],
    })
    assert result.lines[1].quantity is None
    assert result.lines[1].flags == ["unparseable_quantity"]


def test_parses_llm_json_text():
    payload = json.dumps({"customer_hint": None, "lines": [line()], "non_item_rows": []})
    assert ExtractionResult.model_validate_json(payload).lines[0].part_number_as_written == "6204-2RS"


@pytest.mark.parametrize("extra", [{"price": 6.1}, {"unit_price": 1}, {"ridgeline_part_number": "RL1"}])
def test_extracted_line_rejects_extra_fields(extra):
    with pytest.raises(ValidationError):
        ExtractedLine(**line(**extra))


def test_extraction_result_rejects_extra_fields():
    with pytest.raises(ValidationError):
        ExtractionResult(customer_hint=None, lines=[], non_item_rows=[], total=10)


@pytest.mark.parametrize("bad", [
    {"as_written": ""}, {"quantity": "two"}, {"quantity": True}, {"flags": "x"},
])
def test_extracted_line_rejects_bad_values(bad):
    with pytest.raises(ValidationError):
        ExtractedLine(**line(**bad))


def test_every_field_is_required_so_the_llm_must_answer_explicitly():
    data = line()
    del data["note"]
    with pytest.raises(ValidationError):
        ExtractedLine(**data)


def test_usable_as_strict_structured_output_schema():
    from openai.lib._pydantic import to_strict_json_schema

    schema = to_strict_json_schema(ExtractionResult)
    text = json.dumps(schema)
    assert "price" not in text
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"customer_hint", "lines", "non_item_rows"}
    line_schema = schema["$defs"]["ExtractedLine"]
    assert line_schema["additionalProperties"] is False
    assert set(line_schema["required"]) == set(line_schema["properties"]) == {
        "as_written", "quantity", "unit", "part_number_as_written", "description", "flags", "note",
    }
