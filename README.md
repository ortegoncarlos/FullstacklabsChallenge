# Ridgeline Quote Desk

Turns incoming RFQs (email text, PDF, Excel, a photo of a handwritten list, forwarded chains) into
**reviewable quote drafts**: each line matched to a Ridgeline part number with a confidence, flags and a
`needs_review` marker. No prices are generated and nothing is sent anywhere: a quote specialist approves
every quote.

## Repository

https://github.com/ortegoncarlos/FullstacklabsChallenge

```
src/ridgeline/
  config.py          settings from .env (keys are SecretStr, missing keys disable a feature)
  loaders/           content sniffing + email / PDF / XLSX / image (Azure OCR) -> Markdown
  extraction/        LLM extraction (structured output) + validation, grounding, rule-based fallback, customer lookup
  matching/          cascade: Ridgeline PN -> cross-reference -> fuzzy description (-> optional LLM chooser)
  reference/         products.csv, cross_reference.csv, customers.csv: loading and normalization
  schemas/           pydantic models for RFQ input, extraction and the output draft
  pipeline.py        load -> extract -> match -> draft, per-RFQ failure isolation
  __main__.py        CLI: python -m ridgeline run ...
evaluation/          the only code that reads answer_key/; writes evaluation/results.json
outputs/             one draft per RFQ (outputs/<rfq_id>.json)
docs/production.md   production design
tests/               pytest suite (no network; live LLM/OCR tests skip without keys)
```

## How to Run

**Prerequisites:** Python 3.12+, git, and (for LLM extraction and OCR) Azure credentials in a `.env` file.
Every command below runs from the repository root.

1. Get the code (until the branch is merged into `main`):

   ```bash
   git checkout feat/pipeline
   ```

2. Install (editable, with test dependencies):

   ```bash
   pip install -e ".[dev]"
   ```

3. Configure:

   ```bash
   cp .env.example .env
   ```

   Fill in `AZ_LLM_APIKEY`, `AZ_LLM_URL`, `AZ_DEPLOYMENT_LLM_NAME` (LLM extraction) and
   `AZ_OCR_APIKEY`, `AZ_OCR_URL` (OCR for the handwritten photo). An older key name `AZ_OCR-URL` is still
   accepted, with a warning. `.env` is git-ignored; never commit it.

4. Run without the LLM (rule-based extraction, deterministic):

   ```bash
   python -m ridgeline run rfqs/ --out outputs/
   ```

5. Run with the LLM (this is how the committed `outputs/` were produced):

   ```bash
   ENABLE_LLM=1 python -m ridgeline run rfqs/ --out outputs/
   ```

   Use `--env-file PATH` to read settings from another file, e.g.
   `ENABLE_LLM=1 python -m ridgeline run rfqs/ --out outputs/ --env-file /path/to/.env`.
   You can also set `ENABLE_LLM=true` in `.env` instead of on the command line.

6. Score the outputs against the answer key (writes `evaluation/results.json`):

   ```bash
   python -m evaluation.evaluate
   ```

7. Run the tests:

   ```bash
   pytest -q
   ```

8. Check the submission:

   ```bash
   python check_submission.py
   ```

**What to expect:** the run prints whether the LLM and OCR are on, then a summary table
(`rfq`, `lines`, `needs_review`) and writes six files, `outputs/rfq_01_email.json` through
`outputs/rfq_06_messy.json`. Lines that a person must check have `"needs_review": true`, with the
reasons in `flags` and `note`. With OCR keys, `rfq_04_handwritten` is read by Azure Document
Intelligence; without them it becomes a single-line `stub` draft with the reason in `note`.

**Troubleshooting**

- *"LLM extraction: off"*: `ENABLE_LLM` is not set or an `AZ_LLM_*` / `AZ_DEPLOYMENT_LLM_NAME` key is
  missing. The pipeline still runs with the rule-based extractor. *"OCR: off"*: `AZ_OCR_APIKEY` or
  `AZ_OCR_URL` is missing, so rfq_04 is stubbed.
- The configured deployment is Azure's **model-router**, which picks the answering model per request
  (DeepSeek / GLM family models in our runs). Results can vary between runs; the answering model is
  logged (`LLM answered with model ...`).
- If `python -m ridgeline` fails with `No module named ridgeline` (an editable install pointing at
  another checkout), run it as `PYTHONPATH=src python -m ridgeline run rfqs/ --out outputs/`.

