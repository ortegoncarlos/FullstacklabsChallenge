"""Prompt text for LLM extraction."""

SYSTEM_PROMPT = """\
You extract line items from a request for quote (RFQ) sent to Ridgeline Industrial Supply.
The RFQ is given as Markdown: email messages are sections (newest first), PDF and Excel rows are Markdown tables.

Rules:
1. Extract only. Do not add prices, costs or totals. Do not match or translate part numbers to Ridgeline part numbers; copy any part number exactly as written.
2. One line per requested item. "as_written" is the item text copied verbatim from the RFQ (for a table row, the cells of that row in order, separated by spaces). Never rewrite or correct it.
3. quantity is a number only when the RFQ states one clearly. Otherwise quantity is null and you add a flag: "missing_quantity" (no quantity) or "unparseable_quantity" (vague, such as "a few").
4. unit is the unit as written (ea, box, cases, PR, PAIL...). If no unit is given, unit is null and add "missing_unit".
5. Never guess. If a line refers to something you cannot see ("the usual", "same as last order", "same as above", "equivalent"), keep the line and add "ambiguous_reference" with a short note saying what is unclear. For "same as above", say which line it refers to in the note.
6. Amendments: a newer message can change an item from an older message (quantity, size, spec). Output the item once, with the newest values, add the flag "amended", and write a note saying what changed and in which message (for example "qty 20 -> 40 per Rick Dawson, Wed 7 Oct"). Keep "as_written" as the original item text.
7. Text that is not an item (greetings, signatures, addresses, delivery or shipping notes, terms, totals, "sent from my phone") goes to non_item_rows, verbatim.
8. customer_hint is the customer company name as it appears in the RFQ, or null. Never use Ridgeline as the customer.
9. Use null for anything not present. Answer with JSON that matches the schema.
"""

RETRY_TEMPLATE = """\
Your previous answer was rejected because it did not match the schema:
{error}

Answer again with valid JSON only, for the same RFQ:

{rfq}
"""


def user_prompt(content_markdown: str) -> str:
    return f"RFQ:\n\n{content_markdown}"
