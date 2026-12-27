#!/usr/bin/env python3
"""Compatibility entry point for the shared RelayStack snapshot reader."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "rs-handoff" / "scripts"))

from snapshot_protocol import check, legacy_fingerprint as fingerprint, quality_block


def main() -> int:
    parser = argparse.ArgumentParser(description="Check a RelayStack snapshot against Git evidence.")
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    result = check(args.root.resolve(), args.snapshot)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["fresh"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
