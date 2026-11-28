# Production

How the Ridgeline Quote Desk pipeline would run in production. It covers the flow, how it fails, monitoring, cost and latency, the feedback loop, and what comes next.

```mermaid
flowchart TD
    IN["Inbound email + attachments<br/>(~400 RFQs/week)"] --> SNIFF{"Loader: content sniffing<br/>(magic bytes / RFC 822 headers)"}
    SNIFF -->|"email / PDF / Excel"| MD["LLM-ready Markdown<br/>(content_markdown + tables + messages)"]
    SNIFF -->|"image / scan"| OCR["Azure Document Intelligence<br/>prebuilt-read, per-line confidence"]
    OCR -->|"mean confidence >= 0.5"| MD
    SNIFF -->|"unknown type"| STUB["Whole-RFQ stub<br/>needs_review + reason"]
    OCR -->|"not configured / error / mean < 0.5"| STUB
    MD --> LLM["LLM extraction<br/>Azure OpenAI, structured output, temp 0"]
    LLM --> VAL{"Pydantic validation<br/>(1 retry with error)"}
    VAL -->|"still invalid / LLM down"| RULES["Rule-based table parser;<br/>email lines flagged"]
    VAL -->|"valid"| GROUND["Grounding check<br/>(as_written in source? else 'ungrounded')"]
    RULES --> GROUND
    GROUND --> MATCH["Matching cascade:<br/>1 Ridgeline PN, 2 cross-reference,<br/>3 fuzzy description, 4 optional LLM (top-5 only, max 0.70)"]
    REF[("Reference data:<br/>products, cross_reference, customers")] --> MATCH
    MATCH --> DRAFT["Draft: lines + confidence + flags<br/>(pricing/stock read from existing systems, never the model)"]
    DRAFT --> QUEUE["Quote specialist review queue<br/>(approves every quote; nothing sent automatically)"]
    STUB --> QUEUE
    QUEUE --> FB["Correction events<br/>(line, original vs corrected, method, reviewer)"]
    FB -->|"confirmed twice"| REF
    FB --> EVAL[("Eval / regression set<br/>+ few-shot examples")]
    MON["Monitoring tap:<br/>metrics, alerts, weekly report"]
    SNIFF -.-> MON
    VAL -.-> MON
    MATCH -.-> MON
    QUEUE -.-> MON
```

## 1. When extraction fails, or a new RFQ format appears

- **Content sniffing, not extensions.** `%PDF`, a ZIP with `xl/`, PNG/JPEG magic bytes and an RFC 822 header block decide the loader. rfq_01/05/06 are emails saved as `.txt`, and a renamed xlsx or PDF still loads. A corrupt file or a file type we don't know becomes a whole-RFQ stub in the review queue with a reason. It never crashes the run and is never dropped silently.
- **Photos and scans go through OCR first.** The image loader calls Azure Document Intelligence `prebuilt-read` and writes one Markdown line per OCR line with its confidence. On rfq_04 it read all 8 handwritten lines (mean confidence 0.95), so the photo is extracted like any other RFQ. The whole-RFQ stub ("photo source: needs OCR or a vision model") is only the fallback when OCR isn't configured, errors, returns nothing or has a mean confidence below 0.5.
- **The Markdown intermediate is the protection against format changes.** The RPA bot broke because it depended on fixed screen and field positions. Here each loader only turns the source into Markdown (tables as Markdown tables, every row kept, email chains as ordered sections), and the LLM reads it. A new column order, a header on row 3 or an extra title row doesn't need a code change.
- **LLM output is never trusted as is.** Every response is validated with pydantic (strict, no extra fields, no price fields). A failed response gets one retry with the validation error. If it still fails, the RFQ goes to review. The grounding check flags any line whose `as_written` text isn't in the source as `ungrounded` + `needs_review`.
- **Ambiguous lines are flagged, never guessed.** Examples are `a few boxes`, `the usual`, `same as last order`, a missing quantity or an unknown unit (PAIL). They get a flag and `needs_review`, never a made-up value.
- **Matching doesn't guess either.** A cross-reference row with a note ("pkg qty differs", "check thickness") scores 0.70 and gets `cross_ref_note`. A competitor part with several targets, or a fuzzy runner-up within 0.05, gives no pick and `multiple_candidates`. A requested unit that differs from the product unit gets `unit_mismatch`. The optional LLM matcher may only choose among the top-5 fuzzy candidates and is capped at 0.70, so its picks always go to review.
- **When the LLM is down,** a rule-based parser handles the table sources (PDF/Excel) and every email line is flagged for review. The specialist still gets a draft, just with more flags.
- **New format:** an alert fires when the unknown-type or stub share rises (section 2). Supporting the format means adding one loader strategy that outputs `content_markdown`, plus a golden Markdown snapshot test. Extraction and matching don't change.