## Approach

1. **Loaders** sniff the real file type from its content, not the extension, and render each RFQ as
   LLM-ready Markdown: email text and forwarded chains (newest message first), PDF tables, Excel rows
   (keeping the notes column) and, for images, Azure OCR lines with their confidence. An unreadable
   file becomes a stub with the reason.
2. **Extraction**: the LLM (temperature 0, strict JSON schema) returns lines as written, with quantity,
   unit, part number and flags. Each answer is validated by pydantic, with one retry that shows the error.
   A **grounding** check flags any line whose text is not in the source (`ungrounded`). If the LLM is off
   or fails twice, a rule-based parser takes over and the lines are flagged `llm_extraction_failed`.
   The customer is resolved from the email domain or name, never from the LLM alone.
3. **Matching cascade** with confidence: exact Ridgeline part number (1.0) -> competitor cross-reference
   (0.95, lower when the cross-reference has a note or the part was discontinued and replaced) -> fuzzy
   description match (at most 0.95, discounted when candidates are close) -> nothing (`unknown_part`).
   Quantities are never guessed: unparseable values become `null` plus a flag.
4. **Drafts**: any flagged, unmatched or below-threshold (`MATCH_THRESHOLD`, 0.8) line gets
   `needs_review: true`. RFQ-level problems (`unknown_customer`, `llm_extraction_failed`) are copied onto
   every line. One failing RFQ never stops the batch.

No prices are produced, a human approves every quote, and `answer_key/` is read only by `evaluation/`
(a test checks that `src/` never references it).

## Evaluation

`python -m evaluation.evaluate` compares `outputs/` with `answer_key/` for rfq_01 to rfq_03 (the RFQs with
an answer key). Output lines are aligned to key lines by `as_written` similarity.

- **extraction_accuracy**: key lines whose quantity and unit are both right.
- **match_precision**: proposed part numbers that are correct.
- **match_recall**: expected part numbers that were found.

Results of the committed LLM run (`evaluation/results.json`, threshold 0.8):

| metric | value |
| --- | --- |
| extraction_accuracy | 0.58 (11 / 19 lines) |
| match_precision | 0.69 (11 / 16 proposed) |
| match_recall | 0.65 (11 / 17 expected) |
| precision at confidence >= 0.8 | 0.67 (10 / 15) |
| customer_id accuracy | 1.00 |

Most misses are on rfq_02: the LLM copied each whole PDF table row into `as_written` (line number, part,
description, quantity, unit). Those lines matched the right parts, but the text is not similar enough to
the key's `as_written` to be aligned, so the evaluator counts them as missing plus extra. The other
misses are units the LLM left empty (rfq_01), one rfq_03 line left unmatched for review and a
`PAIL` unit kept as written (rfq_03). The model-router answers with different models per call, so
these numbers move a little between runs (an earlier run scored 0.71 precision / 0.71 recall).

## Production

- **US data residency**: the model-router can answer with non-OpenAI models (DeepSeek / GLM). Before
  production, pin a single US-region deployment, which also makes runs more deterministic. The answering
  model is already logged on every call.
- **Human approval**: every draft goes to the quote specialist queue; `needs_review`, flags and notes say
  where to look. Pricing and stock come from existing systems, never from the model.
- **Format changes** (unlike the old RPA bot): the loaders sniff content and hand Markdown to the LLM, so
  a new column order or layout needs no new rules. Validation, grounding and confidence catch the cases
  that go wrong.
- **Feedback loop**: reviewer corrections become regression and evaluation cases and, once confirmed,
  updates to the cross-reference data.

Full design, monitoring and rollout plan: [docs/production.md](docs/production.md).

```mermaid
flowchart LR
    IN["RFQ email / attachment"] --> LOAD["Loader: sniff + Markdown<br/>(OCR for images)"]
    LOAD --> EXT["LLM extraction<br/>validation + grounding"]
    EXT --> MATCH["Matching cascade<br/>PN -> cross-ref -> description"]
    REF[("products, cross-reference,<br/>customers")] --> MATCH
    MATCH --> DRAFT["Draft with confidence,<br/>flags, needs_review"]
    LOAD -->|"unreadable"| DRAFT
    DRAFT --> HUMAN["Quote specialist approves"]
    HUMAN -->|"corrections"| REF
```
