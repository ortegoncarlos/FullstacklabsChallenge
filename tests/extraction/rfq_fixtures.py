"""Hand-built RFQInputs, written from the real files in rfqs/.

They mimic what the loaders (#3) are expected to produce: email messages as
Markdown sections (newest first), PDF/Excel rows as Markdown tables.
"""

from datetime import datetime, timedelta, timezone

from ridgeline.schemas import EmailMessage, RFQInput, SourceType

_EDT = timezone(timedelta(hours=-4))
_MDT = timezone(timedelta(hours=-6))
_PDT = timezone(timedelta(hours=-7))

RFQ_01_BODY = """Hi team,

Can you quote the following for our Tempe shop? Need it by Friday if possible.

- 20 ea 6204-2RS bearings
- 10 A42 v-belts
- RL159429 x 3
- 1/2-13 x 2" grade 8 hex bolts, 2 boxes
- Same grease cartridges as last order, 2 cases

Thanks,
Luis Ortega
Purchasing, Mesa Fabrication
(480) 555-0142"""

RFQ_01_MD = f"""# Email

## Message 1 of 1
- From: Luis Ortega <lortega@mesafab.example>
- To: quotes@ridgelinesupply.example
- Date: Mon, 5 Oct 2026 07:42:10 -0700
- Subject: RFQ - bearings, belts, bolts

{RFQ_01_BODY}
"""

RFQ_02_MD = """# PDF: rfq_02_clearwater.pdf

## Page 1

Clearwater Bottling Co.
2210 Industrial Pkwy, Springfield, MO 65803
REQUEST FOR QUOTATION RFQ #: CB-RFQ-2026-0418 Date: 10/06/2026 Reply by: 10/09/2026
To: Ridgeline Industrial Supply. Part numbers below are from our current supplier (Apex Industrial).
Equivalent items acceptable; please note any substitutions.

| Line | Supplier Part # | Description | Qty | UOM |
| --- | --- | --- | --- | --- |
| 1 | APX-BB-6206ZZ | Ball bearing 6206 ZZ shielded | 12 | EA |
| 2 | APX-VB-B55 | V-belt B55 | 4 | EA |
| 3 | APX-HF-JIC08-90 | JIC -08 x 1/2 NPT 90 elbow | 25 | EA |
| 4 | APX-FL-HE10 | Hyd. return element 10 micron cellulose | 6 | EA |
| 5 | APX-GL-A4-L | Cut resistant glove A4, Large | 12 | PR |
| 6 | APX-BV-SS100 | 1" ball valve, 316 SS, full port | 3 | EA |

Ship to: Plant 1 receiving dock. Terms per contract. Buyer: Karen Ellis,
kellis@clearwaterbottling.example
"""

RFQ_03_MD = """# Excel: rfq_03_tricounty.xlsx

## Sheet: RFQ

| Tri-County Water District - Request for Quotation |  |  |  |  |
| --- | --- | --- | --- | --- |
| Bid # TCWD-26-117    Responses due 10/20/2026    Contact: R. Haines, (217) 555-0190 |  |  |  |  |
|  |  |  |  |  |
| Item # | Desc. | Qty | UOM | Notes |
| NF-220418 | 3/4 brass ball valve FP | 15 | EA |  |
| NF-220420 | 1" brass ball valve FP | 10 | EA |  |
|  | same as above but 1/2" | 10 | EA | same spec as line 2 |
| NF-118203 | 2" flange gasket 150# | 40 | EA |  |
| NF-118204 | 3" flange gasket 150# | 40 | EA | 1/16 thk |
| NF-310077 | AW46 hyd oil 5 gal | 6 | PAIL |  |
| NF-505512 | 20x20x2 pleated filter MERV 8 | 4 | CS | cs of 12 |
| NF-999120 | Chlorine residual test kit | 2 | EA | if available |
|  | Deliver to Plant 2, 4100 County Rd 9. Dock closes 2pm. |  |  |  |
"""

RFQ_05_NEWEST = "Please quote per Rick's changes below. Thanks - Nina"
RFQ_05_MIDDLE = """Nina - make the motor 5HP not 3, the 3 won't handle the new mixer. And bump the gaskets to 40, we're doing both lines.
Grease is fine as is."""
RFQ_05_ORIGINAL = """Rick, before I send to Ridgeline, does this look right?
- 3 HP TEFC motor, 1800 rpm, 3 phase - qty 2
- 2" flange gaskets 150# - qty 20
- food grade grease cartridges - 3 cases"""