## 2. What to monitor after launch, and what triggers an alert

| Metric | Example threshold | Action |
|---|---|---|
| LLM / OCR error rate (5xx, timeouts) | > 5% over 15 min | **Page** (on-call) |
| LLM p95 latency | > 30 s over 15 min | **Page** |
| Share of RFQs stubbed / unknown type | > 10% in a day (baseline ~photos only) | **Page** if > 25% (likely a broken loader); else daily alert |
| Data residency: any Azure resource or deployment outside a US region / US Data Zone | any | **Page** + block deploy (CI check on resource config) |
| OCR mean confidence / share of images falling back to stub | median < 0.8 or > 20% stubbed | Daily alert (scan quality changed) |
| Validation-retry rate | > 10% of RFQs | Daily alert (prompt or schema drift, model version change) |
| `ungrounded` line rate | > 2% of lines | Daily alert (possible hallucination) |
| % lines `needs_review` | > 40% or +15 pts week over week | Weekly report; alert on jump |
| Reviewer override rate per match method | > 5% for `ridgeline_part_number` / `cross_reference`, > 20% for `description` / `llm` | Weekly report. **This is the key quality signal.** |
| Match-method mix and cross-ref hit rate | hit rate drops > 10 pts | Weekly report (cross-reference sheet going stale) |
| Confidence distribution drift | median shifts > 0.1 vs last 4 weeks | Weekly report |
| Time-to-draft and reviewer handling time vs the 35 + 40 min baseline | handling time not falling after month 1 | Weekly report to the business owner |
| Cost per RFQ | > 3x the estimate (section 3) | Daily alert (retry loops, oversized inputs) |

Page only for what blocks specialists from getting drafts or breaks a constraint (outages, residency). Quality drift goes into the weekly report, with daily alerts on sudden jumps.

## 3. Rough cost and latency per RFQ

**Prices** (approximate, list price, pay-as-you-go, US Data Zone deployment, East US 2). Source: Azure Retail Prices API (`prices.azure.com`), retrieved 2026-11-28. The public Azure pricing pages showed blank values at that date.

- GPT-4o-mini (2024-07-18), Data Zone: $0.165 / 1M input tokens, $0.66 / 1M output tokens.
- GPT-4o (2024-11-20), Data Zone: $2.75 / 1M input, $11.00 / 1M output.
- Azure Document Intelligence Read (S0): $1.50 / 1,000 pages (first 1M pages per month), then $0.60.

