"""CLI: python -m ridgeline run rfqs/ --out outputs/ [--env-file .env]"""

import argparse
import logging
import sys

from ridgeline.config import load_settings
from ridgeline.llm import llm_from_settings
from ridgeline.pipeline import format_summary, run


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ridgeline", description="Turn RFQ files into reviewable quote drafts.")
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("run", help="process every RFQ file in a directory")
    cmd.add_argument("rfq_dir")
    cmd.add_argument("--out", default="outputs")
    cmd.add_argument("--env-file", default=".env")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("azure", "httpx", "httpx2", "openai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    settings = load_settings(args.env_file)
    llm = llm_from_settings(settings)
    print(f"LLM extraction: {'on' if llm else 'off (rule-based)'}; OCR: {'on' if settings.ocr_available else 'off'}")
    print(format_summary(run(args.rfq_dir, args.out, settings, llm)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
