"""Manual e2e: match hand-typed lines taken from the real RFQs and print a table.

Run: python tests/matching/e2e_demo.py
"""

from ridgeline.matching import match_line
from ridgeline.reference import ReferenceData
from ridgeline.schemas import REVIEW_THRESHOLD, ExtractedLine


def L(as_written, qty, unit, part, desc):
    return ExtractedLine(as_written=as_written, quantity=qty, unit=unit, part_number_as_written=part,
                         description=desc, flags=[], note=None)


LINES = [
    # rfq_01 email
    L("20 ea 6204-2RS bearings", 20, "ea", None, "6204-2RS bearings"),
    L("10 A42 v-belts", 10, None, None, "A42 v-belts"),
    L("RL159429 x 3", 3, None, "RL159429", None),
    L('1/2-13 x 2" grade 8 hex bolts, 2 boxes', 2, "boxes", None, '1/2-13 x 2" grade 8 hex bolts'),
    # rfq_02 PDF table
    L("APX-BB-6206ZZ Ball bearing 6206 ZZ shielded 12 EA", 12, "EA", "APX-BB-6206ZZ", "Ball bearing 6206 ZZ shielded"),
    L("APX-HF-JIC08-90 JIC -08 x 1/2 NPT 90 elbow 25 EA", 25, "EA", "APX-HF-JIC08-90", "JIC -08 x 1/2 NPT 90 elbow"),
    L("APX-FL-HE10 Hyd. return element 10 micron cellulose 6 EA", 6, "EA", "APX-FL-HE10", "Hyd. return element 10 micron cellulose"),
    L("APX-GL-A4-L Cut resistant glove A4, Large 12 PR", 12, "PR", "APX-GL-A4-L", "Cut resistant glove A4, Large"),
    # rfq_03 Excel
    L("NF-220418 3/4 brass ball valve FP 15 EA", 15, "EA", "NF-220418", "3/4 brass ball valve FP"),
    L('NF-118204 3" flange gasket 150# 40 EA (1/16 thk)', 40, "EA", "NF-118204", '3" flange gasket 150#'),
    L("NF-310077 AW46 hyd oil 5 gal 6 PAIL", 6, "PAIL", "NF-310077", "AW46 hyd oil 5 gal"),
    L("NF-999120 Chlorine residual test kit 2 EA", 2, "EA", "NF-999120", "Chlorine residual test kit"),
    # rfq_05 forwarded chain (after Rick's amendment)
    L("3 HP TEFC motor, 1800 rpm, 3 phase - qty 2 (amended to 5HP)", 2, None, None, "5HP TEFC motor, 1800 rpm, 3 phase"),
    L('2" flange gaskets 150# - qty 40', 40, None, None, '2" flange gaskets 150#'),
    # rfq_06 messy
    L("bolts 3/8 x 1 1/2 gr5 - 300 (we usually get boxes)", 300, None, None, "bolts 3/8 x 1 1/2 gr5"),
    L("nitrile gloves L - a few boxes", None, "boxes", None, "nitrile gloves L"),
    L("NF-778812 x 4 (whatever you have thats equivalent)", 4, None, "NF-778812", None),
    L("6205 bearings sealed qty 24", 24, None, None, "6205 bearings sealed"),
    L("forklift tires 18x7-8 x4", 4, None, None, "forklift tires 18x7-8"),
    L("o-rings 214 buna", None, None, None, "o-rings 214 buna"),
    # extra: ambiguous cross-reference
    L("NF-610338 x 10", 10, None, "NF-610338", None),
    # as_written only (description=None): quantity expressions are stripped before scoring
    L("20 ea 6204-2RS bearings", 20, "ea", None, None),
    L("10 A42 v-belts", 10, None, None, None),
    L('1/2-13 x 2" grade 8 hex bolts, 2 boxes', 2, "boxes", None, None),
    L("bolts 3/8 x 1 1/2 gr5 - 300", 300, None, None, None),
    L("6205 bearings sealed qty 24", 24, None, None, None),
    L("forklift tires 18x7-8 x4", 4, None, None, None),
    L("6205 2RS brgs x 30 (confidence 0.92)", 30, None, None, None),
    L("A48 belts × 8", 8, None, None, None),
    L("3/8 push-in elbows x 50", 50, None, None, None),
]


def main():
    ref = ReferenceData.load()
    print(f"| as_written | part | method | conf | flags |\n|---|---|---|---|---|")
    for line in LINES:
        r = match_line(line, ref, REVIEW_THRESHOLD)
        print(f"| {line.as_written} | {r.ridgeline_part_number or '-'} | {r.match_method or '-'} "
              f"| {r.confidence:.2f} | {', '.join(r.flags) or '-'} |")


if __name__ == "__main__":
    main()