**Measured vs estimated.** *Measured* on this repo: the RFQ sizes below, the ~13 ms reference-index build (PR #10), and OCR working on rfq_04 (8 of 8 lines, mean confidence 0.95, PR #12). Everything else is an *estimate*: token counts for production-size RFQs, OCR share, retry rate and all latencies. The OCR call was not timed.

**Assumptions**

- *Measured:* sample Markdown is 391–854 chars for the emails and ~750 chars of text for the PDF and Excel files, so about 100–300 tokens (chars / 4). *Estimate:* real RFQs will be longer (multi-page PDFs, long chains), so we budget **2,000 tokens** of content.
- The system prompt and JSON schema add ~1,500 tokens, so **input ≈ 3,500 tokens**. Output is ~10 lines × ~80 tokens, so **≈ 800 tokens**. Add +10% for validation retries.
- Optional LLM matcher: ~3 uncertain lines per RFQ, ~1,200 input and 150 output tokens in total.
- OCR: ~25% of RFQs carry an image or scan of ~2 pages, so about 0.5 pages per RFQ on average.
- Fuzzy matching and cross-reference lookup run in-process and cost nothing extra. The reference index builds in ~13 ms and a lookup takes a few ms.

| | GPT-4o-mini class | GPT-4o class |
|---|---|---|
| Extraction (incl. retries) | ~$0.0012 | ~$0.020 |
| LLM matcher (optional) | ~$0.0003 | ~$0.005 |
| OCR (averaged) | ~$0.0008 | ~$0.0008 |
| **Per RFQ** | **~$0.002** | **~$0.026** |
| **Per week (400 RFQs)** | **~$1** | **~$10** |

Model cost is negligible next to labour: 400 RFQs × ~75 min is ~500 specialist-hours a week. Pick the model on accuracy (override rate) and use the cheaper one only if it is as good on the eval set.

| Step | Latency (estimated) |
|---|---|
| Loader (sniff + email / PDF / Excel → Markdown) | ~10–300 ms |
| OCR (images and scans only) | ~1–3 s |
| LLM extraction | ~2–8 s (one retry doubles it) |
| Matching (lookup + fuzzy; + ~1–2 s if the LLM matcher runs) | ~10–50 ms (index build measured at ~13 ms) |
| **Total to draft** | **~3–15 s**, vs ~75 min of manual re-typing and matching today |

## 4. How reviewer corrections improve the system

- **Every correction becomes a structured event:** RFQ, line, original vs corrected part number / quantity / unit, match method, confidence, flags, reviewer and timestamp. Approvals without changes are stored too, so override rates have a denominator.
- **Cross-reference growth:** a confirmed competitor → Ridgeline mapping is proposed as a new `cross_reference` row with `last_verified` and reviewer. It is only added after a **second independent confirmation** (or approval by the sheet owner). Conflicts such as `NF-610338` → two parts are reported, never overwritten.
- **Eval set:** each corrected line becomes a regression case (source Markdown + expected line + expected match). Prompt, model or threshold changes must not regress it. The hardest cases are also used as few-shot examples in the extraction prompt.
- **Threshold tuning:** `MATCH_THRESHOLD` (floor 0.8) and per-method confidence are recalibrated from override rates per method. That includes the fixed 0.70 for noted cross-reference rows and the 0.70 LLM cap, which can be raised only if their override rate is low. If `description` matches at 0.85 are overridden 30% of the time, those scores are pushed below the threshold.
- **Normalizer vocabularies:** recurring corrections such as abbreviations, unit spellings (PAIL, bx) and description synonyms are added to the normalizer lists, through code review.
- **Never learned automatically:** prices, discounts and stock. They always come from the existing systems.

## 5. With two more weeks

1. **Per-line OCR confidence feeding `needs_review`.** Today only the mean decides stub vs extract, so a single low-confidence line should flag its own line instead. Add a vision-model fallback for low-quality photos and scans, and OCR for multi-page scanned PDFs (PDFs with no text layer).
2. **Larger labeled eval set** from historical RFQs and the quotes actually sent, measured per format and per match method.
3. **Reviewer UI integration with the quote system**, so approve / correct happens where specialists already work and correction events are captured automatically.
4. **Email ingestion with idempotency:** mailbox hook, message-ID dedup, re-processing safe, attachments linked to their email.
5. **Customer purchase history** to resolve "same as last order" and "the usual" into a suggested line, still flagged for confirmation.
6. **Read-only stock and pricing lookup** from existing systems shown in the draft. The model never sees or produces a price.
7. **LLM fallback in matching**, evaluated against fuzzy alone on the eval set. Ship it only if it lowers the override rate.
8. **Security / PII review and US-region hardening:** private endpoints, US Data Zone deployments only, no prompt or response logging outside the tenant, retention policy for RFQ content, secrets in Key Vault.
