"""Data-quality summary: ``python -m ridgeline.reference [root]``."""

from __future__ import annotations

import sys
import time
from collections import Counter

from .data import ReferenceData


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    start = time.perf_counter()
    data = ReferenceData.load(args[0] if args else None)
    elapsed = time.perf_counter() - start

    print(f"loaded in {elapsed * 1000:.0f} ms")
    print(f"products: {len(data.products)}")
    print(f"cross-reference rows: {len(data.cross_reference)}")
    print(f"customers: {len(data.customers)}")

    discontinued = [p for p in data.products if not p.is_active]
    print(f"\ndiscontinued: {len(discontinued)}")
    for p in discontinued:
        r = data.resolve(p.part_number)
        print(f"  {' -> '.join(r.chain)}  ({r.reason})")

    notes = Counter(r.notes for r in data.cross_reference if r.notes)
    print("\ncross-reference notes:")
    for note, count in notes.most_common():
        print(f"  {count:3d}  {note}")

    print(f"\nissues: {len(data.issues)}")
    for kind, count in Counter(i.kind for i in data.issues).most_common():
        print(f"  {kind}: {count}")
    for i in data.issues:
        print(f"  [{i.kind}] {i.source} {i.key}: {i.detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