RFQ_05_MD = f"""# Email chain (3 messages, newest first)

## Message 1 of 3 (newest)
- From: Nina Patel <npatel@lakeshorefoods.example>
- To: quotes@ridgelinesupply.example
- Date: Wed, 7 Oct 2026 10:15:33 -0400
- Subject: FW: RE: motor + gaskets quote

{RFQ_05_NEWEST}

## Message 2 of 3
- From: Rick Dawson <rdawson@lakeshorefoods.example>
- Date: Wed, 7 Oct 2026 09:58:02 -0400
- Subject: RE: motor + gaskets quote

{RFQ_05_MIDDLE}

## Message 3 of 3 (original)
- From: Nina Patel <npatel@lakeshorefoods.example>
- Date: Tue, 6 Oct 2026 16:40:11 -0400
- Subject: motor + gaskets quote

{RFQ_05_ORIGINAL}
"""

RFQ_06_BODY = """need asap for the crusher rebuild:
bolts 3/8 x 1 1/2 gr5 - 300 (we usually get boxes)
nitrile gloves L - a few boxes
NF-778812 x 4 (whatever you have thats equivalent)
6205 bearings sealed qty 24
forklift tires 18x7-8 x4
o-rings 214 buna

sent from my phone"""

RFQ_06_MD = f"""# Email

## Message 1 of 1
- From: dispatch@granitepeakmining.example
- To: quotes@ridgelinesupply.example
- Date: Thu, 8 Oct 2026 05:51:47 -0600
- Subject: need asap

{RFQ_06_BODY}
"""


def rfq_01() -> RFQInput:
    return RFQInput(
        rfq_id="rfq_01", uri="rfqs/rfq_01_email.txt", source_type=SourceType.EMAIL_TEXT,
        content_markdown=RFQ_01_MD,
        messages=[EmailMessage(sender="Luis Ortega <lortega@mesafab.example>",
                               date=datetime(2026, 10, 5, 7, 42, 10, tzinfo=_PDT),
                               subject="RFQ - bearings, belts, bolts", body=RFQ_01_BODY)],
    )


def rfq_02() -> RFQInput:
    return RFQInput(rfq_id="rfq_02", uri="rfqs/rfq_02_clearwater.pdf", source_type=SourceType.PDF,
                    content_markdown=RFQ_02_MD)


def rfq_03() -> RFQInput:
    return RFQInput(rfq_id="rfq_03", uri="rfqs/rfq_03_tricounty.xlsx", source_type=SourceType.XLSX,
                    content_markdown=RFQ_03_MD)


def rfq_05() -> RFQInput:
    return RFQInput(
        rfq_id="rfq_05", uri="rfqs/rfq_05_forwarded_chain.txt", source_type=SourceType.EMAIL_TEXT,
        content_markdown=RFQ_05_MD,
        messages=[
            EmailMessage(sender="Nina Patel <npatel@lakeshorefoods.example>",
                         date=datetime(2026, 10, 7, 10, 15, 33, tzinfo=_EDT),
                         subject="FW: RE: motor + gaskets quote", body=RFQ_05_NEWEST),
            EmailMessage(sender="Rick Dawson <rdawson@lakeshorefoods.example>",
                         date=datetime(2026, 10, 7, 9, 58, 2, tzinfo=_EDT),
                         subject="RE: motor + gaskets quote", body=RFQ_05_MIDDLE),
            EmailMessage(sender="Nina Patel <npatel@lakeshorefoods.example>",
                         date=datetime(2026, 10, 6, 16, 40, 11, tzinfo=_EDT),
                         subject="motor + gaskets quote", body=RFQ_05_ORIGINAL),
        ],
    )


def rfq_06() -> RFQInput:
    return RFQInput(
        rfq_id="rfq_06", uri="rfqs/rfq_06_messy.txt", source_type=SourceType.EMAIL_TEXT,
        content_markdown=RFQ_06_MD,
        messages=[EmailMessage(sender="dispatch@granitepeakmining.example",
                               date=datetime(2026, 10, 8, 5, 51, 47, tzinfo=_MDT),
                               subject="need asap", body=RFQ_06_BODY)],
    )


# OCR Markdown as the image loader renders it: one bullet per OCR line + confidence.
RFQ_04_MD = """# Image: rfq_04_handwritten.png (OCR)

- Ridgeline - pls quote (confidence 0.95)
- Kowalski Machine - Ed (confidence 0.93)
- 6205 2RS brgs x 30 (confidence 0.92)
- A48 belts x 8 (confidence 0.9)
- #40 chain 10ft x 2 bx (confidence 0.88)
- 3/8 push-in elbows x 50 (confidence 0.91)
- grease - the usual (confidence 0.94)
- thx! need by Thurs (confidence 0.9)
"""


def rfq_04() -> RFQInput:
    return RFQInput(rfq_id="rfq_04", uri="rfqs/rfq_04_handwritten.png", source_type=SourceType.IMAGE,
                    content_markdown=RFQ_04_MD)
